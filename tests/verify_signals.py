"""Signal-Abgleich nach einem Lauf von refresh.py: stimmen die Signale des Dashboards mit den Bots und mit einer
unabhängigen Nachrechnung überein?

Aufruf: python3 tests/verify_signals.py <Arbeitsordner von refresh.py>
  (dort liegen daily_<mode>.csv, daily_<mode>_decisions.csv, daily_<mode>_explain.json und die geklonten Bot-Repos)

Prüfungen
  1. Folgerichtigkeit: levGTAA/MR-Rebound – das Tagessignal („jeder Tag wie ein Monatsletzter“) ist an jedem Monatsletzten
     seit 2025 gleich der echten Monatsentscheidung; Herleitung „heute“ = letzte Zeile des Tagessignals, Herleitung
     „gehalten“ = letzte Entscheidung.
  2. Gegen den Bot: die gehaltene Position des Dashboards (Entscheidung zum Stand asOf des Bots) = Allokation in der
     Statusdatei des Bot-Repos (status_*.json), Monatsstrategien zusätzlich Entscheidungsdatum.
  3. Unabhängig nachgerechnet aus frisch geladenen Yahoo-Kursen, ohne Bot-Code: Kurse, Renditen, gleitende Durchschnitte,
     Trend, Momentum, Zustand bzw. Quoten des heutigen Tagessignals (Werte der Herleitung auf der Seite).
Exit-Code 1 bei einer Abweichung; Bericht auf stdout (und in $GITHUB_STEP_SUMMARY, falls gesetzt)."""
import csv
import json
import os
import sys

import numpy as np
import pandas as pd

W = os.path.abspath(sys.argv[1])
BAD, LINES = [], []


def say(s=""):
    print(s)
    LINES.append(s)


def check(label, ok, detail=""):
    if not ok:
        BAD.append(label)
    say(f"{'OK ' if ok else 'ABW'} {label}" + (f"  ({detail})" if detail else ""))


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(mode):
    return (rows(f"{W}/daily_{mode}.csv"), rows(f"{W}/daily_{mode}_decisions.csv"),
            json.load(open(f"{W}/daily_{mode}_explain.json", encoding="utf-8")))


ASSETS = {"levgtaa": ["NASDAQ100", "BTC", "UST_IEF", "GOLD"], "mrrebound": ["NASDAQ100", "EM", "INDIA", "TLT_LONG"],
          "1xgtaa": ["NASDAQ100", "EM_SMALLCAP", "EMU_VALUE", "BONDS_7_10", "GOLD", "COMMODITIES"]}   # CASH_USD = Geldmarkt (Cash)
STATUS = {"levgtaa": ("levgtaa-signalbot", "status_levgtaa.json"), "mrrebound": ("mrreboundgtaa-signalbot", "status_mrreboundgtaa.json"),
          "1xgtaa": ("1xgtaa-signalbot", "status_1xgtaa.json"), "levtips": ("levtipsregime-signalbot", "letsgo_status.json")}
D = {m: load(m) for m in ("levgtaa", "mrrebound", "1xgtaa", "levtips")}
w = lambda r, a: float(r.get(a) or 0)

# ---------------------------------------------------------------- 1. Folgerichtigkeit
say("## 1. Folgerichtigkeit Tagessignal / Entscheidungen / Herleitung")
for mode in ("levgtaa", "mrrebound"):
    day, dec, ex = D[mode]
    dd = {r["date"]: r for r in day}
    me = [r for r in dec if r["date"] in dd]
    diff = max((abs(w(r, a) - w(dd[r["date"]], a)) for r in me for a in ASSETS[mode]), default=0)
    check(f"{mode}: Tagessignal = Monatsentscheidung an {len(me)} Monatsletzten seit 2025", len(me) >= 20 and diff <= 1e-4, f"max. Abweichung {diff:.5f}")
    check(f"{mode}: Herleitung heute = letzter Tag ({day[-1]['date']})", ex["today"]["date"] == day[-1]["date"])
    check(f"{mode}: Herleitung gehalten = letzte Entscheidung ({dec[-1]['date']})", ex["held"]["date"] == dec[-1]["date"])
