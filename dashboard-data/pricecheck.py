"""Kursabgleich: die Yahoo-Schlusskurse, mit denen die Bots ihre Signale rechnen, gegen eine zweite Quelle.

Alle vier Bots holen ihre Kurse nur bei Yahoo. Ein falscher oder fehlender Yahoo-Schluss am Entscheidungstag würde ein
falsches Signal erzeugen, ohne dass es auffällt. Deshalb vergleicht dieser Abgleich bei jedem Lauf die letzten
Handelstage jedes Signalwerts:
  - unabhängige Quelle, wo frei und ohne Umgehung eines Bot-Schutzes abrufbar:
      Nasdaq-100 (^NDX) gegen FRED (St. Louis Fed, Reihe NASDAQ100), Schluss gegen Schluss, Toleranz 0,1 %;
      S&P 500 Total Return (^SP500TR) gegen FRED SP500 (Kursindex) über die Tagesrendite, Toleranz 0,1 %
      (größte Differenz 2022–2026: 0,036 % an Ex-Tagen); Bitcoin gegen Coinbase (UTC-Tagesschluss), Toleranz 1 %;
  - alle übrigen Werte (US-ETFs, Gold-Future, Sensex, Xetra) gegen die zweite Bibliothek (yfinance bzw. yahooquery,
    gleiche Datenquelle Yahoo), Toleranz 0,01 %: findet Fehler beim Abruf und Einlesen (z. B. um einen Tag verschobene
    Kurse wie bei ^BSESN in yahooquery 2.x, fehlende Tage, falsche Bereinigung), nicht aber einen Fehler in Yahoos
    Daten selbst. Nasdaq.com wird nicht mehr abgefragt: die Seite sperrt automatische Abrufe aus Rechenzentren.
Seit 12/2026 rechnen levGTAA und MR-Rebound Nasdaq mit QQQ und India mit INDA (mit Ausschüttungen); ^NDX und ^BSESN
sind dort nur noch Ersatzreihen (Rückfallebene im Bot) und bleiben deshalb im Abgleich. Ob die Dividendenbereinigung
von QQQ/INDA stimmt, prüft der Bot selbst (common.adj_check); hier geht es um den Schlusskurs.
Ergebnis in data/price_check.json und als Zeile „Kursabgleich (2. Quelle)“ im Datenstatus; refresh.py meldet eine
Abweichung per ntfy (einmal je Wert und Tag).
"""
import datetime as dt
import json
import time
import urllib.request

WINDOW = 10            # verglichene Handelstage (die jüngsten, an denen beide Quellen einen Schluss haben)
ALERT_DAYS = 3         # Push nur für Abweichungen an den letzten 3 verglichenen Tagen (ältere sind schon verarbeitet)

# Yahoo-Ticker -> (Name, verwendet von, Art, zweite Quelle, Symbol dort, Toleranz)
#   Art „close“ = Schlusskurse vergleichen, „ret“ = Tagesrenditen vergleichen (Näherung), None = keine zweite Quelle
SIGNALS = {
    "^NDX": ("Nasdaq 100 Index", "Ersatzreihe levGTAA, MR-Rebound", "close", "fred", "NASDAQ100", 0.001),
    "BTC-USD": ("Bitcoin", "levGTAA", "close", "coinbase", "BTC-USD", 0.01),
    "^SP500TR": ("S&P 500 Total Return", "levTipsRegime", "ret", "fred", "SP500", 0.001),
    "TLT": ("US-Treasury 20y+", "levGTAA, levTipsRegime, MR-Rebound", "close", "lib", None, 1e-4),
    "GC=F": ("Gold-Future", "levGTAA", "close", "lib", None, 1e-4),
    "TIP": ("US-TIPS", "levTipsRegime", "close", "lib", None, 1e-4),
    "QQQ": ("Nasdaq 100", "levGTAA, MR-Rebound, 1xGTAA", "close", "lib", None, 1e-4),
    "EEMS": ("EM Small Caps", "1xGTAA", "close", "lib", None, 1e-4),
    "IEF": ("US-Treasury 7-10y", "1xGTAA", "close", "lib", None, 1e-4),
    "GLD": ("Gold", "1xGTAA", "close", "lib", None, 1e-4),
    "DBC": ("Rohstoffe", "1xGTAA", "close", "lib", None, 1e-4),
    "BIL": ("T-Bills", "1xGTAA", "close", "lib", None, 1e-4),
    "EEM": ("Schwellenländer", "MR-Rebound", "close", "lib", None, 1e-4),
    "INDA": ("MSCI India", "MR-Rebound", "close", "lib", None, 1e-4),
    "^BSESN": ("Sensex Indien", "Ersatzreihe MR-Rebound", "close", "lib", None, 1e-4),
    "AW1T.DE": ("MSCI EMU Value", "1xGTAA", "close", "lib", None, 1e-4),
}
HEADERS = {"User-Agent": "Strategies-dashboard-pricecheck/1.0 (python-urllib; GitHub Actions)"}   # ehrlich, kein Browser


