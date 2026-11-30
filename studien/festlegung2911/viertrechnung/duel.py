"""Paarvergleiche (vorab festgelegte Kriterien): Leistung, gepaarter Bootstrap, Teilzeitraeume, 16 Bloecke, OOS-Haelften,
Robustheit (Nachbarschaft, schlechtester Nachbar, Bootstrap-Anteil im Plateau)."""
import os, sys, numpy as np, pandas as pd
from ofit import perf, sharpe_cols
from choose import stationary_idx
H = os.path.dirname(os.path.abspath(__file__))

def sh(x, r):
    e = x - r; return e.mean() / e.std(ddof=1) * np.sqrt(252)

def duel(lab, a, b, rv, idx, nb=1000, seed=0):
    rng = np.random.default_rng(seed)
    pa, pb = perf(a, rv), perf(b, rv)
    d0 = sh(a, rv) - sh(b, rv); ds = []
    for _ in range(nb):
        ix = stationary_idx(len(rv), 126, rng); ds.append(sh(a[ix], rv[ix]) - sh(b[ix], rv[ix]))
    se = np.std(ds)
    n = len(rv); p6 = np.array_split(np.arange(n), 6); p16 = np.array_split(np.arange(n), 16)
    w6 = sum(sh(a[p], rv[p]) > sh(b[p], rv[p]) for p in p6); w16 = sum(sh(a[p], rv[p]) > sh(b[p], rv[p]) for p in p16)
    h = n // 2; o1 = sh(a[:h], rv[:h]) - sh(b[:h], rv[:h]); o2 = sh(a[h:], rv[h:]) - sh(b[h:], rv[h:])
    print(f'  {lab}  ({idx[0].year}-{idx[-1].year})')
    print(f'     Sharpe {pa["Sharpe"]:.3f} vs {pb["Sharpe"]:.3f} | Sortino {pa["Sortino"]:.3f} vs {pb["Sortino"]:.3f} | CAGR {pa["CAGR"]*100:.1f} vs {pb["CAGR"]*100:.1f} % | '
          f'MaxDD {pa["MaxDD"]*100:.1f} vs {pb["MaxDD"]*100:.1f} % | Calmar {pa["Calmar"]:.2f} vs {pb["Calmar"]:.2f}')
    print(f'     Sharpe-Differenz {d0:+.3f}, SE {se:.3f}, z = {d0/se:+.2f} | besser in {w6}/6 Teilzeitraeumen, {w16}/16 Bloecken | '
          f'Haelfte 1 {o1:+.3f}, Haelfte 2 {o2:+.3f} ({"gleiche Richtung" if np.sign(o1) == np.sign(o2) else "Richtung kippt"})')
    return d0 / se

which = sys.argv[1]
if which == '1x':
    import gtaa2 as G
    RF = G.X['^IRX'] / 100 / 252
    pairs = [((10, 155), (10, 160)), ((10, 155), (15, 155)), ((10, 160), (15, 160))]
    for db, P in [(1, G.DB1), (2, G.DB2)]:
        a0, b0 = G.PER[db]; print(f'== 1xGTAA Datenbasis {db} ({"Ersatzindizes" if db == 1 else "echte ETFs"})')
        cache = {}
        for A, B in pairs:
            for k in (A, B):
                if k not in cache:
                    cache[k] = G.run(P, *k).loc[a0:b0]
            idx = cache[A].index; rv = RF.reindex(idx).ffill().fillna(0).values
            duel(f'{A[0]}/{A[1]} gegen {B[0]}/{B[1]}', cache[A].values, cache[B].values, rv, idx, seed=db)
    # Robustheit aus dem feinen Raster
    keys = [(S, L) for S in range(1, 31) for L in range(110, 272, 4)]; K = np.array(keys, float)
    res = pd.read_pickle(os.path.join(H, 'fine1x_wide.pkl')); sub = {}
    for db, (a, b) in G.PER.items():
        Mx = res[db].loc[a:b]; sub[db] = (Mx.values, RF.reindex(Mx.index).ffill().fillna(0).values)
    from ofit import nb_matrix
    A = nb_matrix(keys, (3, 20)); pts = [(10, 155), (10, 160), (15, 155), (15, 160)]
    box = np.array([(np.abs(K[:, 0] - p[0]) <= 3) & (np.abs(K[:, 1] - p[1]) <= 20) for p in pts], float)
    base = np.mean([sharpe_cols(*sub[d]) for d in sub], 0)
    print('== 1xGTAA Robustheit (beide Datenbasen gemittelt; Nachbarschaft kurz +-3, lang +-20)')
    for j, p in enumerate(pts):
        m = box[j] > 0; print(f'   {p[0]}/{p[1]}: geglaettet {base[m].mean():.4f} | schlechtester Nachbar {base[m].min():.4f} | Streuung der Nachbarn {base[m].std():.4f}')
    boxn = box / box.sum(1, keepdims=True); rng = np.random.default_rng(61); I = []
    for _ in range(400):
        s = np.mean([sharpe_cols(Mv[ix], rv[ix]) for Mv, rv in sub.values() for ix in [stationary_idx(len(rv), 126, rng)]], 0)
        sm = A @ s; I.append((boxn @ s) >= sm.max() - 0.01)
    I = np.array(I, float)
    for x, y in [(0, 1), (0, 2), (1, 3)]:
        d = I[:, x] - I[:, y]; se = d.std(ddof=1) / np.sqrt(len(d))
        print(f'   Bootstrap im Plateau: {pts[x]} {I[:, x].mean():.0%} vs {pts[y]} {I[:, y].mean():.0%}: {d.mean()*100:+.1f} Pp., z = {d.mean()/se:+.2f}')
else:
    import levround as LR
    for tag, excl in [('ohne Bitcoin', True), ('mit Bitcoin', False)]:
        import lev2
        B = list(range(125, 226)); NEW = [(1, 3, 6, 12), (3, 6, 12)]
        M = lev2.simulate([dict(S=S, Ls=B, rk=NEW, vt=0.55, **({'excl': ('BTC',)} if excl else {})) for S in (35, 40)]).loc['1988-01-01':]
        print(f'== levGTAA frische Rechnung, {tag}')
        duel('S35 gegen S40', M[0].values, M[1].values, lev2.rf.reindex(M.index).values, M.index, seed=7)
    sys.path.insert(0, os.path.join(H, '..', 'indep')); cwd = os.getcwd(); os.chdir(os.path.join(H, '..', 'indep'))
    import levgtaa_btc as LB
    for S in (35, 45):
        if S not in LB.sma: LB.sma[S] = LB.px.rolling(S, min_periods=S).mean().values
    for tag, excl in [('ohne Bitcoin', ('BTC',)), ('mit Bitcoin', ())]:
        tr = LB.run_W([(f'S{S}', LB.vt(LB.weights_ex(S, B, NEW, excl=excl))) for S in (35, 40)])
        a, b = tr['S35'].loc['1988':].dropna(), tr['S40'].loc['1988':].dropna(); idx = a.index.intersection(b.index)
        print(f'== levGTAA erste Rechnung (21 Entscheidungstage), {tag}')
        duel('S35 gegen S40', a.loc[idx].values, b.loc[idx].values, LB.rf.reindex(idx).values, idx, seed=8)
    os.chdir(cwd)