for mode in ("1xgtaa", "levtips"):
    day, dec, ex = D[mode]
    check(f"{mode}: Herleitung heute = letzter Tag ({day[-1]['date']})", ex["today"]["date"] == day[-1]["date"])
    dmap = {r["date"]: r for r in dec}
    if mode == "levtips":
        mism = [r["date"] for r in day if r["date"] in dmap and r["held_state"] != dmap[r["date"]]["state"]]
        n = sum(r["date"] in dmap for r in day)
        check(f"levtips: gehaltener Zustand an {n} Tagen = Entscheidungen (mit Sperre)", n > 300 and not mism, f"abweichend: {mism[:3]}")
    else:
        sig = lambda txt: {k: float(v) for k, v in (x.split(":") for x in txt.split("|"))} if txt and txt != "CASH" else {}
        same = lambda a, b: all(abs(a.get(k, 0) - b.get(k, 0)) <= 1e-4 for k in set(a) | set(b))
        held = lambda r: {a: w(r, a) for a in ASSETS[mode] + ["CASH_USD"] if w(r, a) > 0}
        mism = [r["date"] for r in day if r["date"] in dmap and not same(sig(r["held"]), held(dmap[r["date"]]))]
        check("1xgtaa: gehaltene Position im Tagesverlauf = Entscheidungen (mit Sperre)", not mism, f"abweichend: {mism[:3]}")

# ---------------------------------------------------------------- 2. gegen die Statusdatei des Bots
say("\n## 2. Gehaltene Position Dashboard = Statusdatei des Bots")
for mode, (repo, fn) in STATUS.items():
    p = os.path.join(os.environ.get("BOT_REPO_DIR") or W, repo, fn)
    if not os.path.exists(p):
        check(f"{mode}: Statusdatei {fn}", False, "fehlt im Arbeitsordner")
        continue
    st = json.load(open(p, encoding="utf-8"))
    day, dec, ex = D[mode]
    asof = st.get("asOf")
    cand = [r for r in dec if r["date"] <= asof]
    if not cand or (mode in ("1xgtaa", "levtips") and cand[-1]["date"] != asof):
        say(f"–   {mode}: Dashboard rechnet noch nicht bis zum Bot-Stand {asof} (übersprungen)")
        continue
    r = cand[-1]
    if mode in ("levgtaa", "mrrebound"):
        check(f"{mode}: Entscheidungsdatum {r['date']} = Bot {st.get('decisionDate')}", r["date"] == st.get("decisionDate"))
    if mode == "levtips":
        check(f"levtips: Zustand {r['state']} = Bot {st.get('allocationState')} (Stand {asof})", r["state"] == st.get("allocationState"))
        check(f"levtips: gehalten seit {ex['held']['date']} = Bot seit {st.get('since')}", ex["held"]["date"] == st.get("since"))
        continue
    bot = {a["asset"]: float(a["weight"]) for a in st.get("allocation", []) if a["asset"] not in ("CASH", "CASH_USD")}
    mine = {a: w(r, a) for a in ASSETS[mode] if w(r, a) > 0}
    diff = max(abs(bot.get(a, 0) - mine.get(a, 0)) for a in set(bot) | set(mine)) if (bot or mine) else 0
    check(f"{mode}: Allokation Dashboard {mine or 'Cash'} = Bot {bot or 'Cash'} (Stand {asof})", diff <= 6e-4, f"max. {diff:.5f}")
    if mode == "1xgtaa" and st.get("since"):
        check(f"1xgtaa: gehalten seit {ex['held']['date']} = Bot seit {st['since']}", ex["held"]["date"] == st["since"])

# ---------------------------------------------------------------- 3. unabhängige Nachrechnung
say("\n## 3. Unabhängige Nachrechnung des heutigen Tagessignals (Yahoo, ohne Bot-Code)")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard-data"))
import yahoo_compat as YC   # noqa: E402  – bewusst zuerst yahooquery: die Bots laden über yfinance (unabhängiger Abruf)

T = ['^NDX', 'BTC-USD', 'TLT', 'GC=F', '^SP500TR', 'TIP', 'QQQ', 'EEMS', 'AW1T.DE', 'EURUSD=X', 'IEF', 'GLD', 'DBC', 'BIL', 'EEM', '^BSESN', 'INDA']
for k in range(3):
    try:
        h = YC.history(T, period='3y', adj_ohlc=False, backends=("yahooquery", "yfinance"))
        assert isinstance(h, pd.DataFrame) and set(T) <= set(h.index.get_level_values(0))
        break
    except Exception as e:
        print("Yahoo-Versuch", k + 1, "fehlgeschlagen:", e)
        if k == 2:
            raise
say(f"Kurse über {', '.join(sorted({v for v in YC.USED.values() if v}))} (Bots: yfinance)")
h = h.reset_index()
h['date'] = pd.to_datetime(h['date'].astype(str).str[:10])
C = h.pivot_table(index='date', columns='symbol', values='adjclose' if 'adjclose' in h else 'close')
EX = {m: D[m][2] for m in D}

