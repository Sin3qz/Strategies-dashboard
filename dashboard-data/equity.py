"""Realitaetsnahe Equity-Kurven der Strategien mit den tatsaechlich gehandelten Produkten (EUR).

Ablauf je Strategie:
  - Entscheidungen aus dem Bot-Code (decisions_<mode>.csv, Signal auf dem Schlusskurs 'date').
  - Handel zum Schlusskurs des naechsten US-Handelstags; monatliche Strategien schichten an jedem Handelstag nach
    einem Monatssignal auf die Zielquoten um, taegliche nur, wenn sich die Allokation aendert.
  - Zwischen den Umschichtungen laufen die Gewichte mit den Kursen (buy & hold). Nicht investiertes Kapital (Cash) liegt
    wie in den wikifolios im Geldmarkt-ETF XEON (CASH_IN, Tagesrendite des ETF, ohne eigene Handelskosten: Spread ~0,01 %).
  - Kosten: COST je umgeschichtetem Euro (Spread/Gebuehr, Annahme).
  - Kurse: Produktkurse von Yahoo (liquideste Notierung); USD- und Pence-Notierungen (London) mit EURUSD bzw. EURGBP
    in EUR umgerechnet. Bitcoin: BTC-EUR als
    Naeherung fuer ein 1x-Bitcoin-ETP (ohne dessen Gebuehr).
MR-Rebound-GTAA und 1xGTAA mit langer Historie (LONG): vor dem ersten eigenen Kurs eines Produkts wird eine Ersatzreihe
angehaengt (PROXY: 3x-Produkte synthetisch aus der taeglichen Rendite des Basis-ETFs mal Hebel, minus Finanzierung
(Hebel-1) x US-T-Bill-Satz (^IRX) und minus der am echten Produkt kalibrierten Restkosten; 1x-Produkte direkt aus dem
Basis-ETF). Beide Kurven beginnen wie die uebrigen mit dem ersten Kurs des 3x IEF (12/2014). 1xGTAA rechnet dafuer seine
Entscheidungen mit einer EMU-Value-Ersatzreihe vor 08/2022 (gtaa1x_long.py).
Benchmark: MSCI ACWI (iShares MSCI ACWI UCITS, Xetra IUSQ, EUR) gekauft und gehalten, ab demselben Starttag.
Mischungen: Mix A = 1/3 levTipsRegime + 2/3 levGTAA, Mix B = je 1/3 levTipsRegime, 1xGTAA, levGTAA; monatlich
(1. Handelstag) auf die Zielanteile zurueckgesetzt, mit COST auf den umgeschichteten Anteil.
"""
import json, math, os
import numpy as np, pandas as pd

COST = 0.001
CASH_IN = "MM"   # Cash der Strategien waechst mit dem Geldmarkt-ETF XEON (None = unverzinst)
PRODUCTS = {   # key: (Name, ISIN, Yahoo-Ticker, Waehrung)
    "NDX3": ("WisdomTree NASDAQ 100 3x Daily Leveraged", "IE00BLRPRL42", "QQQ3.L", "USD"),
    "SPX3": ("WisdomTree S&P 500 3x Daily Leveraged", "IE00B7Y34M31", "3USL.L", "USD"),
    "UST3": ("WisdomTree US Treasuries 10Y 3x Daily Leveraged", "IE00BKT09032", "3TYL.L", "GBp"),   # 3TYL.MI: zu viele Tage ohne Kurs
    "GOLD3": ("WisdomTree Gold 3x Daily Leveraged", "IE00B8HGT870", "3GOL.L", "USD"),
    "BTC1": ("iShares Bitcoin ETP", "XS2940466316", "BTC-EUR", "EUR"),   # Verlauf BTC-EUR (länger), Stückkurs IB1T.DE
    "BTCW": ("WisdomTree Physical Bitcoin", "GB00BJYDH287", "BTCW.L", "USD"),   # im wikifolio LevGTAA gehalten (nur Rechner)
    "EM3": ("WisdomTree Emerging Markets 3x Daily Leveraged", "IE00BYTYHN28", "3EML.L", "USD"),
    "IND3": ("Leverage Shares 3x Long India", "XS2595675302", "IND3.L", "USD"),
    "NDX1": ("iShares Nasdaq 100 UCITS", "IE00B53SZB19", "SXRV.DE", "EUR"),
    "EMSC": ("SPDR MSCI EM Small Cap UCITS", "IE00B48X4842", "SPYX.DE", "EUR"),
    "EMUV": ("Amundi MSCI EMU Value UCITS", "LU1598690169", "AW1T.DE", "EUR"),
    "UST710": ("iShares $ Treasury 7-10y UCITS", "IE00B1FZS798", "IDTM.L", "USD"),
    "XGOLD": ("Xetra-Gold", "DE000A0S9GB0", "4GLD.DE", "EUR"),
    "CMDTY": ("WisdomTree Enhanced Commodity UCITS USD Acc", "IE00BYMLZY74", "WCOA.L", "USD"),
    "MM": ("Xtrackers II EUR Overnight Rate Swap UCITS ETF 1C", "LU0290358497", "XEON.DE", "EUR"),   # Cash-Baustein der wikifolios
    # nur fuer das Vergleichsmodell 3xGTAA (kein Bot, nicht im Rechner)
    "EU503": ("WisdomTree EURO STOXX 50 3x Daily Leveraged", "", "3EUL.L", "EUR"),
    "WTI2": ("WisdomTree WTI Crude Oil 2x Daily Leveraged", "", "LOIL.MI", "EUR"),
    # nur Benchmark (kein Bot, nicht im Rechner): iShares MSCI ACWI UCITS ETF USD (Acc), IE00B6R52259, Xetra IUSQ
    "ACWI": ("iShares MSCI ACWI UCITS ETF USD (Acc)", "", "IUSQ.DE", "EUR"),
}
# Ersatzreihen vor dem ersten eigenen Kurs (nur fuer LONG): Produkt -> (Basis-ETF bei Yahoo, USD; Hebel; Restkosten p. a.
# ueber der Finanzierung). Restkosten so kalibriert, dass die synthetische Reihe im Zeitraum mit echten Kursen dieselbe
# Rendite p. a. hat wie das Produkt (Stand 11/2026, Wochenrenditen-Korrelation 0,96 bzw. 0,95).
PROXY = {
    "EM3": ("EEM", 3, 0.028),     # WisdomTree EM 3x (3EML.L ab 03/2016) <- 3x iShares MSCI Emerging Markets
    "IND3": ("INDA", 3, 0.066),   # Leverage Shares 3x India (IND3.L ab 05/2023) <- 3x iShares MSCI India (Basis des Produkts)
    "EMUV": ("EZU", 1, 0.0),      # Amundi MSCI EMU Value (AW1T.DE ab 08/2022) <- iShares MSCI EMU (breiter Index, gleiche Region)
    "CMDTY": ("DBC", 1, 0.0),     # WisdomTree Enhanced Commodity (WCOA.L ab 04/2016) <- Invesco DB Commodity (Signal-ETF des Bots)
}
RF = "^IRX"                       # 13-Wochen-T-Bill (% p. a.) als Finanzierungssatz der Hebelprodukte
# Fehlerhafte Yahoo-Historie: vor dem Datum statt des Produktkurses die Nachbildung (Basis-ETF, Hebel, Restkosten p. a. ueber
# der Finanzierung, kalibriert am sauberen Zeitraum 05/2018-11/2026). 3TYL.L: Einheitenwechsel am 20.04.2017 (Kurs -23 %,
# IEF unveraendert), bis zu 94 Tage eingefrorene Kurse, Sprung am 27.04.2018 (-13 %).
CLEAN_FROM = {"UST3": ("2018-05-01", ("IEF", 3, 0.0086))}
# Basis je Hebelprodukt fuer die Ausreisser-Pruefung (Kurs springt und am Folgetag zurueck, die Basis bewegt sich kaum)
SPIKE_BASE = {"NDX3": ("QQQ", 3), "SPX3": ("SPY", 3), "UST3": ("IEF", 3), "GOLD3": ("GLD", 3), "EM3": ("EEM", 3),
              "IND3": ("INDA", 3), "EU503": ("FEZ", 3), "WTI2": ("USO", 2)}
