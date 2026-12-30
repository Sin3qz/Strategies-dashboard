"""3xGTAA – Vergleichsmodell ohne eigenen Bot (nur Performance-Seite).

Regel wie levGTAA, nur mit diesen Abweichungen:
  - Korb aus 6 Bausteinen: die vier levGTAA-Bausteine (3x Nasdaq 100, 1x Bitcoin, 3x US-Treasury 7-10y, 3x Gold)
    plus 3x Euro Stoxx 50 und 2x WTI-Rohöl
  - eine Rangliste: Momentum = Mittel der 1/3/6/9-Monatsrenditen (21 Handelstage je Monat)
  - Trend nur SMA10 > SMA150 (kein Mittel über mehrere Längen)
  - zulässig: Momentum > 0 und Trend positiv; die besten 3 zulässigen je 1/3, fehlende Plätze -> Cash
  - kein Vol-Target
Gleich wie levGTAA: Signale auf 1x-Kursen mit Ausschüttungen (Total Return): QQQ, BTC-USD, TLT, GC=F, dazu
EXW1.DE (iShares Core EURO STOXX 50 UCITS ETF (DE), ausschüttend, von Yahoo dividendenbereinigt, in EUR wie früher
der Kursindex ^STOXX50E; ab 01/2008) und USO (United States Oil Fund: gerollte WTI-Futures mit Zinsertrag – das, was
ein 2x-WTI-ETP abbildet; vorher der Front-Future CL=F ohne Rollrendite). Alle Reihen über die ganze Historie (das
Modell hat keinen Bot, dessen frühere Entscheidungen zu erhalten wären). Vorher (bis 12/2026): ^STOXX50E und CL=F;
die Umstellung ändert 42 von 227 Monatsentscheidungen, CAGR/Max-DD/Sortino fast gleich.
Rückfallebene (je Baustein): fehlt die Hauptreihe (EXW1.DE bzw. USO) ganz oder ist sie unplausibel, rechnet das Modell
mit der früheren Reihe (^STOXX50E bzw. CL=F); fehlt nur der jüngste Schluss, wird die Hauptreihe mit den Tagesrenditen
der früheren Reihe fortgeschrieben. Jede Ersatznutzung steht in <out>.meta.json und erscheint im Dashboard als Hinweis.
Signal am letzten US-Handelstag des Monats, Handel am ersten Handelstag danach, Bitcoin mit dem jüngsten
abgeschlossenen Tagesschluss vor dem Handelstag (Bot-Funktion btc_override).

Aufruf: python3 gtaa3x.py <levgtaa-repo-dir> <decisions_3xgtaa.csv>
"""
import json, os, sys
repo, out = sys.argv[1], os.path.abspath(sys.argv[2])
os.chdir(repo); sys.path.insert(0, repo)
import numpy as np, pandas as pd
from strategies import runner as R, common as U

EXTRA = {"EU50": "EXW1.DE", "WTI": "USO"}            # Total Return (bis 12/2026: ^STOXX50E, CL=F)
FALLBACK = {"EU50": "^STOXX50E", "WTI": "CL=F"}       # Rückfallebene, falls die Hauptreihe fehlt oder hinterherhinkt
MAXLAG = {"EU50": 5, "WTI": 0}                       # erlaubter Rückstand in Kalendertagen ggü. dem letzten US-Handelstag
MINROWS = 2500                                       # beide Hauptreihen haben > 4.000 Tage (ab 2008 bzw. 2006)
ORDER = list(R.AL) + list(EXTRA)                     # NASDAQ100, BTC, UST_IEF, GOLD, EU50, WTI
MONTHS, S, L, N = (1, 3, 6, 9), 10, 150, 3
START = "2008-01-01"


def weights(Pi):
    """Zielgewichte am letzten Tag von Pi (Kurse bis einschließlich Entscheidungstag)."""
    last = Pi.iloc[-1]
    mom = sum(last / Pi.iloc[-1 - 21 * m] - 1 for m in MONTHS) / len(MONTHS) if len(Pi) > 21 * max(MONTHS) else last * np.nan
    trend = Pi.iloc[-S:].mean() / Pi.iloc[-L:].mean() - 1 if len(Pi) >= L else last * np.nan
    el = [a for a in ORDER if np.isfinite(mom[a]) and np.isfinite(trend[a]) and mom[a] > 0 and trend[a] > 0
          and Pi[a].iloc[-L:].notna().all()]
    el.sort(key=lambda a: -mom[a])                   # stabil: bei Gleichstand Korb-Reihenfolge
    return {a: 1.0 / N for a in el[:N]}


