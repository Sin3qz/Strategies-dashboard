"""Ausführungskontrolle: ist der letzte Bot-Handel im wikifolio umgesetzt (und gespeichert)?

Du handelst in den wikifolios selbst. Nach jedem Bot-Handel (levGTAA: Handelstag nach der Monatsentscheidung,
levTipsRegime: Handelstag nach einem Zustandswechsel) vergleicht der Wächter deinen zuletzt gespeicherten Stand
(Rechner -> „Auf GitHub speichern“, data/holdings_log.csv: Werte in EUR zum Zeitpunkt der Speicherung) mit dem
Bot-Soll (data/allocations.json). Umschichtungsbedarf = halbe Summe der absoluten Gewichtsdifferenzen je Baustein
(Bitcoin-Produkte zusammen, Geldmarkt-ETF + Cash = Cash). Über 10 Prozentpunkte ab 17:30 Uhr (Berlin) am Handelstag:
ntfy-Erinnerung, einmal je wikifolio und Handelstag. Ergebnis je wikifolio in data/execution.json (Anzeige auf der
Seite wikifolios unter „Ist im wikifolio“). Ohne gespeicherten Stand: „unbekannt“, keine Meldung.
"""
import csv
import datetime as dt
import json
import os
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
LIMIT = 0.10                     # ab 10 Prozentpunkten Umschichtungsbedarf gilt der Handel als nicht umgesetzt
DUE = dt.time(17, 30)            # Erinnerung ab 17:30 Uhr am Handelstag (Zeit zum Handeln während der Börsenzeit)
NAME = {"levgtaa": "LevGTAA", "levtipsregime": "LevTipsRegime"}
BUCKET = {"NDX3": "NDX3", "SPX3": "SPX3", "UST3": "UST3", "GOLD3": "GOLD3", "BTC1": "BTC", "BTCW": "BTC", "MM": "CASH", "CASH": "CASH"}
ASSET = {"levgtaa": {"NASDAQ100": "NDX3", "BTC": "BTC", "UST_IEF": "UST3", "GOLD": "GOLD3"},
         "levtipsregime": {"SP500": "SPX3", "BTC": "BTC", "UST_IEF": "UST3", "IEF": "UST3"}}
LABEL = {"NDX3": "3x Nasdaq 100", "SPX3": "3x S&P 500", "UST3": "3x UST 7-10y", "GOLD3": "3x Gold", "BTC": "Bitcoin",
         "CASH": "Cash/Geldmarkt"}
URL = "https://sin3qz.github.io/Strategies-dashboard/#rechner"


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f) if path.endswith(".json") else list(csv.DictReader(f))
    except Exception:
        return default


def _d(s):
    return dt.date.fromisoformat(str(s)[:10]) if s else None


def _next_bd(d):
    d += dt.timedelta(days=1)
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def soll_of(key, alloc):
    """Bot-Soll je Baustein (Rest = Cash)."""
    s = {}
    for a in alloc:
        if a.get("strategy") != key or a.get("asset") == "CASH":
            continue
        b = ASSET[key].get(a["asset"])
        w = 1.0 if a.get("weight") is None and a["asset"] == "SP500" else _f(a.get("weight"))   # alter Status ohne Quote
        if b and w > 0:
            s[b] = s.get(b, 0) + w
    s["CASH"] = max(0.0, 1 - sum(s.values()))
    return s


def ist_of(key, log, holds, prices):
    """Zuletzt gespeicherter Stand: (Gewichte je Baustein, Stand-Datum, gespeichert am) oder (None, None, None)."""
    rows = [r for r in log if r.get("wikifolio") == key and r.get("saved_at")]
    if rows:
        last = max(r["saved_at"] for r in rows)
        rows = [r for r in rows if r["saved_at"] == last]
        val = {}
        for r in rows:
            v = _f(r.get("wert_eur")) or _f(r.get("stueck")) * _f(r.get("kurs_eur"))
            b = BUCKET.get(r.get("product"))
            if b and v:
                val[b] = val.get(b, 0) + v
        stand, saved = _d(rows[0].get("stand")), rows[0]["saved_at"]
    else:                                                   # ohne Verlauf: gespeicherte Stückzahlen zu aktuellen Kursen
        px = {p["key"]: _f(p.get("price_eur")) for p in prices}
        h = [x for x in holds if x.get("wikifolio") == key]
        val = {}
        for x in h:
            b = BUCKET.get(x.get("product"))
            v = _f(x.get("stueck")) * (1.0 if x.get("product") == "CASH" else (_f(x.get("kurs_eur")) or px.get(x.get("product"), 0)))
            if b and v:
                val[b] = val.get(b, 0) + v
        stand = _d(next((x.get("stand") for x in h if x.get("stand")), None))
        saved = next((x.get("saved_at") for x in h if x.get("saved_at")), None)
    tot = sum(v for v in val.values() if v > 0)
    if tot <= 0:
        return None, stand, saved
    return {b: v / tot for b, v in val.items()}, stand, saved