LONG = ("mrrebound", "1xgtaa")
LAST_PX = {"BTC1": ("IB1T.DE", "EUR")}   # Kurs je Stück für den Rechner, wenn der Verlauf von einem anderen Ticker kommt

MAP = {   # Strategie-Baustein -> Produkt
    "levgtaa": {"NASDAQ100": "NDX3", "BTC": "BTC1", "UST_IEF": "UST3", "GOLD": "GOLD3"},
    "mrrebound": {"NASDAQ100": "NDX3", "EM": "EM3", "INDIA": "IND3", "TLT_LONG": "UST3"},   # Anleihe 3x IEF (bis 10/2026: 5x TLT)
    "1xgtaa": {"NASDAQ100": "NDX1", "EM_SMALLCAP": "EMSC", "EMU_VALUE": "EMUV", "BONDS_7_10": "UST710", "GOLD": "XGOLD",
               "COMMODITIES": "CMDTY", "CASH_USD": "MM"},   # Geldmarkt-Baustein: Signal BIL, gehalten XEON (wie der Bot ab 30.11.2026)
    "3xgtaa": {"NASDAQ100": "NDX3", "BTC": "BTC1", "UST_IEF": "UST3", "GOLD": "GOLD3", "EU50": "EU503", "WTI": "WTI2"},
}
SPX_SHARE = 1.0     # levTipsRegime im Markt: 100 % 3x S&P 500 (seit 28.10.2026 ohne Bitcoin; Bot: SPX_WEIGHT)
STATE_W = {"MARKET": {"SPX3": SPX_SHARE, "BTC1": 1 - SPX_SHARE}, "IEF": {"UST3": 1.0}, "CASH": {}}
LABEL = {"levgtaa": "levGTAA", "levtips": "levTipsRegime", "levtips_old": "levTipsRegime (alte Regel ohne IEF)",
         "1xgtaa": "1xGTAA", "mrrebound": "MR-Rebound-GTAA", "3xgtaa": "3xGTAA (Vergleichsmodell, kein Bot)",
         "acwi": "MSCI ACWI (Benchmark, iShares IUSQ, EUR)",
         "mix_a": "Mix A: 1/3 levTipsRegime + 2/3 levGTAA", "mix_b": "Mix B: je 1/3 levTipsRegime, 1xGTAA, levGTAA"}
MIXES = {"mix_a": {"levtips": 1 / 3, "levgtaa": 2 / 3}, "mix_b": {"levtips": 1 / 3, "1xgtaa": 1 / 3, "levgtaa": 1 / 3}}   # gleichgewichtet (ab 29.10.2026)
WF_START = "2026-10-01"   # Erstellung beider wikifolios (Index 100)
WF_FEE_CERT, WF_FEE_PERF = 0.0095, 0.05   # wikifolio-Gebuehren beider wikifolios (Zertifikate- und Performancegebuehr)