# Xetra (EMU Value): Yahoo trägt den Tagesschluss in der Historie erst am Folgetag nach (am Wochenende teils erst
# montags). Der Bot ergänzt ihn dann aus der Kursabfrage (runner._quote_fill) – hier dieselbe Regel, unabhängig abgefragt.
AW_NOTE = None
_aw_day = pd.Timestamp(EX["1xgtaa"]["today"]["date"])
_aw = C["AW1T.DE"].dropna() if "AW1T.DE" in C else pd.Series(dtype=float)
if len(_aw) and _aw.index[-1] < _aw_day:
    try:
        q = (YC.price("AW1T.DE") or {}).get("AW1T.DE") or {}
        qd = pd.Timestamp(str(q.get("regularMarketTime"))[:10]) if isinstance(q, dict) and q.get("regularMarketTime") else None
        if qd == _aw_day and q.get("marketState") != "REGULAR" and float(q.get("regularMarketPrice") or 0) > 0:
            C.loc[_aw_day, "AW1T.DE"] = float(q["regularMarketPrice"])
            C = C.sort_index()
            AW_NOTE = f"Xetra-Schluss {_aw_day:%d.%m.} aus der Kursabfrage ergänzt (wie der Bot)"
        else:
            AW_NOTE = "skip"
    except Exception as e:
        print("Kursabfrage AW1T.DE nicht möglich:", e)
        AW_NOTE = "skip"


def cmp(lab, mine, dash, tol=2e-4, rel=False):
    if dash is None:
        check(lab, mine is None or not np.isfinite(mine), f"eigen {mine}, Dashboard leer")
        return
    d = abs(mine - dash) / (abs(dash) if rel else 1)
    check(lab, d <= tol, f"eigen {mine:.6f}, Dashboard {dash:.6f}")


def ser(t, end):
    s = C[t].dropna()
    return s[s.index <= pd.Timestamp(end)]


# levGTAA: Momentum = Mittel der Renditen, Trend = SMA35 gegen SMA125..225 (Werte der Herleitung)
say("### levGTAA")
END = EX["levgtaa"]["today"]["date"]
for a in EX["levgtaa"]["today"]["assets"]:
    s = ser(a["ticker"], a["close_date"])
    if a["ticker"] == "BTC-USD":           # Bot: Bitcoin auf NYSE-Tage ausgerichtet, letzte Zeile = jüngster Tagesschluss
        nyse = ser("^NDX", END).index
        b = s.reindex(nyse.union(s.index)).ffill().reindex(nyse)
        b.iloc[-1] = s.iloc[-1]
        s = b
    cmp(f"{a['asset']} Kurs {a['close_date']}", s.iloc[-1], a["close"], 1e-4, True)
    for m in ("1", "3", "6", "12"):
        cmp(f"{a['asset']} Rendite {m} M", s.iloc[-1] / s.iloc[-1 - 21 * int(m)] - 1, a["r"][m], 3e-4)
    k = EX["levgtaa"]["today"]["params"]["sma_short"]
    sk = s.iloc[-k:].mean()
    cmp(f"{a['asset']} SMA{k}", sk, a["sma30"], 1e-4, True)
    lo, hi = EX["levgtaa"]["today"]["params"]["sma_long"]
    tr = np.array([sk / s.iloc[-L:].mean() - 1 for L in range(lo, hi + 1)])
    cmp(f"{a['asset']} Anteil SMA{k} > SMA{lo}..{hi}", (tr > 0).mean(), a["cross_share"], 0.011)
    cmp(f"{a['asset']} Trend Ø", tr.mean(), a["trend"], 3e-4)

# levTipsRegime: Abstand zu den Linien und Zustand
say("### levTipsRegime")
t = EX["levtips"]["today"]
for r in t["rows"]:
    s = ser(r["ticker"], t["date"])
    v = s.iloc[-r["sma"]:].mean()
    cmp(f"{r['ticker']} SMA{r['sma']}", v, r["sma_val"], 2e-4, True)
    cmp(f"{r['ticker']} Abstand", s.iloc[-1] / v - 1, r["dist"], 3e-4)
x = {r["ticker"]: r["dist"] for r in t["rows"]}
state = "MARKET" if x["^SP500TR"] > 0 and x["TIP"] > 0 else ("IEF" if x["TIP"] < 0 and x.get("TLT", -1) > 0 else "CASH")
check(f"levTips Zustand eigen {state} = Dashboard {t['state']}", state == t["state"])

