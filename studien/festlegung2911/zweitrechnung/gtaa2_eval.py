import os, numpy as np, pandas as pd
from choose import sharpe_cols, smooth, plateau, stationary_idx
from gtaa2 import H, PER, X
res = pd.read_pickle(os.path.join(H, 'gtaa2_returns.pkl'))
keys = res[1][0]
rf = (X['^IRX'] / 100 / 252)
sub = {}
for db, (a, b) in PER.items():
    M = res[db][1].loc[a:b]; r = rf.reindex(M.index).ffill().fillna(0).values
    sub[db] = (M.values, r)

def surface(shs):
    sh = {k: np.mean([shs[db][j] for db in PER]) for j, k in enumerate(keys)}
    return smooth(sh, keys, None, 20, step1=1)

base = {db: sharpe_cols(*sub[db]) for db in PER}
sm = surface(base); pl, c = plateau(sm)
print(f'Plateau: {len(pl)} Punkte, kurz {min(k[0] for k in pl)}-{max(k[0] for k in pl)}, lang {min(k[1] for k in pl)}-{max(k[1] for k in pl)}; Schwerpunkt {c[0]:.1f} / {c[1]:.1f}')
print(pd.Series(sm).unstack().round(3).to_string())
for k in [(10, 170), (15, 160), (8, 150), (12, 170)]:
    print(k, 'geglaettet', round(sm[k], 3), '| Einzelpunkt DB1/DB2', round(base[1][keys.index(k)], 3), round(base[2][keys.index(k)], 3))
rng = np.random.default_rng(11); cs = []
for b in range(300):
    shb = {}
    for db in PER:
        Mv, rv = sub[db]; ix = stationary_idx(len(rv), 126, rng); shb[db] = sharpe_cols(Mv[ix], rv[ix])
    cs.append(plateau(surface(shb))[1])
cs = np.array(cs)
for j, n in enumerate(['kurz', 'lang']):
    q = np.percentile(cs[:, j], [10, 25, 50, 75, 90])
    print(f'Bootstrap Plateau-Mitte {n}: 10% {q[0]:.1f} | 25% {q[1]:.1f} | Median {q[2]:.1f} | 75% {q[3]:.1f} | 90% {q[4]:.1f}')