def load_prices(grid):
    import yahoo_compat as YC                                  # yfinance, Rückfall yahooquery 2.x/3.x
    tick = sorted({p[2] for p in PRODUCTS.values()} | {t for t, _ in LAST_PX.values()} | {"EURUSD=X", "EURGBP=X", RF}
                  | {b for b, _, _ in PROXY.values()} | {b for b, _ in SPIKE_BASE.values()}
                  | {spec[0] for _, spec in CLEAN_FROM.values()})
    h = YC.history(tick, period="max", adj_ohlc=True, asynchronous=True)
    out, issues = {}, []
    for t in tick:
        try:
            s = h.loc[t]["close"]
        except KeyError:
            issues.append(f"{t}: keine Kurse"); continue
        s.index = pd.to_datetime([str(x)[:10] for x in s.index])
        s = pd.to_numeric(s, errors="coerce").dropna()
        s = s[(s > 0) & ~s.index.duplicated(keep="last")].sort_index()
        out[t] = s
    # Juengste Tage gezielt nachladen: in der Antwort auf period="max" fehlt der letzte Tageskurs zeitweise (z. B. am
    # 31.10.2026 nachts bei QQQ3.L) – dann wuerde der Vortag fortgeschrieben und die Kurve verfaelscht
    try:
        hr = YC.history(tick, period="1mo", adj_ohlc=True, asynchronous=True)
        for t in tick:
            try:
                s = hr.loc[t]["close"]
            except Exception:
                continue
            s.index = pd.to_datetime([str(x)[:10] for x in s.index])
            s = pd.to_numeric(s, errors="coerce").dropna()
            s = s[(s > 0) & ~s.index.duplicated(keep="last")].sort_index()
            out[t] = pd.concat([out[t], s]) if t in out else s
            out[t] = out[t][~out[t].index.duplicated(keep="last")].sort_index()
    except Exception as e:
        issues.append(f"juengste Kurse nicht nachgeladen ({type(e).__name__})")
    _quote_fill(tick, out, issues)
    fx = {"USD": out["EURUSD=X"], "GBp": out["EURGBP=X"] * 100}    # Kurs in Fremdwaehrung je 1 EUR (Pence: x100)
    prices, last, own, lng = {}, {}, {}, {}
    for k, (name, isin, t, ccy) in PRODUCTS.items():
        if t not in out:
            continue
        s = out[t]
        if k in SPIKE_BASE and SPIKE_BASE[k][0] in out:
            s, n = _despike(s, out[SPIKE_BASE[k][0]], SPIKE_BASE[k][1])
            if n:
                issues.append(f"{t}: {n} Ausreissertag(e) korrigiert (Kurs sprang und am Folgetag zurueck, Basis kaum bewegt)")
        if ccy in fx:                                          # USD- bzw. Pence-Notierung -> EUR
            f = fx[ccy].reindex(s.index.union(fx[ccy].index)).ffill().reindex(s.index)
            s = (s / f).dropna()
        last[k] = (float(s.iloc[-1]), s.index[-1].date().isoformat())   # echter letzter Kurs in EUR (fuer den Rechner)
        own[k] = s.index[-1]                                   # letzter Tag mit eigenem Kurs (nicht fortgeschrieben)
        if k in LAST_PX and LAST_PX[k][0] in out and LAST_PX[k][1] == "EUR":
            q = out[LAST_PX[k][0]]
            last[k] = (float(q.iloc[-1]), q.index[-1].date().isoformat())
        r = s.pct_change()
        bad = r.abs() > 0.6                                    # Datenfehler (z. B. Pence/Dollar-Verwechslung)
        if bad.any():
            # an diesen Tagen die Tagesrendite der Basis x Hebel einsetzen (z. B. 3USL.L 26.-28.06.2017: 22,9 -> 458 -> 447
            # -> 22,9; mit 0 % ginge der echte Tag 28.06. mit S&P +0,9 % x 3 verloren), ohne Basis 0 %
            fill = 0.0
            if k in SPIKE_BASE and SPIKE_BASE[k][0] in out:
                b, lev = out[SPIKE_BASE[k][0]], SPIKE_BASE[k][1]
                rb = b.reindex(b.index.union(s.index)).ffill().reindex(s.index).pct_change().fillna(0.0)
                u = fx["USD"].reindex(fx["USD"].index.union(s.index)).ffill().reindex(s.index)   # Basis in USD -> EUR
                fill = ((1 + lev * rb) * (u.shift(1) / u) - 1).fillna(lev * rb)
            issues.append(f"{t}: {int(bad.sum())} unplausible Tagesbewegungen > 60 % durch {'Basis x Hebel' if k in SPIKE_BASE else '0 %'} ersetzt "
                          f"({', '.join(d.strftime('%d.%m.%Y') for d in r.index[bad])})")
            r = r.mask(bad, fill)
            s = s.iloc[0] * (1 + r.fillna(0)).cumprod()
        if k in CLEAN_FROM:
            try:
                s = _splice(s, CLEAN_FROM[k][0], CLEAN_FROM[k][1], out, fx["USD"])
            except Exception as e:
                issues.append(f"{k}: Nachbildung vor {CLEAN_FROM[k][0]} nicht moeglich ({type(e).__name__}: {e})")
        on = s.reindex(s.index.union(grid)).ffill().reindex(grid)
        on[grid < s.index[0]] = np.nan
        prices[k] = on
        if k in PROXY:
            try:
                lng[k] = _chain(s, k, out, fx["USD"], grid)
            except Exception as e:
                issues.append(f"{k}: Ersatzreihe {PROXY[k][0]} nicht verkettet ({type(e).__name__}: {e})")
    prices_long = {**prices, **lng}
    return prices, last, issues, own, prices_long


