"""Gemeinsame Rundung auf das 5er-Raster: Kandidaten um die Plateau-Mitte, bewertet auf dem feinen Raster.
Je Kandidat: geglaetteter Wert (Box um den Kandidaten), Anteil der Bootstrap-Ziehungen im Plateau, Anteil 'bester Kandidat'."""
import os, sys, numpy as np, pandas as pd
from ofit import sharpe_cols, nb_matrix
from choose import stationary_idx
H = os.path.dirname(os.path.abspath(__file__))

def evaluate(keys, draws, box, cands, ok, tol=0.01):
    """draws: Liste von Sharpe-Vektoren (Index 0 = Originaldaten). box: (d1, d2) Halbbreiten."""
    K = np.array(keys, float); A = nb_matrix(keys, box)
    B = np.array([[(np.abs(K[:, 0] - c[0]) <= box[0] + 1e-9) & (np.abs(K[:, 1] - c[1]) <= box[1] + 1e-9) for c in cands]])[0].astype(float)
    B = B / B.sum(1, keepdims=True)
    inpl = np.zeros(len(cands)); best = np.zeros(len(cands)); vals = []; cents = []
    for d, sh in enumerate(draws):
        sm = A @ sh; mx = sm[ok].max(); cv = B @ sh
        pl = ok & (sm >= mx - tol); cents.append(K[pl].mean(0))
        if d == 0:
            vals = cv; mx0 = mx; cent0 = K[pl].mean(0)
            continue
        inpl += cv >= mx - tol; best[np.argmax(cv)] += 1
    n = len(draws) - 1; cents = np.array(cents[1:])
    sd = cents.std(0)
    rows = []
    for j, c in enumerate(cands):
        dist = np.sqrt((((np.array(c) - cent0) / sd) ** 2).sum())
        rows.append(dict(Kandidat=f'{c[0]}/{c[1]}', geglaettet=vals[j], Abstand_zum_Max=mx0 - vals[j], im_Plateau=inpl[j] / n,
                         bester_Kandidat=best[j] / n, Abstand_Mitte_in_SD=dist))
    return pd.DataFrame(rows).set_index('Kandidat'), cent0, sd

which = sys.argv[1]; NB = 300
if which == 'tips':
    import tips2 as T
    keys = [(S, Tt) for S in range(200, 322, 2) for Tt in range(110, 242, 2)]
    M = pd.read_pickle(os.path.join(H, 'finetips.pkl'))
    sub = {p: (M.loc[a:b].values, T.rf.loc[a:b].values) for p, (a, b) in T.PER.items()}
    ok = np.array([220 <= S <= 300 and 130 <= Tt <= 220 for S, Tt in keys])
    rng = np.random.default_rng(31)
    draws = [np.mean([sharpe_cols(*sub[p]) for p in sub], 0)]
    for _ in range(NB):
        draws.append(np.mean([sharpe_cols(Mv[ix], rv[ix]) for Mv, rv in sub.values() for ix in [stationary_idx(len(rv), 126, rng)]], 0))
    cands = [(s, t) for s in range(220, 305, 5) for t in range(140, 235, 5)]
    tab, c0, sd = evaluate(keys, draws, (20, 20), cands, ok)
    print(f'levTips: Plateau-Mitte {c0[0]:.1f} / {c0[1]:.1f}, Bootstrap-Streuung der Mitte (SD) {sd[0]:.1f} / {sd[1]:.1f}')
    print(tab.sort_values('im_Plateau', ascending=False).head(12).round(3).to_string())
elif which == '1x':
    import gtaa2 as G
    RF = G.X['^IRX'] / 100 / 252
    keys = [(S, L) for S in range(1, 31) for L in range(110, 272, 4)]
    res = pd.read_pickle(os.path.join(H, 'fine1x_wide.pkl'))
    sub = {}
    for db, (a, b) in G.PER.items():
        Mx = res[db].loc[a:b]; sub[db] = (Mx.values, RF.reindex(Mx.index).ffill().fillna(0).values)
    ok = np.ones(len(keys), bool); rng = np.random.default_rng(32)
    draws = [np.mean([sharpe_cols(*sub[db]) for db in sub], 0)]
    for _ in range(NB):
        draws.append(np.mean([sharpe_cols(Mv[ix], rv[ix]) for Mv, rv in sub.values() for ix in [stationary_idx(len(rv), 126, rng)]], 0))
    cands = [(s, l) for s in (5, 10, 15, 20) for l in range(140, 225, 5)]
    tab, c0, sd = evaluate(keys, draws, (3, 20), cands, ok)
    print(f'1xGTAA: Plateau-Mitte {c0[0]:.2f} / {c0[1]:.1f}, Bootstrap-Streuung der Mitte (SD) {sd[0]:.1f} / {sd[1]:.1f}')
    print(tab.sort_values('im_Plateau', ascending=False).head(12).round(3).to_string())
    # Abstand der Linien (Verhaeltnis lang/kurz) als zusaetzliche Pruefung
    print('Verhaeltnis lang/kurz: Mitte', round(c0[1] / c0[0], 1), '|', ', '.join(f'{s}/{l}: {l/s:.1f}' for s, l in cands))
