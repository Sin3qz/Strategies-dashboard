"""Wächter für die Yahoo-Bibliotheken (yfinance, yahooquery): neue Versionen erkennen, testen und übernehmen.

Alle Bots und das Dashboard installieren genau die Versionen aus dashboard-data/yahoo_pins.txt. Dieser Wächter läuft
wöchentlich (Workflow „Yahoo-Bibliotheken prüfen“) und von Hand:
  1. Neueste Version je Bibliothek bei PyPI (ohne zurückgezogene Versionen).
  2. Kandidat nur, wenn sie seit mindestens 7 Tagen die neueste ist: kaputte Versionen werden meist binnen Tagen
     ersetzt (yahooquery 3.0 bis 3.8 erschienen am 29./30.12.2026 innerhalb von 10 Stunden).
  3. Test in getrennten Umgebungen: bisherige Versionen gegen Kandidat, je Ticker die Schlusskurse der ganzen Historie
     (mit Ausschüttungen bereinigt) über genau diese Bibliothek, dazu unbereinigt mit adjclose und Ausschüttungen sowie die
     Kursabfrage. Der Kandidat besteht, wenn er für jeden Ticker dieselben Handelstage und Kurse (Abweichung ≤ 1e-5)
     liefert wie die bisherige Version derselben Bibliothek ODER wie die andere Bibliothek (so wird eine Version, die einen
     alten Fehler behebt – z. B. ^BSESN in yahooquery 2.x – nicht abgelehnt) und die unbereinigte Abfrage und die
     Kursabfrage funktionieren.
  4. Bestanden -> yahoo_pins.txt wird aktualisiert (der Workflow committet; ab dem nächsten Lauf nutzen alle Repos die
     neue Version). Nicht bestanden -> bleibt bei der alten Version, Grund steht in data/yahoo_watch.json und im
     Datenstatus der Seite; nächste Woche neuer Versuch.
Aufruf: python3 dashboard-data/yahoo_watch.py [--force-test]
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PINS = os.path.join(HERE, "yahoo_pins.txt")
OUT = os.path.join(ROOT, "data", "yahoo_watch.json")
LIBS = ("yfinance", "yahooquery")
MIN_AGE_DAYS = 7
TOL = 1e-5
BASE_PKGS = ["pandas>=2.2,<4", "numpy>=1.26,<3"]
TICKERS = ["QQQ", "^NDX", "INDA", "^BSESN", "EEM", "EEMS", "AW1T.DE", "BTC-USD", "GC=F", "GLD", "^SP500TR", "TIP", "TLT",
           "IEF", "DBC", "BIL", "EXW1.DE", "USO", "CL=F", "^STOXX50E", "EURUSD=X", "EURGBP=X", "3USL.L", "IUSQ.DE", "XEON.DE"]
RAW = ["TLT", "QQQ", "INDA", "EXW1.DE"]          # zusätzlich unbereinigt mit adjclose + Ausschüttungen
PIN_RE = re.compile(r"^(yfinance|yahooquery)==([0-9][0-9A-Za-z.]*)$")
NOW = dt.datetime.now(dt.timezone.utc)

# Kind-Prozess in der Testumgebung: Kurse über genau einen Weg -> JSON
PROBE = r'''
import json, sys, datetime as dt
sys.path.insert(0, sys.argv[1])
import yahoo_compat as YC
backend, out, tickers, raw = sys.argv[2], sys.argv[3], json.loads(sys.argv[4]), json.loads(sys.argv[5])
cut = dt.date.today() - dt.timedelta(days=3)
res = {"versions": YC.versions(), "label": YC._label(backend), "adj": {}, "raw": {}, "errors": {}, "price": None}
for t in tickers:
    try:
        s = YC.series(t, backend, period="max", adj_ohlc=True)
        res["adj"][t] = {str(d.date()): float(v) for d, v in s.items() if d.date() <= cut}
    except Exception as e:
        res["errors"][t] = f"{type(e).__name__}: {str(e)[:120]}"
for t in raw:
    try:
        h = YC.history(t, period="1y", adj_ohlc=False, backends=(backend,))
        cols = set(h.columns)
        res["raw"][t] = {"cols": sorted(cols & {"close", "adjclose", "dividends"}),
                         "div": int((h["dividends"] > 0).sum()) if "dividends" in cols else 0}
    except Exception as e:
        res["errors"]["raw " + t] = f"{type(e).__name__}: {str(e)[:120]}"
import time
for k in range(3):                    # Kursabfrage ist bei Yahoo manchmal kurz gesperrt (HTTP 429): bis zu 3 Versuche
    try:
        p = YC.price(["QQQ", "EXW1.DE"], backends=(backend,))
        res["price"] = sorted(k for k, v in p.items() if v.get("regularMarketPrice") and v.get("regularMarketTime"))
        if res["price"]:
            res["errors"].pop("price", None)
            break
    except Exception as e:
        res["errors"]["price"] = f"{type(e).__name__}: {str(e)[:120]}"
    time.sleep(20)
json.dump(res, open(out, "w"))
'''


def read_pins(path=PINS):
    pins = {}
    try:
        for line in open(path, encoding="utf-8"):
            m = PIN_RE.match(line.strip())
            if m:
                pins.setdefault(m.group(1), m.group(2))
    except FileNotFoundError:
        pass
    return pins


def write_pins(pins, path=PINS):
    lines = open(path, encoding="utf-8").read().splitlines() if os.path.exists(path) else []
    head = [x for x in lines if not PIN_RE.match(x.strip())]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(head + [f"{k}=={pins[k]}" for k in LIBS if k in pins]) + "\n")


def pypi(lib):
    """-> (neueste Version, Upload-Zeitpunkt UTC) laut PyPI, ohne zurückgezogene Dateien"""
    req = urllib.request.Request(f"https://pypi.org/pypi/{lib}/json", headers={"User-Agent": "Strategies-dashboard-yahoo-watch/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.loads(r.read().decode("utf-8"))
    ver = d["info"]["version"]
    files = [f for f in d["releases"].get(ver, []) if not f.get("yanked")]
    if not files:
        raise RuntimeError(f"{lib} {ver}: keine gültigen Dateien")
    up = min(dt.datetime.fromisoformat(f["upload_time_iso_8601"].replace("Z", "+00:00")) for f in files)
    return ver, up


def make_env(tmp, name, pkgs):
    d = os.path.join(tmp, name)
    subprocess.run([sys.executable, "-m", "venv", d], check=True)
    py = os.path.join(d, "bin", "python")
    p = subprocess.run([py, "-m", "pip", "install", "-q", *BASE_PKGS, *pkgs], capture_output=True, text=True, timeout=900)
    if p.returncode:
        raise RuntimeError(f"Installation {' '.join(pkgs)} fehlgeschlagen: {(p.stderr or p.stdout)[-300:]}")
    return py


def probe(py, backend, tmp, tag):
    out = os.path.join(tmp, f"probe_{tag}_{backend}.json")
    p = subprocess.run([py, "-c", PROBE, HERE, backend, out, json.dumps(TICKERS), json.dumps(RAW)],
                       capture_output=True, text=True, timeout=1200)
    if p.returncode or not os.path.exists(out):
        raise RuntimeError(f"Test {tag}/{backend} abgebrochen: {(p.stderr or p.stdout)[-300:]}")
    return json.load(open(out))


def same(a, b):
    """Gleiche Handelstage und Kurse (relativ ≤ TOL)? -> (bool, Text)"""
    if not a or not b:
        return False, "keine Kurse"
    only = set(a) ^ set(b)
    both = set(a) & set(b)
    dev = max((abs(a[d] / b[d] - 1) for d in both if b[d]), default=float("inf"))
    return (not only and dev <= TOL), f"{len(both)} Tage, {len(only)} nur in einem, Abw. {dev:.1e}"


def evaluate(cand, refs):
    """Kandidat gegen die Referenzen (bisherige Version derselben Bibliothek, andere Bibliothek)."""
    bad, notes = [], []
    for t in TICKERS:
        c = cand["adj"].get(t)
        if c is None:
            bad.append(f"{t}: keine Kurse ({cand['errors'].get(t, '?')})")
            continue
        res = [(name, *same(c, r["adj"].get(t))) for name, r in refs.items() if r["adj"].get(t)]
        if not res:
            notes.append(f"{t}: keine Referenz")
            continue
        if not any(ok for _, ok, _ in res):
            bad.append(f"{t}: weicht ab ({'; '.join(f'{n}: {txt}' for n, _, txt in res)})")
        elif not res[0][1]:
            notes.append(f"{t}: wie {', '.join(n for n, ok, _ in res if ok)}, anders als {res[0][0]}")
    for t in RAW:
        r = cand["raw"].get(t)
        if not r or "adjclose" not in r["cols"] or "close" not in r["cols"]:
            bad.append(f"{t} unbereinigt: Spalten fehlen ({cand['errors'].get('raw ' + t, r)})")
    if not cand.get("price"):
        bad.append(f"Kursabfrage ohne Ergebnis ({cand['errors'].get('price', 'leer')})")
    return not bad, bad, notes


def main(force_test=False):
    pins = read_pins()
    prev = json.load(open(OUT)) if os.path.exists(OUT) else {}
    hist = prev.get("history", [])
    state = {"checked": NOW.isoformat(timespec="minutes"), "pins": dict(pins), "libs": {}, "history": hist}
    cands = {}
    for lib in LIBS:
        row = {"pinned": pins.get(lib)}
        try:
            ver, up = pypi(lib)
            row.update(latest=ver, uploaded=up.date().isoformat())
            age = (NOW - up).days
            if ver == pins.get(lib) and not force_test:
                row.update(state="aktuell", detail=f"{lib} {ver} ist die neueste Version")
            elif age < MIN_AGE_DAYS and not force_test:
                ready = (up + dt.timedelta(days=MIN_AGE_DAYS)).date()
                row.update(state="wartet", detail=f"{lib} {ver} erschienen am {up:%d.%m.%Y} – Test frühestens ab {ready:%d.%m.%Y}")
            else:
                cands[lib] = ver
                row.update(state="test")
        except Exception as e:
            row.update(state="unbekannt", detail=f"PyPI nicht erreichbar ({type(e).__name__})")
        state["libs"][lib] = row
    if cands:
        with tempfile.TemporaryDirectory(prefix="yahoo_watch_") as tmp:
            try:
                ref_py = make_env(tmp, "ref", [f"{k}=={v}" for k, v in pins.items()])
                refs = {lib: probe(ref_py, lib, tmp, "ref") for lib in LIBS}
            except Exception as e:
                refs = None
                for lib in cands:
                    state["libs"][lib].update(state="fehler", detail=f"Referenz nicht testbar: {str(e)[:200]}")
            for lib, ver in (cands.items() if refs else []):
                row = state["libs"][lib]
                try:
                    pk = [f"{lib}=={ver}"] + [f"{k}=={v}" for k, v in pins.items() if k != lib]
                    cand = probe(make_env(tmp, f"cand_{lib}", pk), lib, tmp, "cand")
                    other = [x for x in LIBS if x != lib][0]
                    ok, bad, notes = evaluate(cand, {f"{refs[lib]['label']} {pins.get(lib)}": refs[lib],
                                                     f"{refs[other]['label']} {pins.get(other)}": refs[other]})
                except Exception as e:
                    ok, bad, notes = False, [str(e)[:300]], []
                if ok and ver != pins.get(lib):
                    old = pins.get(lib)
                    pins[lib] = ver
                    row.update(state="übernommen", pinned=ver,
                               detail=f"{lib} {ver} getestet ({len(TICKERS)} Ticker gleich) und übernommen (vorher {old})"
                               + (f"; Hinweise: {'; '.join(notes[:3])}" if notes else ""))
                    hist.append({"date": NOW.date().isoformat(), "lib": lib, "from": old, "to": ver, "result": "übernommen"})
                elif ok:
                    row.update(state="aktuell", detail=f"{lib} {ver} erneut getestet: gleich")
                else:
                    row.update(state="abgelehnt", detail=f"{lib} {ver} nicht übernommen: {'; '.join(bad[:4])}")
                    hist.append({"date": NOW.date().isoformat(), "lib": lib, "from": pins.get(lib), "to": ver,
                                 "result": "abgelehnt", "why": "; ".join(bad[:4])[:400]})
        if any(r.get("state") == "übernommen" for r in state["libs"].values()):
            write_pins(pins)
            state["pins"] = dict(pins)
    state["history"] = hist[-20:]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    for lib, r in state["libs"].items():
        print(f"{lib}: {r.get('state')} – {r.get('detail', '')}")
    return state


if __name__ == "__main__":
    main(force_test="--force-test" in sys.argv)