def _quote_fill(tick, out, issues):
    """Yahoo liefert den Tagesschluss von London-/Xetra-Notierungen in der Historie teils erst Tage spaeter (z. B. der
    20.11.2026 am Samstag noch nicht), die Kursabfrage hat ihn kurz nach Handelsschluss. Fehlt der Tag in der Historie,
    ihn von dort ergaenzen: nur bei geschlossener Boerse, fuer einen Werktag nach dem letzten Historien-Tag und hoechstens
    bis heute. Waehrung wie in der Historie (Yahoo nennt beide gleich, z. B. GBp)."""
    try:
        import yahoo_compat as YC
        from zoneinfo import ZoneInfo
        today = pd.Timestamp.now(tz=ZoneInfo("Europe/Berlin")).tz_localize(None).normalize()
        q = YC.price([t for t in tick if t in out])
    except Exception as e:
        issues.append(f"Kursabfrage fuer fehlende Tagesschluesse nicht moeglich ({type(e).__name__})")
        return
    added = []
    for t in tick:
        x = q.get(t) if isinstance(q, dict) else None
        if t not in out or not isinstance(x, dict) or x.get("marketState") == "REGULAR":
            continue
        try:
            px, d = float(x.get("regularMarketPrice") or 0), pd.Timestamp(str(x.get("regularMarketTime"))[:10])
        except (TypeError, ValueError):
            continue
        if px > 0 and d > out[t].index[-1] and d <= today and d.dayofweek < 5:
            out[t] = pd.concat([out[t], pd.Series([px], index=[d])]).sort_index()
            added.append(t)
    if added:
        issues.append(f"Tagesschluss aus der Kursabfrage ergaenzt (Historie bei Yahoo noch ohne): {', '.join(added)}")


def _despike(s, base, lev, jump=0.08, back=0.03):
    """Ein-Tages-Ausreisser der Yahoo-Historie (z. B. 3TYL.L 24.10.2025: 6025 -> 8020 -> 6000) durch den Vortageskurs
    ersetzen: Sprung > 8 %, am Folgetag zurueck (beide Tage zusammen < 3 %) und die Basis erklaert ihn nicht (an beiden
    Tagen weniger als ein Drittel der Bewegung minus 5 Punkte; echte grosse Tage mit London/New-York-Zeitversatz bleiben)."""
    s = s.copy(); n = 0
    rb = base.pct_change().reindex(s.index).fillna(0.0) * lev
    r = s.pct_change()
    for i in range(1, len(s) - 1):
        a, b = r.iloc[i], r.iloc[i + 1]
        if (abs(a) > jump and abs(b) > jump and a * b < 0 and abs((1 + a) * (1 + b) - 1) < back
                and abs(a) > 3 * abs(rb.iloc[i]) + 0.05 and abs(b) > 3 * abs(rb.iloc[i + 1]) + 0.05):
            s.iloc[i] = s.iloc[i - 1]; n += 1
            r = s.pct_change()
    return s, n


def _synth(spec, out, usd):
    """Nachbildung in EUR: Hebel x Tagesrendite des Basis-ETFs - (Hebel-1) x T-Bill - Restkosten."""
    base, lev, cost = spec
    r = out[base].pct_change().dropna()
    if lev != 1:
        rf = out[RF].reindex(r.index.union(out[RF].index)).ffill().reindex(r.index).fillna(0) / 100 / 252
        r = lev * r - (lev - 1) * rf - cost / 252
    else:
        r = r - cost / 252
    syn = (1 + r).cumprod()
    return (syn / usd.reindex(syn.index.union(usd.index)).ffill().reindex(syn.index)).dropna()   # USD -> EUR


def _splice(s, from_date, spec, out, usd):
    """Produktreihe s (EUR) vor from_date durch die Nachbildung ersetzen; Beginn der Reihe bleibt gleich."""
    real = s[s.index >= pd.Timestamp(from_date)]
    syn = _synth(spec, out, usd)
    at = syn[syn.index <= real.index[0]]
    if not len(at) or syn.index[0] > s.index[0]:
        raise RuntimeError(f"Basis {spec[0]} reicht nicht bis {s.index[0].date()}")
    pre = syn[(syn.index >= s.index[0]) & (syn.index < real.index[0])] / at.iloc[-1] * real.iloc[0]
    return pd.concat([pre, real]).sort_index()


def _chain(s, k, out, usd, grid):
    """Produktreihe s (EUR) vor ihrem ersten Kurs mit der Ersatzreihe aus PROXY[k] verlaengern (auf dem Gitter)."""
    base, lev, cost = PROXY[k]
    b = out[base]
    r = b.pct_change().dropna()
    if lev != 1:
        rf = out[RF].reindex(r.index.union(out[RF].index)).ffill().reindex(r.index).fillna(0) / 100 / 252
        r = lev * r - (lev - 1) * rf - cost / 252
    else:
        r = r - cost / 252
    syn = (1 + r).cumprod()
    syn = (syn / usd.reindex(syn.index.union(usd.index)).ffill().reindex(syn.index)).dropna()   # USD -> EUR
    first = s.index[0]
    at = syn[syn.index <= first]
    if not len(at) or syn.index[0] >= first:
        raise RuntimeError(f"keine Kurse vor {first.date()}")
    pre = syn[syn.index < first] / at.iloc[-1] * s.iloc[0]   # am ersten echten Kurs angeschlossen
    full = pd.concat([pre, s])
    on = full.reindex(full.index.union(grid)).ffill().reindex(grid)
    on[grid < full.index[0]] = np.nan
    return on