def _get(url, tries=2, raw=False):
    last = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=25) as r:
                body = r.read().decode("utf-8")
                return body if raw else json.loads(body)
        except Exception as e:
            last = e
            time.sleep(3 * (k + 1))
    raise last


def fred(series, start):
    """Tageswerte einer FRED-Reihe (St. Louis Fed, öffentliche CSV ohne Schlüssel) -> {date: value}"""
    txt = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={start.isoformat()}", raw=True)
    out = {}
    for line in txt.strip().splitlines()[1:]:
        try:
            d, v = line.split(",")[:2]
            out[dt.date.fromisoformat(d.strip())] = float(v)
        except ValueError:                                     # "." = kein Wert (Feiertag)
            pass
    if not out:
        raise RuntimeError(f"FRED: keine Werte für {series}")
    return out


def coinbase(product, start):
    """UTC-Tageskerzen von Coinbase -> {date: close}; Kerze [Start, low, high, open, close, volume]"""
    d = _get(f"https://api.exchange.coinbase.com/products/{product}/candles?granularity=86400")
    out = {dt.datetime.fromtimestamp(c[0], dt.timezone.utc).date(): float(c[4]) for c in d}
    out = {k: v for k, v in out.items() if k >= start}
    if not out:
        raise RuntimeError("Coinbase: keine Kurse")
    return out


def _closes(h):
    import pandas as pd
    h = h.reset_index()
    h["date"] = pd.to_datetime(h["date"].astype(str).str[:10]).dt.date
    return {t: dict(zip(g["date"], g["close"].astype(float))) for t, g in h.dropna(subset=["close"]).groupby("symbol")}


def yahoo(tickers, start):
    """Yahoo-Schlusskurse (unbereinigt, wie geliefert) über den normalen Weg der Bots -> ({ticker: {date: close}}, Weg je Ticker)"""
    import yahoo_compat as YC
    h = YC.history(list(tickers), start=start.isoformat(), adj_ohlc=False)
    return _closes(h), {t: YC.USED.get(t) for t in tickers}


def other_lib(tickers, used, start):
    """Dieselben Schlusskurse über die jeweils andere Bibliothek -> ({ticker: {date: close}}, {ticker: Name})"""
    import yahoo_compat as YC
    out, names, keep = {}, {}, dict(YC.USED)      # USED soll den normalen Weg zeigen, nicht diesen Gegenabruf
    for b in YC.BACKENDS:
        ts = [t for t in tickers if used.get(t) and not str(used[t]).startswith(b)]
        if not ts:
            continue
        try:
            got = _closes(YC.history(ts, start=start.isoformat(), adj_ohlc=False, backends=(b,)))
        except Exception:
            continue
        for t in ts:
            if t in got:
                out[t], names[t] = got[t], YC._label(b)
    YC.USED.clear(); YC.USED.update(keep)
    return out, names