def _get(t):
    try:
        s = U.fetch_close(t, 3)
        s = s[s.index.day_of_week < 5].dropna()
        return s.where(s > 0).ffill().dropna()       # WTI-Future am 20.04.2020 negativ: letzter positiver Kurs
    except Exception as e:
        print(f"3xGTAA: {t} nicht geladen ({e})")
        return None


def extra_series(k, end):
    """Hauptreihe, bei Ausfall die frühere Reihe; fehlen nur die jüngsten Tage, Fortschreibung mit deren Renditen.
    Gibt (Reihe, Quelle, Hinweis oder None) zurück."""
    t, fb = EXTRA[k], FALLBACK[k]
    s = _get(t)
    if s is not None and len(s) < MINROWS:
        print(f"3xGTAA: {t} unplausibel kurz ({len(s)} Tage)"); s = None
    if s is not None and (end - s.index[-1]).days <= MAXLAG[k]:
        return s, t, None
    f = _get(fb)
    if s is None:
        if f is None or len(f) < MINROWS:
            raise RuntimeError(f"{k}: weder {t} noch {fb} verfügbar")
        return f, fb, f"3xGTAA {k}: {t} nicht verfügbar oder unplausibel – ganze Reihe aus {fb} (Ersatz)"
    if f is None or f.index[-1] <= s.index[-1]:
        return s, t, f"3xGTAA {k}: {t} endet am {s.index[-1].date():%d.%m.%Y}, Ersatz {fb} auch nicht neuer – Kurs fortgeschrieben"
    base = f[f.index <= s.index[-1]]
    if base.empty:
        return s, t, f"3xGTAA {k}: {t} endet am {s.index[-1].date():%d.%m.%Y}, Ersatz {fb} ohne gemeinsamen Tag – Kurs fortgeschrieben"
    tail = f[f.index > s.index[-1]] / base.iloc[-1] * s.iloc[-1]
    days = ", ".join(f"{d:%d.%m.}" for d in tail.index)
    return pd.concat([s, tail]), t, f"3xGTAA {k}: {t} ohne Schluss {days} – mit den Tagesrenditen von {fb} fortgeschrieben (Ersatz)"


raw = R.load_data()
grid, P, RET, *_ = R.prepare(raw)
P = P[list(R.AL)].copy()
notes, src = [], {}
for k in EXTRA:
    s, src[k], note = extra_series(k, grid[-1])
    if note:
        notes.append(note); print(note)
    P[k] = U.oncal(s, grid)
btc = R.btc_series(raw)
rows = np.where(U.month_end_flags(P.index) & (P.index >= pd.Timestamp(START)))[0]
recs = []
for i in rows:
    Pb, _ = R.btc_override(P[list(R.AL)], int(i), btc)   # nur die Bitcoin-Zeile des Entscheidungstags ersetzt
    Pi = P.iloc[:i + 1].copy()
    Pi["BTC"] = Pb["BTC"]
    w = weights(Pi.iloc[-(21 * max(MONTHS) + 5):])
    recs.append({"date": P.index[i].date().isoformat(), **{a: round(w.get(a, 0.0), 4) for a in ORDER}})
dec = pd.DataFrame(recs)
dec["rebalance"] = "monthly"
dec.to_csv(out, index=False)
with open(out + ".meta.json", "w") as fh:                # Quellen + Ersatz-Hinweise fürs Dashboard (equity.run)
    json.dump({"asOf": P.index[-1].date().isoformat(), "sources": src, "notes": notes}, fh, ensure_ascii=False)
last = dec.iloc[-1]
print("3xGTAA", len(dec), "Entscheidungen; letzte", last["date"], {a: last[a] for a in ORDER if last[a] > 0} or "Cash")
