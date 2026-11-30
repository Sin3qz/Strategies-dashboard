"""Gepaarter Vergleich: Anteil der Bootstrap-Ziehungen im Plateau, bester 5er-Punkt gegen geltenden Wert (gleiche Ziehungen)."""
import os, sys, numpy as np, pandas as pd
from ofit import sharpe_cols, nb_matrix
from choose import stationary_idx
H = os.path.dirname(os.path.abspath(__file__)); NB = 400

def run(keys, draws_fn, box, pairs, ok):
    K = np.array(keys, float); A = nb_matrix(keys, box)
    pts = sorted({p for pr in pairs for p in pr})
    Bx = np.array([(np.abs(K[:, 0] - c[0]) <= box[0] + 1e-9) & (np.abs(K[:, 1] - c[1]) <= box[1] + 1e-9) for c in pts], float)
    Bx /= Bx.sum(1, keepdims=True); I = []
    for sh in draws_fn():
        sm = A @ sh; mx = sm[ok].max(); I.append((Bx @ sh) >= mx - 0.01)
    I = np.array(I, float); ix = {p: j for j, p in enumerate(pts)}
    for a, b in pairs:
        d = I[:, ix[a]] - I[:, ix[b]]
        print(f'   {a} {I[:, ix[a]].mean():.0%} vs. {b} {I[:, ix[b]].mean():.0%}: Differenz {d.mean()*100:+.1f} Pp., Standardfehler {d.std(ddof=1)/np.sqrt(len(d))*100:.1f} Pp., z = {d.mean()/(d.std(ddof=1)/np.sqrt(len(d))):+.1f}')

which = sys.argv[1]
if which == 'tips':
    import tips2 as T
    keys = [(S, Tt) for S in range(200, 322, 2) for Tt in range(110, 242, 2)]
    M = pd.read_pickle(os.path.join(H, 'finetips.pkl')); sub = {p: (M.loc[a:b].values, T.rf.loc[a:b].values) for p, (a, b) in T.PER.items()}
    ok = np.array([220 <= S <= 300 and 130 <= Tt <= 220 for S, Tt in keys]); rng = np.random.default_rng(51)
    def draws():
        for _ in range(NB):
            yield np.mean([sharpe_cols(Mv[ix], rv[ix]) for Mv, rv in sub.values() for ix in [stationary_idx(len(rv), 126, rng)]], 0)
    print('levTips:'); run(keys, draws, (20, 20), [((265, 165), (260, 160)), ((265, 165), (280, 220))], ok)
elif which == '1x':
    import gtaa2 as G
    RF = G.X['^IRX'] / 100 / 252; keys = [(S, L) for S in range(1, 31) for L in range(110, 272, 4)]
    res = pd.read_pickle(os.path.join(H, 'fine1x_wide.pkl')); sub = {}
    for db, (a, b) in G.PER.items():
        Mx = res[db].loc[a:b]; sub[db] = (Mx.values, RF.reindex(Mx.index).ffill().fillna(0).values)
    rng = np.random.default_rng(52)
    def draws():
        for _ in range(NB):
            yield np.mean([sharpe_cols(Mv[ix], rv[ix]) for Mv, rv in sub.values() for ix in [stationary_idx(len(rv), 126, rng)]], 0)
    print('1xGTAA:'); run(keys, draws, (3, 20), [((10, 155), (10, 170)), ((10, 155), (10, 165)), ((10, 155), (15, 160))], np.ones(len(keys), bool))
