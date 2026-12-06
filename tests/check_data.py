"""Datenprüfung nach einem Lauf von refresh.py: sind die Dateien in data/ vollständig und untereinander stimmig?

Aufruf: python3 tests/check_data.py [data-Ordner]   (Standard: data/ im Repo)
  - jede Datei aus manifest.json ist vorhanden und lesbar (außer optionalen, die erst ein Lauf anlegt)
  - health.json: Lauf-Zeile und Quell-Zeilen mit gültigem Status
  - Drawdown-Chart (risk.csv) passt zu den Kennzahlen (perf_stats.json): aktueller und maximaler Drawdown, Datum des Hochs;
    Vola der letzten 12 Monate zuletzt = Kennzahl vol1y
  - Rendite je Kalenderjahr (aus monthly_returns.json): laufendes Jahr = Kennzahl „lfd. Jahr“
  - Monatsperformance der wikifolios: Kette ab Index 100 = „seit Start“ laut wikifolio
  - Kursabgleich (price_check.json) ist vollständig und passt zur Zeile im Datenstatus
  - Herleitung (explain.json) für alle vier Strategien; Tagessignale enden nicht in der Zukunft
Exit-Code 1 bei einem Fehler."""
import csv
import datetime as dt
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data"))
BAD = []
OPTIONAL = {"risk.csv", "price_check.json", "execution.json"}        # erst vom ersten Lauf mit dem neuen Code angelegt


def check(label, ok, detail=""):
    if not ok:
        BAD.append(label)
    print(f"{'OK ' if ok else 'FEHLER'} {label}" + (f"  ({detail})" if detail else ""))


def load(name):
    p = os.path.join(D, name)
    with open(p, encoding="utf-8") as f:
        return json.load(f) if name.endswith(".json") else list(csv.DictReader(f))


man = load("manifest.json")["datasets"]
for k, v in man.items():
    p = os.path.join(D, v["file"])
    if not os.path.exists(p) and v["file"] in OPTIONAL:
        print(f"–   {v['file']} fehlt noch (optional)")
        continue
    try:
        x = load(v["file"])
        check(f"{v['file']} lesbar", len(x) > 0 or v["file"] in ("holdings_log.csv",), f"{len(x)} Einträge")
    except Exception as e:
        check(f"{v['file']} lesbar", False, f"{type(e).__name__}: {e}")

health = load("health.json")
run = [r for r in health if r.get("kind") == "run"]
check("health.json: genau eine Lauf-Zeile", len(run) == 1)
ST = {"ok", "retry_ok", "warn", "fallback", "error"}
rows = [r for r in health if r.get("kind") != "run"]
check("health.json: jede Quelle mit gültigem Status", all(r.get("status") in ST and r.get("name") for r in rows),
      ", ".join(f"{r.get('id')}={r.get('status')}" for r in rows if r.get("status") not in ST))
hid = {r.get("id"): r for r in rows}

if os.path.exists(os.path.join(D, "risk.csv")):
    risk, stats = load("risk.csv"), {s["key"]: s for s in load("perf_stats.json")}
    num = lambda v: float(v) if v not in (None, "") else math.nan
    for k, s in stats.items():
        dd = [num(r.get(f"dd_{k}")) for r in risk if not math.isnan(num(r.get(f"dd_{k}")))]
        if not dd:
            check(f"risk.csv: Spalte dd_{k}", False, "fehlt oder leer")
            continue
        check(f"Drawdown {k}: aktuell {dd[-1]:.4f} = Kennzahl {s['dd_now']:.4f}", abs(dd[-1] - s["dd_now"]) <= 1e-4)
        check(f"Drawdown {k}: maximal {min(dd):.4f} = Kennzahl {s['maxdd']:.4f}", abs(min(dd) - s["maxdd"]) <= 1e-4)
        check(f"Drawdown {k}: nie über 0", max(dd) <= 1e-9)
        if f"vol_{k}" in risk[0]:
            vol = [num(r.get(f"vol_{k}")) for r in risk if not math.isnan(num(r.get(f"vol_{k}")))]
            check(f"Vola 12 M {k}: vorhanden, nie negativ", bool(vol) and min(vol) >= 0)
            if vol and s.get("vol1y") is not None:
                check(f"Vola 12 M {k}: zuletzt {vol[-1]:.4f} = Kennzahl {s['vol1y']:.4f}", abs(vol[-1] - s["vol1y"]) <= 1e-4)
        else:
            print(f"–   risk.csv: Spalte vol_{k} (Vola 12 Monate) kommt mit dem nächsten Lauf")
        if f"hd_{k}" not in risk[0]:
            print(f"–   risk.csv: Spalte hd_{k} (Tage seit dem Hoch) kommt mit dem nächsten Lauf")
            continue
        hd = [(r["date"], int(r[f"hd_{k}"]), num(r.get(f"dd_{k}"))) for r in risk if r.get(f"hd_{k}") not in (None, "")]
        check(f"Drawdown {k}: Tage seit dem eigenen Hoch vorhanden und plausibel",
              len(hd) == len(dd) and all(h >= 0 and (h > 0 or v == 0) for _, h, v in hd),
              "" if len(hd) == len(dd) and all(h >= 0 and (h > 0 or v == 0) for _, h, v in hd) else "hd fehlt oder 0 Tage ohne neues Hoch")
        if hd:
            last, h, _ = hd[-1]
            pk = dt.date.fromisoformat(last) - dt.timedelta(days=h)
            check(f"Drawdown {k}: letztes eigenes Hoch {pk} liegt in der Kurve",
                  dt.date.fromisoformat(risk[0]["date"]) - dt.timedelta(days=7) <= pk <= dt.date.fromisoformat(last))