# 1xGTAA: EMU Value in USD, Momentum = Summe 1/3/6/12 M, Trend SMA10/SMA160, Rangfolge
say("### 1xGTAA")
t = EX["1xgtaa"]["today"]
nyse = ser("QQQ", t["date"]).index
aw, fx = ser("AW1T.DE", t["date"]), ser("EURUSD=X", t["date"])
# wie der Bot (runner._load_raw): erst an Xetra-Tagen in USD umrechnen, dann auf NYSE-Tage fortschreiben.
# Sonst rechnet ein Xetra-Feiertag mit NYSE-Handel (z. B. 24.12.) mit einem anderen Wechselkurs.
aw = (aw * fx.reindex(aw.index).ffill()).dropna()
aw = aw.reindex(nyse.union(aw.index)).ffill().reindex(nyse)
mine = {}
if AW_NOTE and AW_NOTE != "skip":
    say(f"Hinweis: {AW_NOTE}")
for r in t["rows"]:
    if r["ticker"] == "AW1T.DE" and AW_NOTE == "skip":     # Schluss fehlt in der Historie und ist nicht abfragbar
        say(f"--  AW1T.DE übersprungen: Xetra-Schluss {_aw_day:%d.%m.} fehlt noch in der Yahoo-Historie (Bot ergänzt ihn aus der Kursabfrage)")
        mine[r["ticker"]] = r["mom"]
        continue
    s = aw.dropna() if r["ticker"] == "AW1T.DE" else ser(r["ticker"], t["date"]).reindex(nyse).ffill()
    rr = {m: s.iloc[-1] / s.iloc[-1 - 21 * m] - 1 for m in (1, 3, 6, 12)}
    mom = sum(rr.values())
    for m in (1, 3, 6, 12):
        cmp(f"{r['ticker']} Rendite {m} M", rr[m], r["r"][str(m)], 3e-4)
    cmp(f"{r['ticker']} Momentum", mom, r["mom"], 6e-4)
    cmp(f"{r['ticker']} SMA10/SMA160 - 1", s.iloc[-10:].mean() / s.iloc[-160:].mean() - 1, r["trend"], 3e-4)
    mine[r["ticker"]] = mom
order = sorted(mine, key=lambda k: -mine[k])
dash = [r["ticker"] for r in sorted(t["rows"], key=lambda r: r["pos"])]
# knappe Momentum-Abstände (< 0,1 %) können durch Rundung die Reihenfolge tauschen: nur echte Abweichungen zählen
swap = [i for i in range(len(order)) if order[i] != dash[i] and abs(mine[order[i]] - mine[dash[i]]) > 1e-3]
check(f"1xGTAA Rangfolge {order[:3]} = Dashboard {dash[:3]}", not swap)

# MR-Rebound: alle 51 x 76 x 3 Varianten je Korb
say("### MR-Rebound")
t = EX["mrrebound"]["today"]
# Ticker wie im Bot an diesem Tag (ab 12/2026 QQQ/INDA, bei Rueckfallebene ^NDX/^BSESN) aus der Herleitung
tk = {"NASDAQ100": "QQQ", "EM": "EEM", "INDIA": "INDA", "TLT_LONG": "TLT"}
tk.update({r["asset"]: r["ticker"] for b_ in t["baskets"] for r in b_["rows"]})
nyse = ser("^NDX", t["date"]).index
px = pd.DataFrame({k: ser(v, t["date"]).reindex(nyse.union(ser(v, t["date"]).index)).ffill().reindex(nyse) for k, v in tk.items()})
X = px.values
sm = {L: X[-L:].mean(0) for L in set(range(75, 126)) | set(range(200, 276))}
Wm = {k: 0.0 for k in tk}
for bk in (["NASDAQ100", "EM", "TLT_LONG"], ["NASDAQ100", "INDIA", "TLT_LONG"]):
    ix = [list(tk).index(k) for k in bk]
    acc, cnt = np.zeros(3), 0
    for S in range(75, 126):
        for L in range(200, 276):
            o = np.argsort(sm[S][ix] / sm[L][ix] - 1, kind="stable")
            for R in (42, 50, 56):
                c = (X[-1, ix] / X[-1 - R, ix] - 1 > 0) & (X[-1, ix] > sm[200][ix])
                c1, c2 = c[o[0]], c[o[1]]
                if c1 and c2:
                    acc[o[0]] += 1 / 3
                    acc[o[1]] += 2 / 3
                elif c1:
                    acc[o[0]] += 0.5
                elif c2:
                    acc[o[1]] += 2 / 3
                cnt += 1
    for j, k in enumerate(bk):
        Wm[k] += 0.5 * acc[j] / cnt
for k in tk:
    cmp(f"MR Quote {k}", Wm[k], t["w"].get(k, 0.0), 2e-3)

say(f"\n**Ergebnis:** {'keine Abweichung' if not BAD else str(len(BAD)) + ' Abweichung(en): ' + '; '.join(BAD)}")
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write("# Signal-Abgleich\n\n```\n" + "\n".join(LINES) + "\n```\n")
sys.exit(1 if BAD else 0)