def targets(mode, dec):
    """-> Liste (signal_date, {produkt: gewicht}, monatlich?)"""
    rows = []
    for _, r in dec.iterrows():
        if mode in ("levtips", "levtips_old"):
            w = dict(STATE_W[r["state" if mode == "levtips" else "state_old"]])
        else:
            w = {MAP[mode][a]: float(r[a]) for a in MAP[mode] if a in r and float(r[a]) > 1e-6}
        rows.append((pd.Timestamp(r["date"]), w, r["rebalance"] == "monthly"))
    return rows


XETRA_OPEN = None   # Xetra-Handelstage (gesetzt in run): an Xetra-Feiertagen wird erst am naechsten Xetra-Tag gehandelt


def simulate(mode, dec, prices, grid, own=None, issues=None, not_before=None, cash_in=CASH_IN):
    tg = targets(mode, dec)
    used = sorted({p for _, w, _ in tg for p in w} | ({"SPX3", "BTC1", "UST3"} if mode.startswith("levtips") else set()))
    first = max(prices[p].first_valid_index() for p in used)
    if not_before is not None:
        first = max(first, not_before)
    gi = {d: i for i, d in enumerate(grid)}
    execs = {}                                                 # Handelstag-Index -> Zielgewichte
    prev = None
    for d, w, monthly in tg:
        pos = grid.searchsorted(d, side="right")               # naechster Handelstag nach dem Signal
        while XETRA_OPEN is not None and pos < len(grid) and grid[pos] not in XETRA_OPEN:
            pos += 1                                           # wie im wikifolio: Xetra zu -> naechster Xetra-Tag
        if pos >= len(grid):
            continue
        sig = tuple(sorted((k, round(v, 4)) for k, v in w.items()))
        if monthly or sig != prev:
            execs[pos] = w
        prev = sig
    if not execs:
        raise RuntimeError(f"{mode}: keine Entscheidungen")
    start = max(grid.searchsorted(first), min(execs))         # erst, wenn alle Produkte Kurse haben und der Bot entschieden hat
    w0 = execs[max(p for p in execs if p <= start)]
    mm = prices.get(cash_in) if cash_in else None              # Geldmarkt-ETF fuer das Cash (XEON)
    V, units, out, miss_at = 100.0, {}, [], []
    for j in range(start, len(grid)):
        px = {p: prices[p].iloc[j] for p in used}
        held = [p for p, u in units.items() if p != "cash" and u > 0]
        miss_at.append([p for p in held if own and p in own and grid[j] > own[p]])   # Positionen ohne eigenen Kurs an diesem Tag
        if j > start and mm is not None and units.get("cash", 0.0) > 0:
            a, b = mm.iloc[j - 1], mm.iloc[j]
            if np.isfinite(a) and np.isfinite(b) and a > 0:
                units["cash"] *= b / a                         # Cash verzinst sich mit dem Geldmarkt-ETF
        if j > start:
            V = units.get("cash", 0.0) + sum(u * px[p] for p, u in units.items() if p != "cash")
        w = w0 if j == start else execs.get(j)
        if w is not None:
            cur = {p: (units.get(p, 0.0) * px[p]) for p in used}
            tgt = {p: V * w.get(p, 0.0) for p in used}
            turn = sum(abs(tgt[p] - cur[p]) for p in used) if j > start else V * sum(w.values())
            V -= COST * turn
            units = {p: V * w.get(p, 0.0) / px[p] for p in used if w.get(p, 0.0) > 0}
            units["cash"] = V * (1 - sum(w.values()))
            V = units["cash"] + sum(u * px[p] for p, u in units.items() if p != "cash")
        out.append(V)
    s = pd.Series(out, index=grid[start:])
    # Am Ende ohne eigenen Kurs einer gehaltenen Position (Kurs noch nicht geliefert): dort enden statt den Vortag
    # fortzuschreiben (sonst sieht ein Tag mit z. B. -10 % im 3x-Produkt wie ein ruhiger Tag aus)
    n = len(s)
    while n > 1 and miss_at[n - 1]:
        n -= 1
    if n < len(s):
        miss = sorted({p for x in miss_at[n:] for p in x})
        if issues is not None:
            issues.append(f"{mode}: Kurs vom {s.index[-1].date():%d.%m.} fehlt noch bei {', '.join(PRODUCTS[p][2] for p in miss)} – Kurve endet am {s.index[n - 1].date():%d.%m.}")
        s = s.iloc[:n]
    return s


def mix(series, weights, grid):
    idx = grid[(grid >= max(series[k].index[0] for k in weights)) & (grid <= min(series[k].index[-1] for k in weights))]
    eq = pd.DataFrame({k: series[k].reindex(idx) for k in weights}).ffill()
    V, units, out, month = 100.0, None, [], None
    for d, row in eq.iterrows():
        if units is not None:
            V = sum(units[k] * row[k] for k in weights)
        if units is None or d.month != month:                  # 1. Handelstag des Monats: auf Zielanteile
            if units is not None:                              # Kosten auf den umgeschichteten Anteil (wie bei den Strategien)
                V *= 1 - COST * sum(abs(units[k] * row[k] / V - w) for k, w in weights.items())
            units = {k: V * w / row[k] for k, w in weights.items()}
            month = d.month
        out.append(V)
    return pd.Series(out, index=idx)


