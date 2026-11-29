import os, numpy as np, pandas as pd
from choose import sharpe_cols, smooth, plateau, stationary_idx
from tips2 import rf, PER, SS, TT, H, run, sharpe
keys, M = pd.read_pickle(os.path.join(H, 'tips2_returns.pkl'))
cand = lambda k: 170 <= k[0] <= 300 and 100 <= k[1] <= 260
sub = {p: (M.loc[a:b].values, rf.loc[a:b].values) for p, (a, b) in PER.items()}

def surface(sh_by_period):
    sh = {k: np.mean([sh_by_period[p][j] for p in PER]) for j, k in enumerate(keys)}
    return smooth(sh, keys, 20, 20)

base = {p: sharpe_cols(*sub[p]) for p in PER}
sm = surface(base)
pl, c = plateau(sm, cand=cand)
print(f'Plateau: {len(pl)} Punkte, S&P {min(k[0] for k in pl)}-{max(k[0] for k in pl)}, TIPS {min(k[1] for k in pl)}-{max(k[1] for k in pl)}; Schwerpunkt S&P {c[0]:.1f} / TIPS {c[1]:.1f}')
tab = pd.Series(sm).unstack(); print((tab.loc[220:300:10, 120:240] ).round(3).to_string())
for k in [(260, 160), (225, 180), (280, 220), (270, 150)]:
    print(k, 'geglaettet', round(sm[k], 3), '| Einzelpunkt lang/echt', round(base['lang'][keys.index(k)], 3), round(base['echt'][keys.index(k)], 3))
# Bootstrap der Plateau-Mitte
rng = np.random.default_rng(7); cs = []
for b in range(300):
    shb = {}
    for p in PER:
        Mv, rv = sub[p]; ix = stationary_idx(len(rv), 126, rng)
        shb[p] = sharpe_cols(Mv[ix], rv[ix])
    _, cb = plateau(surface(shb), cand=cand); cs.append(cb)
cs = np.array(cs)
for j, n in enumerate(['S&P', 'TIPS']):
    q = np.percentile(cs[:, j], [10, 25, 50, 75, 90])
    print(f'Bootstrap Plateau-Mitte {n}: 10% {q[0]:.0f} | 25% {q[1]:.0f} | Median {q[2]:.0f} | 75% {q[3]:.0f} | 90% {q[4]:.0f}')
pd.to_pickle(cs, os.path.join(H, 'tips2_boot.pkl'))