def trade_date(key, strat, wfs):
    """Letzter Bot-Handelstag (wie der Cash-Wächter): levGTAA tradeDate, levTipsRegime Handelstag nach „since“."""
    s = next((x for x in strat if x.get("key") == key), {})
    created = _d(next((w.get("created") for w in wfs if w.get("key") == key), None))
    t = _d(s.get("tradeDate")) or (_next_bd(_d(s["since"])) if s.get("since") else None)
    return max(t, created) if (t and created) else (t or created)


def fmt(w):
    return " · ".join(f"{v * 100:.0f} % {LABEL.get(b, b)}" for b, v in sorted(w.items(), key=lambda x: -x[1]) if v >= 0.005)


def check(out_dir, now=None):
    now = now or dt.datetime.now(TZ)
    j = lambda n, dflt: _load(os.path.join(out_dir, n), dflt)
    alloc, strat, wfs = j("allocations.json", []), j("strategies.json", []), j("wikifolios.json", [])
    log, holds, prices = j("holdings_log.csv", []), j("wikifolio_holdings.json", []), j("prices.json", [])
    out = []
    for key, name in NAME.items():
        t = trade_date(key, strat, wfs)
        soll = soll_of(key, alloc)
        ist, stand, saved = ist_of(key, log, holds, prices)
        row = {"key": key, "name": name, "trade": t.isoformat() if t else None, "stand": stand.isoformat() if stand else None,
               "saved_at": saved, "soll": {b: round(v, 4) for b, v in soll.items()}}
        if ist is None:
            out.append({**row, "status": "unknown", "detail": "Noch kein gespeicherter Stand: im Rechner Stückzahlen eintragen und speichern."})
            continue
        gap = 0.5 * sum(abs(ist.get(b, 0) - soll.get(b, 0)) for b in set(ist) | set(soll))
        due = bool(t) and now >= dt.datetime.combine(t, DUE, TZ)
        row.update(ist={b: round(v, 4) for b, v in ist.items()}, gap=round(gap, 4))
        sd = f"{stand:%d.%m.%Y}" if stand else "unbekannt"
        if gap <= LIMIT:
            pp = f"{gap * 100:.1f}".replace(".", ",")
            row.update(status="ok", detail=f"Gespeicherter Stand ({sd}) entspricht dem Bot-Soll"
                       + (f" nach dem Bot-Handel vom {t:%d.%m.%Y}" if t else "")
                       + (f" (Abweichung {pp} Prozentpunkte: Gebühren-Puffer und Rundung auf ganze Stück)." if gap >= 0.0005 else "."))
        elif not due:
            row.update(status="pending", detail=f"Bot-Handel am {t:%d.%m.%Y} fällig: {gap * 100:.0f} Prozentpunkte umschichten "
                       f"(Soll {fmt(soll)}; gespeichert {fmt(ist)}). Danach im Rechner speichern.")
        else:
            after = stand is not None and stand >= t
            row.update(status="open", detail=(f"Gespeicherter Stand ({sd}) weicht {gap * 100:.0f} Prozentpunkte vom Bot-Soll ab "
                       f"(Soll {fmt(soll)}; gespeichert {fmt(ist)}). "
                       + ("Stand ist nach dem Bot-Handel gespeichert – Order prüfen." if after else
                          f"Seit dem Bot-Handel vom {t:%d.%m.%Y} nichts gespeichert: handeln bzw. den neuen Stand im Rechner speichern.")))
        out.append(row)
    with open(os.path.join(out_dir, "execution.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


def alerts(out_dir, state, now=None):
    """-> [(Titel, Text)] für notify.py; je wikifolio und Handelstag höchstens einmal (Schlüssel exe_<key>_<Handelstag>)."""
    msgs = []
    for r in check(out_dir, now):
        if r.get("status") != "open" or not r.get("trade"):
            continue
        k = f"exe_{r['key']}_{r['trade']}"
        if state.get(k):
            continue
        msgs.append((f"{r['name']}: Bot-Handel umgesetzt?", f"{r['detail']}\nRechner: {URL}"))
        state[k] = True
    for k in [k for k in state if k.startswith("exe_")]:      # alte Schlüssel nach 60 Tagen vergessen
        if k.rsplit("_", 1)[-1] < ((now or dt.datetime.now(TZ)).date() - dt.timedelta(days=60)).isoformat():
            state.pop(k, None)
    return msgs