def stats(s):
    r = s.pct_change().dropna()
    yrs = (s.index[-1] - s.index[0]).days / 365.25
    dd = s / s.cummax() - 1
    m = s.resample("ME").last()
    mr = m.pct_change().dropna()
    first_m = m.iloc[0] / s.iloc[0] - 1
    mr = pd.concat([pd.Series([first_m], index=[m.index[0]]), mr]) if len(m) else mr
    y0 = s[s.index < pd.Timestamp(f"{s.index[-1].year}-01-01")]
    a1 = s[s.index <= s.index[-1] - pd.Timedelta(days=365)]
    down = r[r < 0]
    # hoechster Stand in den naechsten 21 Handelstagen je Starttag (fuer den Gebuehren-Puffer: wikifolio nimmt die
    # Performancegebuehr bei jedem neuen Hoch, auch wenn der Kurs bis Monatsende wieder faellt)
    v = s.values
    hi = np.array([v[i + 1:i + 22].max() / v[i] - 1 for i in range(len(v) - 21)]) if len(v) > 42 else np.array([])
    hi2 = np.array([v[i + 1:i + 3].max() / v[i] - 1 for i in range(len(v) - 2)]) if len(v) > 42 else np.array([])   # 2 Handelstage (Cash-Waechter)
    return {
        "start": s.index[0].date().isoformat(), "end": s.index[-1].date().isoformat(), "years": round(yrs, 2),
        "total": s.iloc[-1] / s.iloc[0] - 1,
        "cagr": (s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1 if yrs > 0.25 else None,
        "vol": r.std() * math.sqrt(252), "vol1y": r.iloc[-252:].std() * math.sqrt(252) if len(r) >= 252 else None, "maxdd": dd.min(), "maxdd_date": dd.idxmin().date().isoformat(), "dd_now": dd.iloc[-1],
        "sharpe": (r.mean() / r.std() * math.sqrt(252)) if r.std() > 0 else None,
        "sortino": (r.mean() / down.std() * math.sqrt(252)) if len(down) > 1 and down.std() > 0 else None,
        "ytd": s.iloc[-1] / y0.iloc[-1] - 1 if len(y0) else None,
        "y1": s.iloc[-1] / a1.iloc[-1] - 1 if len(a1) else None,
        "best_month": mr.max(), "worst_month": mr.min(), "pos_months": float((mr > 0).mean()),
        "hi1m_q90": float(np.quantile(hi, 0.9)) if len(hi) else None, "hi1m_q95": float(np.quantile(hi, 0.95)) if len(hi) else None,
        "hi2d_q95": float(np.quantile(hi2, 0.95)) if len(hi2) else None,
    }, mr


# Bausteine je Strategie fuer die Tabelle „Wertentwicklung der Bausteine“ (Strategie-Key wie in allocations.json,
# Baustein-Name wie im Bot -> Produkt). Cash = Geldmarkt-ETF der wikifolios; 1xGTAA: Geldmarkt-Baustein laut MAP.
ASSET_ROWS = {
    "levgtaa": [(a, p) for a, p in MAP["levgtaa"].items()] + [("CASH", "MM")],
    "levtipsregime": [("SP500", "SPX3"), ("UST_IEF", "UST3"), ("CASH", "MM")],
    "1xgtaa": [(a, p) for a, p in MAP["1xgtaa"].items()],
    "mrreboundgtaa": [(a, p) for a, p in MAP["mrrebound"].items()] + [("CASH", "MM")],
}


def asset_perf(prices, own):
    """Rendite der gehandelten Produkte in EUR je Baustein: 1 Monat, seit Monatsbeginn (MTD), seit Jahresbeginn (YTD),
    1 Jahr – aus den echten Schlusskursen (ohne Ersatzreihen), Basis = letzter Kurs am bzw. vor dem Stichtag."""
    out = []
    for strat, rows in ASSET_ROWS.items():
        for asset, k in rows:
            if k not in prices or k not in own:
                continue
            p = prices[k][prices[k].index <= own[k]].dropna()
            if len(p) < 2:
                continue
            d, last = p.index[-1], float(p.iloc[-1])

            def ret(cut, incl=False):
                b = p[p.index <= cut] if incl else p[p.index < cut]
                return round(last / float(b.iloc[-1]) - 1, 5) if len(b) else None
            out.append({"strategy": strat, "asset": asset, "product": k, "name": PRODUCTS[k][0], "isin": PRODUCTS[k][1],
                        "date": d.date().isoformat(), "price_eur": round(last, 4),
                        "m1": ret(d - pd.DateOffset(months=1), True), "mtd": ret(d.replace(day=1)),
                        "ytd": ret(pd.Timestamp(d.year, 1, 1)), "y1": ret(d - pd.DateOffset(years=1), True)})
    return out


def run(work, out_dir, grid_start="2009-01-01"):
    import pandas_market_calendars as mcal
    end = pd.Timestamp.today().normalize()
    sched = mcal.get_calendar("XNYS").schedule(start_date=grid_start, end_date=end)
    grid = pd.DatetimeIndex(pd.to_datetime(sched.index.date))
    global XETRA_OPEN
    try:
        xs = mcal.get_calendar("XETR").schedule(start_date=grid_start, end_date=end + pd.Timedelta(days=14))
        XETRA_OPEN = set(pd.to_datetime(xs.index.date))
    except Exception as e:
        print("Xetra-Kalender nicht verfügbar (Handel am nächsten US-Handelstag):", e)
        XETRA_OPEN = None
    dec = {m: pd.read_csv(os.path.join(work, f"decisions_{m}.csv")) for m in ("levgtaa", "mrrebound", "1xgtaa", "levtips")}
    f3 = os.path.join(work, "decisions_3xgtaa.csv")              # Vergleichsmodell (gtaa3x.py); fehlt es, laufen die anderen weiter
    if os.path.exists(f3):
        dec["3xgtaa"] = pd.read_csv(f3)
    pre_issues = []
    try:                                                         # Ersatzreihen-Hinweise von gtaa3x.py (CL=F / ^STOXX50E)
        with open(f3 + ".meta.json") as fh:
            pre_issues += json.load(fh).get("notes", [])
    except FileNotFoundError:
        pass
    except Exception as e:
        pre_issues.append(f"3xGTAA: Quellen-Info nicht lesbar ({type(e).__name__})")
    last_signal = max(pd.Timestamp(d["date"].iloc[-1]) for d in dec.values())
    nxt = grid.searchsorted(last_signal, side="right")            # Handelstag nach dem letzten Signal (falls schon im Kalender)
    if nxt < len(grid):
        grid = grid[grid <= grid[nxt]]
    fl = os.path.join(work, "decisions_1xgtaa_long.csv")        # 1xGTAA mit EMU-Value-Ersatzreihe (gtaa1x_long.py)
    if os.path.exists(fl):
        dec["1xgtaa_long"] = pd.read_csv(fl)
    prices, last, issues, own, prices_long = load_prices(grid)
    issues = pre_issues + issues
    series, proxy_until = {}, {}
    for m in ("levgtaa", "levtips"):
        series[m] = simulate(m, dec[m], prices, grid, own, issues)
    t0 = prices["UST3"].first_valid_index()                    # gemeinsamer Start der langen Kurven (erster 3x-IEF-Kurs)
    for m in LONG:
        d = dec.get("1xgtaa_long") if m == "1xgtaa" else dec[m]
        if d is None:
            issues.append("1xGTAA: keine lange Entscheidungshistorie (gtaa1x_long.py) – Kurve nur mit echten Kursen")
            series[m] = simulate(m, dec[m], prices, grid, own, issues)
            continue
        try:
            series[m] = simulate(m, d, prices_long, grid, own, issues, not_before=t0)
        except Exception as e:
            issues.append(f"{LABEL[m]}: lange Historie nicht gerechnet ({type(e).__name__}: {e}) – nur echte Kurse")
            series[m] = simulate(m, dec[m], prices, grid, own, issues)
            continue
        # bis wann Ersatzdaten im Spiel sind: letzter Tag vor dem ersten eigenen Kurs eines Produkts der Strategie
        # bzw. (1xGTAA) vor dem ersten Signal mit echtem EMU-Value-Kurs
        prods = set(MAP[m].values())
        ends = [prices[p].first_valid_index() for p in prods & set(PROXY) if p in prices_long and prices_long[p] is not prices[p]]
        if m == "1xgtaa" and "proxy" in d.columns and d["proxy"].any():
            last_px = int(np.where(d["proxy"].values == 1)[0][-1])
            look = 252                                         # laengster Rueckblick des Signals (12-Monats-Momentum)
            if last_px + look < len(d):                        # bis dahin reicht das Signal noch in die Ersatzreihe
                ends.append(pd.Timestamp(d["date"].iloc[last_px + look]))
        ends = [e for e in ends if e > series[m].index[0]]
        if ends:
            proxy_until[m] = (max(ends) - pd.Timedelta(days=1)).date().isoformat()
    if "ACWI" in prices:                                       # Benchmark: gekauft und gehalten ab dem gemeinsamen Start
        a = prices["ACWI"][(grid >= t0) & (grid <= own["ACWI"])].dropna()
        series["acwi"] = a / a.iloc[0] * 100
    else:
        issues.append("MSCI ACWI (IUSQ.DE): keine Kurse")
    if "3xgtaa" in dec:
        try:
            series["3xgtaa"] = simulate("3xgtaa", dec["3xgtaa"], prices, grid, own, issues)
        except Exception as e:
            issues.append(f"3xGTAA nicht gerechnet ({type(e).__name__}: {e})")
    else:
        issues.append("3xGTAA: keine Entscheidungen (gtaa3x.py)")
    if "state_old" in dec["levtips"].columns:
        series["levtips_old"] = simulate("levtips_old", dec["levtips"], prices, grid, own, issues)
    for k, w in MIXES.items():
        series[k] = mix(series, w, grid)
    # Nachbildung fehlerhafter Produkthistorie (CLEAN_FROM) in der Kennzahlen-Tabelle ausweisen
    for m in [x for x in series if x in MAP or x.startswith("levtips")]:
        prods = {"SPX3", "BTC1", "UST3"} if m.startswith("levtips") else set(MAP[m].values())
        for p, (d0, _) in CLEAN_FROM.items():
            e = (pd.Timestamp(d0) - pd.Timedelta(days=1)).date().isoformat()
            if p in prods and series[m].index[0] < pd.Timestamp(d0) and e > (proxy_until.get(m) or ""):
                proxy_until[m] = e
    for k, w in MIXES.items():
        ends = [proxy_until[c] for c in w if proxy_until.get(c)]
        if ends:
            proxy_until[k] = max(ends)
    order = ["levgtaa", "levtips", "1xgtaa", "mrrebound", "3xgtaa", "levtips_old", *MIXES, "acwi"]   # Tabellen-Reihenfolge
    series = {k: series[k] for k in order if k in series}

    # Kennzahlen, Monatsrenditen
    st, months = [], []
    for k, s in series.items():
        d, mr = stats(s)
        st.append({"key": k, "label": LABEL[k], "proxy_until": proxy_until.get(k), **{a: (None if v is None or (isinstance(v, float) and not math.isfinite(v)) else
                                                       (round(v, 5) if isinstance(v, float) else v)) for a, v in d.items()}})
        months += [{"month": i.strftime("%Y-%m"), "key": k, "ret": round(float(v), 5)} for i, v in mr.items()]
    # Equity (Index 100 je Start), woechentlich ausgeduennt bis auf die letzten 400 Tage
    eq = pd.DataFrame(series)
    keep = (eq.index >= eq.index[-1] - pd.Timedelta(days=400)) | (eq.index.dayofweek == 4)
    eq = eq[keep].round(3)
    eq.index.name = "date"
    eq.reset_index().assign(date=lambda x: x["date"].dt.strftime("%Y-%m-%d")).to_csv(os.path.join(out_dir, "equity.csv"), index=False)
    # Risiko-Verlauf aus den Tageswerten, gleich ausgeduennt wie equity.csv; die Seite zeichnet daraus Drawdown- und Vola-Chart.
    #   dd_<k>:  Drawdown = Abstand zum EIGENEN bisher hoechsten Stand der Strategie (High-Water-Mark, seit Beginn der Kurve)
    #   hd_<k>:  Tage seit diesem Hoch (Datum des Hochs = Zeilendatum - hd; 0 = neues Hoch an diesem Tag)
    #   vol_<k>: Vola der letzten 12 Monate = Standardabweichung der 252 Tagesrenditen bis zu diesem Tag x Wurzel(252)
    #            (gleiche Rechnung wie die Kennzahl „Vola“, nur rollierend; erst ab einem vollen Jahr Daten)
    # Wochenzeilen (vor den letzten 400 Tagen): Tag mit dem tiefsten Drawdown der Woche (so bleibt jedes Tief aus „Max-DD“
    # sichtbar), hd passend zu diesem Tag.
    risk, cut = {}, eq.index[-1] - pd.Timedelta(days=400)
    for k, s in series.items():
        s = s.dropna()
        peak = s.cummax()
        dd = s / peak - 1
        hw = pd.Series(s.index.where(s >= peak), index=s.index).ffill()          # Datum des letzten Hochs je Tag
        v = dd.values
        j = np.arange(len(v))
        if len(v) >= 5:                                     # Tag des Wochentiefs (5 Handelstage; bei Gleichstand der juengste)
            win = np.lib.stride_tricks.sliding_window_view(v, 5)
            j[4:] = np.arange(4, len(v)) - win[:, ::-1].argmin(axis=1)
        for i in range(min(4, len(v))):
            j[i] = i - int(np.argmin(v[:i + 1][::-1]))
        old = s.index < cut
        jj = np.where(old, j, np.arange(len(v)))
        ddo = pd.Series(v[jj], index=s.index)
        hdo = pd.Series((s.index - pd.DatetimeIndex(hw.values[jj])).days, index=s.index)
        risk[f"dd_{k}"] = ddo.reindex(eq.index)
        risk[f"hd_{k}"] = hdo.reindex(eq.index).astype("Int64")
        risk[f"vol_{k}"] = (s.pct_change().rolling(252, min_periods=252).std() * math.sqrt(252)).reindex(eq.index)
    rk = pd.DataFrame(risk, index=eq.index)
    num = [c for c in rk if not c.startswith("hd_")]
    rk[num] = rk[num].round(4) + 0.0                                            # + 0.0: kein „-0.0“ in der Datei
    rk.index.name = "date"
    rk.reset_index().assign(date=lambda x: x["date"].dt.strftime("%Y-%m-%d")).to_csv(os.path.join(out_dir, "risk.csv"), index=False)
    # Korrelation der Tagesrenditen
    base = ["levgtaa", "levtips", "1xgtaa", "mrrebound"] + [k for k in ("3xgtaa", "acwi") if k in series]
    # je Paar ueber den gemeinsamen Zeitraum beider Strategien (nicht nur ab dem Start der juengsten von allen)
    R = pd.DataFrame({k: series[k].pct_change() for k in base})

    def pair(a, b):
        x = pd.concat([R[a], R[b]], axis=1, keys=["a", "b"]).dropna()
        return {"a": a, "b": b, "corr": round(float(x["a"].corr(x["b"])), 3), "since": x.index[0].date().isoformat()}
    corr = [pair(a, b) for a in base for b in base]
    # Bot-Soll ab Erstellung der wikifolios (Index 100 am Schluss des Erstellungstags)
    track = []
    for k, key in (("levgtaa", "levgtaa"), ("levtips", "levtipsregime")):
        s = series[k][series[k].index >= pd.Timestamp(WF_START)]
        if len(s):
            # zusaetzlich nach wikifolio-Gebuehren (zieht wikifolio auch vor der Emission schon simulativ ab):
            # Zertifikategebuehr 0,95 % p. a. je Kalendertag, 5 % Performancegebuehr auf jedes neue Hoch ueber der HWM
            net, hwm, prev = 100.0, 100.0, None
            for d, v in s.items():
                if prev is not None:
                    net *= v / prev[1] * (1 - WF_FEE_CERT * (d - prev[0]).days / 365)
                    if net > hwm:
                        net -= WF_FEE_PERF * (net - hwm); hwm = net
                prev = (d, v)
                track.append({"date": d.date().isoformat(), "key": key, "bot": round(float(v / s.iloc[0] * 100), 3), "bot_net": round(net, 3)})
    # aktuelle Produktkurse (Rechner)
    px = []
    for k, (name, isin, t, ccy) in PRODUCTS.items():
        if k in last and isin:                                 # ohne ISIN: nur Vergleichsmodell, nicht im Rechner
            px.append({"key": k, "name": name, "isin": isin, "ticker": LAST_PX.get(k, (t,))[0], "quote": ccy, "price_eur": round(last[k][0], 4),
                       "date": last[k][1]})
    aperf = asset_perf(prices, own)
    for name, obj in (("perf_stats.json", st), ("monthly_returns.json", months), ("correlation.json", corr),
                      ("tracking.json", track), ("prices.json", px), ("asset_perf.json", aperf)):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
    return issues
