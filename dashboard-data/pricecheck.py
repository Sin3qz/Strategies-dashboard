"""Kursabgleich: die Yahoo-Schlusskurse, mit denen die Bots ihre Signale rechnen, gegen eine zweite, unabhängige Quelle.

Alle vier Bots holen ihre Kurse nur bei Yahoo. Ein falscher oder fehlender Yahoo-Schluss am Entscheidungstag würde ein
falsches Signal erzeugen, ohne dass es auffällt. Deshalb vergleicht dieser Abgleich bei jedem Lauf die letzten
Handelstage jedes Signalwerts:
  - gleicher Wert bei Nasdaq.com (US-ETFs, Nasdaq-100) bzw. Coinbase (Bitcoin, UTC-Tagesschluss): Schlusskurs gegen
    Schlusskurs (Yahoo „close“, nicht dividendenbereinigt), Toleranz 0,5 % bzw. 1 % (Bitcoin: verschiedene Börsen);
  - ohne frei abrufbaren gleichen Wert eine Näherung über die Tagesrendite eines eng verwandten Werts:
    S&P 500 Total Return (^SP500TR) über SPY, Gold-Future (GC=F) über GLD. Die Toleranz liegt über der größten
    Differenz 2023–2026 (SPY 0,99 %: Dividenden, Schlusszeit; GLD 3,6 %: Settlement 13:30 statt 16:00 Uhr New York,
    Kontraktwechsel) -> 1,2 % bzw. 4 %; die Näherung erkennt also nur grobe Fehler (falsche Stelle, eingefrorener Kurs
    an einem bewegten Tag, fehlender Tag);
  - ^BSESN (Sensex) und AW1T.DE (Xetra) haben keine frei abrufbare zweite Quelle: nur Prüfung, ob der Kurs aktuell ist.
Seit 12/2026 rechnen levGTAA und MR-Rebound Nasdaq mit QQQ und India mit INDA (mit Ausschüttungen); ^NDX und ^BSESN
sind dort nur noch Ersatzreihen (Rückfallebene im Bot) und bleiben deshalb im Abgleich. Ob die Dividendenbereinigung
von QQQ stimmt, prüft der Bot selbst gegen ^NDX (common.guard_tr); hier geht es um den Schlusskurs.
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
    "^NDX": ("Nasdaq 100 Index", "Ersatzreihe levGTAA, MR-Rebound", "close", "nasdaq", ("NDX", "index"), 0.005),
    "BTC-USD": ("Bitcoin", "levGTAA", "close", "coinbase", "BTC-USD", 0.01),
    "TLT": ("US-Treasury 20y+", "levGTAA, levTipsRegime, MR-Rebound", "close", "nasdaq", ("TLT", "etf"), 0.005),
    "GC=F": ("Gold-Future", "levGTAA", "ret", "nasdaq", ("GLD", "etf"), 0.04),
    "^SP500TR": ("S&P 500 Total Return", "levTipsRegime", "ret", "nasdaq", ("SPY", "etf"), 0.012),
    "TIP": ("US-TIPS", "levTipsRegime", "close", "nasdaq", ("TIP", "etf"), 0.005),
    "QQQ": ("Nasdaq 100", "levGTAA, MR-Rebound, 1xGTAA", "close", "nasdaq", ("QQQ", "etf"), 0.005),
    "EEMS": ("EM Small Caps", "1xGTAA", "close", "nasdaq", ("EEMS", "etf"), 0.005),
    "IEF": ("US-Treasury 7-10y", "1xGTAA", "close", "nasdaq", ("IEF", "etf"), 0.005),
    "GLD": ("Gold", "1xGTAA", "close", "nasdaq", ("GLD", "etf"), 0.005),
    "DBC": ("Rohstoffe", "1xGTAA", "close", "nasdaq", ("DBC", "etf"), 0.005),
    "BIL": ("T-Bills", "1xGTAA", "close", "nasdaq", ("BIL", "etf"), 0.005),
    "EEM": ("Schwellenländer", "MR-Rebound", "close", "nasdaq", ("EEM", "etf"), 0.005),
    "INDA": ("MSCI India", "MR-Rebound", "close", "nasdaq", ("INDA", "etf"), 0.005),
    "^BSESN": ("Sensex Indien", "Ersatzreihe MR-Rebound", None, None, None, None),
    "AW1T.DE": ("MSCI EMU Value", "1xGTAA", None, None, None, None),
}
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9", "Origin": "https://www.nasdaq.com",
           "Referer": "https://www.nasdaq.com/"}


def _get(url, tries=2):
    last = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=25) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            last = e
            time.sleep(3 * (k + 1))
    raise last


def nasdaq(symbol, cls, start):
    """Tagesschlusskurse von Nasdaq.com -> {date: close}"""
    d = _get(f"https://api.nasdaq.com/api/quote/{symbol}/historical?assetclass={cls}&fromdate={start}&limit=60")
    rows = (((d or {}).get("data") or {}).get("tradesTable") or {}).get("rows") or []
    out = {}
    for r in rows:
        try:
            out[dt.datetime.strptime(r["date"], "%m/%d/%Y").date()] = float(str(r["close"]).replace(",", "").replace("$", ""))
        except (KeyError, ValueError):
            pass
    if not out:
        raise RuntimeError(f"Nasdaq.com: keine Kurse für {symbol}")
    return out


def coinbase(product, start):
    """UTC-Tageskerzen von Coinbase -> {date: close}; Kerze [Start, low, high, open, close, volume]"""
    d = _get(f"https://api.exchange.coinbase.com/products/{product}/candles?granularity=86400")
    out = {dt.datetime.fromtimestamp(c[0], dt.timezone.utc).date(): float(c[4]) for c in d}
    out = {k: v for k, v in out.items() if k >= start}
    if not out:
        raise RuntimeError("Coinbase: keine Kurse")
    return out


def yahoo(tickers, start):
    """Yahoo-Schlusskurse (unbereinigt, wie geliefert) -> {ticker: {date: close}}"""
    from yahooquery import Ticker
    import pandas as pd
    h = Ticker(list(tickers), asynchronous=False).history(start=start.isoformat(), interval="1d", adj_ohlc=False)
    if not isinstance(h, pd.DataFrame) or h.empty:
        raise RuntimeError("Yahoo: keine Kurse")
    h = h.reset_index()
    h["date"] = pd.to_datetime(h["date"].astype(str).str[:10]).dt.date
    return {t: dict(zip(g["date"], g["close"].astype(float))) for t, g in h.dropna(subset=["close"]).groupby("symbol")}


def check(last_close, today_utc=None):
    """last_close = letzte abgeschlossene NYSE-Sitzung (date). -> (rows, summary)"""
    today_utc = today_utc or dt.datetime.now(dt.timezone.utc).date()
    start = last_close - dt.timedelta(days=30)
    yh = yahoo(SIGNALS, start)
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
        try:
            o = coinbase(sym, start) if src == "coinbase" else nasdaq(sym[0], sym[1], start)
        except Exception as e:
            row.update(source=("Coinbase" if src == "coinbase" else "Nasdaq.com"), status="unreachable", note=f"zweite Quelle nicht erreichbar ({type(e).__name__})")
            rows.append(row)
            continue
        o = {d: v for d, v in o.items() if (d < today_utc if src == "coinbase" else d <= last_close)}
        both = sorted(set(y) & set(o))
        if kind == "ret":                                       # Tagesrenditen an gemeinsamen, aufeinanderfolgenden Tagen
            pairs = [(both[i - 1], both[i]) for i in range(1, len(both))]
            devs = [(b, (y[b] / y[a] - 1) - (o[b] / o[a] - 1)) for a, b in pairs][-WINDOW:]
            src_name = f"Nasdaq.com ({sym[0]}, Näherung über Tagesrendite)"
        else:
            devs = [(d, y[d] / o[d] - 1) for d in both][-WINDOW:]
            src_name = "Coinbase" if src == "coinbase" else f"Nasdaq.com ({sym[0]})"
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