# Monatsperformance der wikifolios: die Seite verkettet die Kalendermonate ab Index 100; das muss „seit Start“ ergeben
if os.path.exists(os.path.join(D, "wikifolio_history.csv")):
    hist = load("wikifolio_history.csv")
    for w in load("wikifolios.json"):
        if not w.get("price") or w.get("perf_since_start") is None:
            continue
        chain = float(w["price"]) / 100 - 1
        check(f"wikifolio {w['key']}: Monate verkettet {chain:.4f} = seit Start {w['perf_since_start']:.4f}",
              abs(chain - w["perf_since_start"]) <= 1e-3)
        own = [r for r in hist if r["key"] == w["key"] and float(r["price"] or 0) > 0]
        check(f"wikifolio {w['key']}: Aufzeichnung vorhanden ({len(own)} Tage)", len(own) > 0)

# Rendite je Kalenderjahr: die Seite verkettet die Monatsrenditen eines Jahres; das laufende Jahr muss „lfd. Jahr“ ergeben
mrs, stats = load("monthly_returns.json"), {s["key"]: s for s in load("perf_stats.json")}
for k, s in stats.items():
    if s.get("ytd") is None:
        continue
    y = s["end"][:4]
    ms = [float(r["ret"]) for r in mrs if r["key"] == k and r["month"].startswith(y) and r.get("ret") is not None]
    prod = math.prod(1 + m for m in ms) - 1 if ms else math.nan
    check(f"Kalenderjahr {y} {k}: Monate verkettet {prod:.4f} = lfd. Jahr {s['ytd']:.4f}", abs(prod - s["ytd"]) <= 5e-4)

if os.path.exists(os.path.join(D, "price_check.json")):
    pc = load("price_check.json")
    check(f"Kursabgleich: {len(pc)} Signalwerte, Status gültig",
          len(pc) >= 15 and all(r.get("status") in ("ok", "warn", "unreachable", "na") for r in pc))
    check("Kursabgleich: Zeile im Datenstatus", "pricecheck" in hid)
    if "pricecheck" in hid:
        n_ok = sum(r["status"] == "ok" for r in pc)
        check(f"Kursabgleich: Datenstatus nennt {n_ok} gleiche Werte", hid["pricecheck"]["detail"].startswith(f"{n_ok} Werte gleich"),
              hid["pricecheck"]["detail"][:80])

ex = {r["key"] for r in load("explain.json")}
check("Herleitung für alle vier Strategien", ex == {"levgtaa", "levtipsregime", "1xgtaa", "mrreboundgtaa"}, str(sorted(ex)))
today = dt.date.today() + dt.timedelta(days=1)
for m in ("levgtaa", "levtips", "1xgtaa", "mrrebound"):
    last = load(f"daily_{m}.csv")[-1]["date"]
    check(f"Tagessignal {m}: letzter Tag {last} nicht in der Zukunft", dt.date.fromisoformat(last) <= today)

print(f"\nErgebnis: {'alles stimmig' if not BAD else str(len(BAD)) + ' Fehler'}")
sys.exit(1 if BAD else 0)
