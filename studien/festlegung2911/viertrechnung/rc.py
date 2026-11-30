"""White's Reality Check (Sharpe-Version, mit Rezentrierung): Ist irgendeine Alternative im Raster signifikant besser als der
festgelegte Wert? H0: keine Alternative hat hoeheren wahren Sharpe. p = Anteil der Ziehungen, in denen der rezentrierte
Bootstrap-Maximalvorsprung >= beobachteter Maximalvorsprung. Zusaetzlich: Zahl der Alternativen mit unkorrigiertem z > 2."""
import os, sys, numpy as np, pandas as pd
from ofit import sharpe_cols
from choose import stationary_idx
H = os.path.dirname(os.path.abspath(__file__))

def rc(name, f, Alt, rv, labels, nb=1000, blocks=(63, 126, 252), seed=0):
    """f: Renditen festgelegter Wert (T,), Alt: Alternativen (T, K)."""
    R = np.c_[f, Alt]; s0 = sharpe_cols(R, rv); d0 = s0[1:] - s0[0]
    out = []
    for bl in blocks:
        rng = np.random.default_rng(seed + bl); mx = []; D = []
        for _ in range(nb if bl == 126 else nb // 2):
            ix = stationary_idx(len(rv), bl, rng); s = sharpe_cols(R[ix], rv[ix]); d = s[1:] - s[0]
            mx.append(np.max(d - d0)); D.append(d)
        D = np.array(D); se = D.std(0); z = d0 / se
        p = (np.array(mx) >= d0.max()).mean(); out.append((bl, p, int((z > 2).sum()), z))
    j = int(np.argmax(d0)); z126 = [o for o in out if o[0] == 126][0][3]
    print(f'{name}: festgelegt Sharpe {s0[0]:.3f} | {Alt.shape[1]} Alternativen | bester Alternativwert {labels[j]} Sharpe {s0[1+j]:.3f} '
          f'(Vorsprung {d0[j]:+.3f}, einzeln z {z126[j]:+.2f}) | festgelegt besser als {np.mean(d0 < 0):.0%} der Alternativen')
    print('     Reality Check p (Blocklaenge 63/126/252): ' + ' / '.join(f'{p:.2f}' for _, p, _, _ in out)
          + ' | Alternativen mit unkorrigiertem z > 2: ' + ' / '.join(str(n) for _, _, n, _ in out))

which = sys.argv[1]
if which == 'tips':
    import tips2 as T
    keys = [(S, Tt) for S in range(200, 322, 2) for Tt in range(110, 242, 2)]
    M = pd.read_pickle(os.path.join(H, 'finetips.pkl')); sel = [i for i, k in enumerate(keys) if k[0] % 10 == 0 and k[1] % 10 == 0]
    f = T.run(265, 165)
    for p, (a, b) in T.PER.items():
        rc(f'levTips 265/165, Zeitraum {p} ({a[:4]}-{b[:4]})', f.loc[a:b].values, M.loc[a:b].values[:, sel], T.rf.loc[a:b].values, [keys[i] for i in sel], seed=11)
elif which == '1x':
    import gtaa2 as G
    RF = G.X['^IRX'] / 100 / 252
    keys = [(S, L) for S in range(1, 31) for L in range(110, 272, 4)]
    res = pd.read_pickle(os.path.join(H, 'fine1x_wide.pkl')); sel = [i for i, k in enumerate(keys) if k[1] % 8 == 6 or True]
    for db, P in [(1, G.DB1), (2, G.DB2)]:
        a, b = G.PER[db]; f = G.run(P, 10, 160).loc[a:b]; Mx = res[db].loc[a:b]
        rc(f'1xGTAA 10/160, Datenbasis {db}', f.values, Mx.values, RF.reindex(Mx.index).ffill().fillna(0).values, keys, seed=12)
elif which == 'lev':
    import levround as LR, lev2
    SS = LR.SS; j40 = SS.index(40)
    Mv, rv = LR.engine_fresh()
    rc('levGTAA S40, frische Rechnung ohne BTC', Mv[:, j40], np.delete(Mv, j40, 1), rv, [s for s in SS if s != 40], seed=13)
    B = list(range(125, 226)); NEW = [(1, 3, 6, 12), (3, 6, 12)]
    Mb = lev2.simulate([dict(S=S, Ls=B, rk=NEW, vt=0.55) for S in SS]).loc['1988-01-01':]
    rc('levGTAA S40, frische Rechnung mit BTC', Mb.values[:, j40], np.delete(Mb.values, j40, 1), lev2.rf.reindex(Mb.index).values, [s for s in SS if s != 40], seed=14)
    Mv2, rv2 = LR.engine_first()
    rc('levGTAA S40, erste Rechnung ohne BTC', Mv2[:, j40], np.delete(Mv2, j40, 1), rv2, [s for s in SS if s != 40], seed=15)
elif which == 'mr':
    import lev2
    keys, M = pd.read_pickle(os.path.join(H, 'mr2_returns.pkl')); K = {k: i for i, k in enumerate(keys)}
    fi = K[('L', 200)]; alt = [i for i in range(len(keys)) if i != fi and keys[i] not in [('S', 75), ('R', (42, 50, 56)), ('G', (200,))]]
    rv = lev2.rf.reindex(M.index).values
    rc('MR-Rebound (S75-125, L200-275, R42/50/56, G200)', M.values[:, fi], M.values[:, alt], rv, [keys[i] for i in alt], seed=16)