def check(last_close, today_utc=None):
    """last_close = letzte abgeschlossene NYSE-Sitzung (date). -> (rows, summary)"""
    today_utc = today_utc or dt.datetime.now(dt.timezone.utc).date()
    start = last_close - dt.timedelta(days=30)
    yh, via = yahoo(SIGNALS, start)
    lib, lib_name = other_lib([t for t, v in SIGNALS.items() if v[3] == "lib"], via, start)
    import yahoo_compat as YC
    rows = []
    for t, (name, used, kind, src, sym, tol) in SIGNALS.items():
        y = {d: v for d, v in (yh.get(t) or {}).items() if (d < today_utc if t == "BTC-USD" else d <= last_close)}
        row = {"ticker": t, "name": name, "used": used, "kind": kind or "none", "tol": tol, "yahoo_last": max(y).isoformat() if y else None}
        if kind is None:
            age = (last_close - max(y)).days if y else None
            row.update(source="–", status="na", note="keine frei abrufbare zweite Quelle – geprüft wird nur, ob der Yahoo-Kurs aktuell ist"
                       + (f" (letzter Schluss {max(y):%d.%m.})" if y else " (keine Yahoo-Kurse)"),
                       stale=bool(age is None or age > 4))
            rows.append(row)
            continue
        row["yahoo_via"] = via.get(t)
        if src == "lib" and t in YC.KNOWN and "yahooquery2" in (via.get(t), lib_name.get(t)):
            age = (last_close - max(y)).days if y else None
            row.update(source=f"zweite Bibliothek ({lib_name.get(t) or via.get(t)})", status="na",
                       note=f"Vergleich ausgesetzt: {YC.KNOWN[t]} (bekannter Fehler; die Bots nutzen yfinance)"
                       + (f"; letzter Yahoo-Schluss {max(y):%d.%m.}" if y else " – keine Yahoo-Kurse"),
                       stale=bool(age is None or age > 4))
            rows.append(row)
            continue
        try:
            if src == "coinbase":
                o = coinbase(sym, start)
            elif src == "fred":
                o = fred(sym, start)
            else:
                if t not in lib:
                    raise RuntimeError("zweite Bibliothek ohne Kurse")
                o = lib[t]
        except Exception as e:
            row.update(source={"coinbase": "Coinbase", "fred": f"FRED ({sym})"}.get(src, "zweite Bibliothek"), status="unreachable",
                       note=f"zweite Quelle nicht erreichbar ({type(e).__name__}: {str(e)[:80]})")
            rows.append(row)
            continue
        o = {d: v for d, v in o.items() if (d < today_utc if src == "coinbase" else d <= last_close)}
        both = sorted(set(y) & set(o))
        if kind == "ret":                                       # Tagesrenditen an gemeinsamen, aufeinanderfolgenden Tagen
            pairs = [(both[i - 1], both[i]) for i in range(1, len(both))]
            devs = [(b, (y[b] / y[a] - 1) - (o[b] / o[a] - 1)) for a, b in pairs][-WINDOW:]
            src_name = f"FRED ({sym}, Tagesrendite)"
        else:
            devs = [(d, y[d] / o[d] - 1) for d in both][-WINDOW:]
            src_name = {"coinbase": "Coinbase", "fred": f"FRED ({sym})"}.get(src) or f"zweite Bibliothek ({lib_name.get(t)}, gleiche Quelle Yahoo)"
        # fehlende Yahoo-Schlüsse innerhalb des Fensters; der jüngste Tag zählt nicht (Yahoo liefert ihn oft erst Stunden
        # nach Börsenschluss – das erkennen die Bots selbst und rechnen später nach)
        newest = last_close if src != "coinbase" else today_utc - dt.timedelta(days=1)
        missing = sorted(d for d in o if d not in y and d < newest and d >= (both[-WINDOW] if len(both) >= WINDOW else start))
        if not devs:
            row.update(source=src_name, status="unreachable", note="keine gemeinsamen Handelstage")
            rows.append(row)
            continue
        worst = max(devs, key=lambda x: abs(x[1]))
        bad = [(d, v) for d, v in devs if abs(v) > tol]
        ld = devs[-1][0]
        row.update(source=src_name, date=ld.isoformat(), yahoo=round(y[ld], 4), other=round(o[ld], 4), dev=round(devs[-1][1], 5),
                   maxdev=round(worst[1], 5), maxdev_date=worst[0].isoformat(), days=len(devs),
                   bad=[{"date": d.isoformat(), "dev": round(v, 5)} for d, v in bad],
                   recent_bad=[{"date": d.isoformat(), "dev": round(v, 5)} for d, v in bad if d in [x[0] for x in devs[-ALERT_DAYS:]]],
                   missing=[d.isoformat() for d in missing],
                   status="warn" if bad or missing else "ok")
        if missing:
            row["note"] = "bei Yahoo fehlt der Schluss vom " + ", ".join(f"{d:%d.%m.}" for d in missing)
        rows.append(row)
    return rows


def summary(rows):
    """-> (status für health.json, Text)"""
    warn = [r for r in rows if r["status"] == "warn"]
    unr = [r for r in rows if r["status"] == "unreachable"]
    stale = [r for r in rows if r["status"] == "na" and r.get("stale")]
    ok = [r for r in rows if r["status"] == "ok"]
    parts = []
    for r in warn:
        if r.get("bad"):
            b = max(r["bad"], key=lambda x: abs(x["dev"]))
            parts.append(f"{r['name']}: Yahoo weicht {b['dev'] * 100:+.2f} % ab ({dt.date.fromisoformat(b['date']):%d.%m.}, Toleranz {r['tol'] * 100:.1f} %)")
        if r.get("missing"):
            parts.append(f"{r['name']}: {r['note']}")
    parts += [f"{r['name']}: Yahoo-Kurs veraltet" for r in stale]
    if unr:
        parts.append(f"zweite Quelle nicht erreichbar für {len(unr)} von {len(unr) + len(ok) + len(warn)} Werten")
    status = "warn" if (warn or stale or unr) else "ok"
    head = f"{len(ok)} Werte gleich" + (f", {len(warn)} mit Abweichung" if warn else "")
    return status, head + (" · " + " · ".join(parts) if parts else "")
