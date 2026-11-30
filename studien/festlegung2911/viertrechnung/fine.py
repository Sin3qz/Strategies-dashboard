"""Feines Raster: exakte Plateau-Mitte (ganzzahlig) mit Bootstrap, fuer 1xGTAA und levTipsRegime."""
import os, sys, numpy as np, pandas as pd
from ofit import sharpe_cols, nb_matrix, plateau_center, sel_minimax
from choose import stationary_idx
H = os.path.dirname(os.path.abspath(__file__))
which = sys.argv[1]

def centroid(sm, keys, ok, tol=0.01):
    K = np.array(keys, float); best = sm[ok].max(); pl = ok & (sm >= best - tol); return K[pl].mean(0), pl

if which == '1x':
    import gtaa2 as G
    X = G.X; RF = X['^IRX'] / 100 / 252
    keys = [(S, L) for S in range(5, 26) for L in range(140, 222, 2)]
    path = os.path.join(H, 'fine1x.pkl')
    if not os.path.exists(path):
        res = {}
        for db, P in [(1, G.DB1), (2, G.DB2)]:
            M = pd.concat([G.run(P, S, L) for S, L in keys], axis=1); M.columns = range(len(keys)); res[db] = M
        pd.to_pickle(res, path)
    res = pd.read_pickle(path)
    sub = {}
    for db, (a, b) in G.PER.items():
        Mx = res[db].loc[a:b]; sub[db] = (Mx.values, RF.reindex(Mx.index).ffill().fillna(0).values)
    A = nb_matrix(keys, (3, 20)); ok = np.array([8 <= S <= 22 and 150 <= L <= 210 for S, L in keys])
    def surf(shs): return A @ np.mean([shs[db] for db in sub], 0)
    base = {db: sharpe_cols(*sub[db]) for db in sub}; sm = surf(base); c, pl = centroid(sm, keys, ok)
    Kk = np.array(keys)
    print(f'1xGTAA: Plateau {pl.sum()} Punkte, kurz {Kk[pl,0].min()}-{Kk[pl,0].max()}, lang {Kk[pl,1].min()}-{Kk[pl,1].max()}; Mitte {c[0]:.2f} / {c[1]:.2f}')
    for db in sub:
        s1 = A @ base[db]; c1, _ = centroid(s1, keys, ok); print(f'   nur Datenbasis {db}: Mitte {c1[0]:.1f} / {c1[1]:.1f}')
    rng = np.random.default_rng(21); cs = []
    for _ in range(300):
        shb = {}
        for db, (Mv, rv) in sub.items():
            ix = stationary_idx(len(rv), 126, rng); shb[db] = sharpe_cols(Mv[ix], rv[ix])
        cs.append(centroid(surf(shb), keys, ok)[0])
    cs = np.array(cs)
    for j, n in enumerate(['kurz', 'lang']):
        q = np.percentile(cs[:, j], [25, 50, 75]); print(f'   Bootstrap {n}: 25% {q[0]:.1f} | Median {q[1]:.1f} | 75% {q[2]:.1f}')
    K = {k: i for i, k in enumerate(keys)}
    for k in [(11, 170), (11, 174), (12, 174), (10, 170), (15, 160), (8, 150)]:
        if k in K:
            print(f'   {k}: geglaettet {sm[K[k]]:.4f} | Einzel DB1 {base[1][K[k]]:.3f} DB2 {base[2][K[k]]:.3f}')
else:
    import tips2 as T
    keys = [(S, Tt) for S in range(200, 322, 2) for Tt in range(110, 242, 2)]
    path = os.path.join(H, 'finetips.pkl')
    if not os.path.exists(path):
        M = pd.concat([T.run(S, Tt) for S, Tt in keys], axis=1); M.columns = range(len(keys)); pd.to_pickle(M, path)
    M = pd.read_pickle(path)
    sub = {p: (M.loc[a:b].values, T.rf.loc[a:b].values) for p, (a, b) in T.PER.items()}
    A = nb_matrix(keys, (20, 20)); ok = np.array([220 <= S <= 300 and 130 <= Tt <= 220 for S, Tt in keys])
    def surf(shs): return A @ np.mean([shs[p] for p in sub], 0)
    base = {p: sharpe_cols(*sub[p]) for p in sub}; sm = surf(base); c, pl = centroid(sm, keys, ok)
    Kk = np.array(keys)
    print(f'levTips: Plateau {pl.sum()} Punkte, S&P {Kk[pl,0].min()}-{Kk[pl,0].max()}, TIPS {Kk[pl,1].min()}-{Kk[pl,1].max()}; Mitte {c[0]:.2f} / {c[1]:.2f}')
    for p in sub:
        c1, _ = centroid(A @ base[p], keys, ok); print(f'   nur Zeitraum {p}: Mitte {c1[0]:.1f} / {c1[1]:.1f}')
    idx = M.index
    per = [('1993-01-01', '1999-12-31'), ('2000-01-01', '2006-12-31'), ('2007-01-01', '2013-12-31'), ('2014-01-01', '2019-12-31'), ('2020-01-01', '2026-11-27')]
    ps = [sharpe_cols(M.loc[a:b].values, T.rf.loc[a:b].values) for a, b in per]
    jm, reg = sel_minimax(ps, keys, A, cand=lambda k: 220 <= k[0] <= 300 and 130 <= k[1] <= 220)
    print(f'   Minimax-Regret (5 Phasen, geglaettet): {keys[jm]}')
    rng = np.random.default_rng(22); cs = []
    for _ in range(300):
        shb = {}
        for p, (Mv, rv) in sub.items():
            ix = stationary_idx(len(rv), 126, rng); shb[p] = sharpe_cols(Mv[ix], rv[ix])
        cs.append(centroid(surf(shb), keys, ok)[0])
    cs = np.array(cs)
    for j, n in enumerate(['S&P', 'TIPS']):
        q = np.percentile(cs[:, j], [25, 50, 75]); print(f'   Bootstrap {n}: 25% {q[0]:.1f} | Median {q[1]:.1f} | 75% {q[2]:.1f}')
    # Profil je Linie (geglaettete Flaeche, Mittel ueber das Plateau der anderen Linie)
    sl = pd.Series(sm, index=pd.MultiIndex.from_tuples(keys)).unstack()
    tp = sl.loc[250:270].mean(0); spp = sl.loc[:, 150:170].mean(1)
    print('   TIPS-Profil (S&P 250-270):', ' '.join(f'{t}:{tp[t]:.3f}' for t in range(130, 232, 10)))
    print('   S&P-Profil (TIPS 150-170):', ' '.join(f'{s}:{spp[s]:.3f}' for s in range(200, 322, 10)))
    K = {k: i for i, k in enumerate(keys)}
    for k in [(260, 160), (260, 164), (258, 162), (280, 220), (226, 180)]:
        print(f'   {k}: geglaettet {sm[K[k]]:.4f} | Einzel lang {base["lang"][K[k]]:.3f} echt {base["echt"][K[k]]:.3f} | max. Regret {reg[K[k]]:.3f}')
