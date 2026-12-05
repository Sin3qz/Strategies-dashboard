"""Abgleich: Bot-Code (gtaa_botcore.compute_series) vs. unabhaengige Engine auf denselben Bot-Kursen."""
import sys, os, numpy as np, pandas as pd
BOT = sys.argv[1]; sys.path.insert(0, BOT); os.chdir(BOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strategies.runner import _load_closes
from strategies.constants import CFG
from strategies import gtaa_botcore as G
import importlib.util
spec = importlib.util.spec_from_file_location('v', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'validate.py'))
closes, raw = _load_closes()
print('Bot-Kurse', closes.index[0].date(), '->', closes.index[-1].date(), list(closes.columns))
# Engine (eigener Code, hier inline, um basket-Import zu vermeiden)
def eng_targets(sig, S, L, lbs=(1,3,6,12), cool=10, tilt=(0.4,0.6)):
    P = sig.values; n, k = P.shape
    mom = sum(sig.pct_change(21*m).values for m in lbs)
    smaL = sig.rolling(L, min_periods=L).mean().values; smaS = sig.rolling(S, min_periods=S).mean().values
    trend = smaS > smaL; need = max(L, 21*max(lbs))
    tgt = np.zeros(k); blocked = -1; T = np.zeros((n, k))
    for i in range(n):
        if i >= need and i > blocked:
            order = np.argsort(-np.where(np.isnan(mom[i]), -1e9, mom[i])); t = np.zeros(k)
            for p, w in enumerate(tilt):
                a = order[p]
                if trend[i, a] and mom[i, a] > 0: t[a] += w
            if np.abs(t - tgt).sum() > 1e-9: tgt = t; blocked = i + cool
        T[i] = tgt
    return T
for S, L in [(10, 160), (8, 150)]:
    cfg = dict(CFG, S=S, L=L); cfg.pop('prev', None)
    idx, allocs, cds, ind, _ = G.compute_series(closes, cfg)
    Tb = np.array([[a.get(c, 0.0) for c in closes.columns] for a in allocs])
    Te = eng_targets(closes, S, L)
    diff = np.abs(Tb - Te).sum(1) > 1e-9
    nchg = (np.abs(np.diff(Tb, axis=0)).sum(1) > 1e-9).sum()
    print(f'S{S}/L{L}: {len(idx)} Tage, Bot-Wechsel {nchg}, abweichende Tage {diff.sum()}'
          + (f' (erste {idx[np.argmax(diff)].date()})' if diff.any() else ''))
# Live-Konfiguration inkl. Stichtag gegen die gespeicherte Bot-Historie
idx, allocs, cds, _, _ = G.compute_series(closes, CFG)
h = pd.read_csv('history_1xgtaa.txt', parse_dates=['date']).set_index('date')
sig = pd.Series([G._sig(a) for a in allocs], index=idx)
j = h.index.intersection(sig.index)
mis = (h.loc[j, 'allocation'].astype(str) != sig.loc[j]).sum()
print(f'Live-CFG vs. history_1xgtaa.txt: {len(j)} gemeinsame Tage, Abweichungen {mis}; letzte: {sig.index[-1].date()} {sig.iloc[-1]} CD {cds[-1]}')
