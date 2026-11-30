"""Monte-Carlo-Permutationstest (Masters): Tagesrenditen aller Reihen gemeinsam zufaellig umordnen (zerstoert Trends,
erhaelt Verteilung und Querkorrelation), Raster neu optimieren, bestes Sharpe mit dem echten besten vergleichen.
p = (1 + #Permutationen mit Bestwert >= echtem Bestwert) / (1 + n). Aufruf: python3 perm.py <tips|1x|lev|mr> <n>"""
import sys, numpy as np, pandas as pd
which, n = sys.argv[1], int(sys.argv[2]); rng = np.random.default_rng(42)

def shp(r, rfv):
    ex = r - rfv; return ex.mean() / ex.std() * np.sqrt(252)

def permute_prices(df, start):
    """df: Kursindizes (inkl. rf-Spalte als Rendite); ab start gemeinsam permutieren."""
    R = df.pct_change(); m = R.index >= start; Rv = R.values.copy()
    sel = np.where(m)[0]; Rv[sel] = Rv[rng.permutation(sel)]
    out = (1 + pd.DataFrame(Rv, index=df.index, columns=df.columns).fillna(0)).cumprod()
    return out.where(df.notna())

if which == 'tips':
    import tips2 as T
    G = [(S, Tt) for S in range(180, 330, 20) for Tt in range(100, 290, 30)]
    base = pd.DataFrame({'SPX': T.SPX, 'TIPS': T.TIPS, 'TLT': T.TLT, 'BOND': T.BOND, 'RF': (1 + T.rf).cumprod()})
    def best(df):
        T.SPX, T.TIPS, T.TLT = df.SPX, df.TIPS, df.TLT
        rf = df.RF.pct_change().fillna(T.rf.iloc[0]); T.rf = rf
        T.r_spx = 3 * df.SPX.pct_change() - 2 * rf - T.FEE; T.r_bond = 3 * df.BOND.pct_change() - 2 * rf - T.FEE
        v = [shp(T.run(S, Tt).loc['1993':].values, rf.loc['1993':].values) for S, Tt in G]
        return max(v)
    real = best(base); start = pd.Timestamp('1988-01-04')
    sims = [best(permute_prices(base, start)) for _ in range(n)]
elif which == '1x':
    import gtaa2 as Gx
    G = [(S, L) for S in (5, 10, 15, 20, 30) for L in (100, 130, 160, 190, 220, 250)]
    rf = Gx.X['^IRX'] / 100 / 252
    def best(P):
        r = rf.reindex(P.index).ffill().fillna(0)
        return max(shp(Gx.run(P, S, L).loc['1996-07':].values, r.loc['1996-07':].values) for S, L in G)
    P = Gx.DB1; real = best(P); start = P.dropna().index[0]
    sims = [best(permute_prices(P, start)) for _ in range(n)]
elif which == 'lev':
    import lev2 as L2
    L2.OFFS = (0,)
    G = [20, 30, 40, 50, 60, 80]; B = list(range(125, 226)); RK = [(1, 3, 6, 12), (3, 6, 12)]
    sig0, inv0 = L2.SIG.copy(), L2.INV.copy()
    def best(sig, inv):
        L2.SIG, L2.INV = sig, inv; L2._sma.clear(); L2._mom.clear()
        RI = inv.pct_change().values
        L2.RL = L2.LEV * RI - (L2.LEV - 1) * L2.rf.values[:, None] - np.where(L2.LEV > 1, L2.FEE, 0); L2.RL_cov = np.nan_to_num(L2.RL)
        M = L2.simulate([dict(S=S, Ls=B, rk=RK, vt=0.55, excl=('BTC',)) for S in G])
        rv = L2.rf.reindex(M.index).values
        return max(shp(M[j].values, rv) for j in range(len(G)))
    real = best(sig0, inv0)
    both = pd.concat([sig0.add_prefix('s_'), inv0.add_prefix('i_')], axis=1).drop(columns=['s_BTC', 'i_BTC'])
    sims = []
    for _ in range(n):
        pp = permute_prices(both, pd.Timestamp('1986-06-01'))
        sig = pd.DataFrame({a: pp['s_' + a] for a in ['NDX', 'BOND', 'GOLD']}); sig['BTC'] = np.nan
        inv = pd.DataFrame({a: pp['i_' + a] for a in ['NDX', 'BOND', 'GOLD']}); inv['BTC'] = np.nan
        sims.append(best(sig[L2.A], inv[L2.A]))
elif which == 'mr':
    import mr2 as M2
    M2.OFFS = (0,)
    import lev2
    G = [(range(75, 130, 5), range(lo, lo + 80, 5), (42, 50, 56), (200,)) for lo in (150, 175, 200, 225)]
    G += [(range(75, 130, 5), range(200, 280, 5), R, (200,)) for R in [(21, 30, 42), (63, 75, 84)]]
    sig0, inv0 = M2.SIG.copy(), M2.INV.copy()
    def best(sig, inv):
        M2.SIG, M2.INV = sig, inv; M2._s.clear(); M2.V = sig.values
        M2.RL = 3 * inv.pct_change().values - 2 * M2.rf.values[:, None] - M2.FEE
        import mr2
        M = M2.simulate(G); rv = M2.rf.reindex(M.index).values
        return max(shp(M[j].values, rv) for j in range(len(G)))
    real = best(sig0, inv0)
    both = pd.concat([sig0.add_prefix('s_'), inv0.add_prefix('i_')], axis=1)
    sims = []
    for _ in range(n):
        pp = permute_prices(both, pd.Timestamp('1997-07-02'))
        sims.append(best(pd.DataFrame({a: pp['s_' + a] for a in M2.A}), pd.DataFrame({a: pp['i_' + a] for a in M2.A})))
sims = np.array(sims)
p = (1 + (sims >= real).sum()) / (1 + len(sims))
print(f'{which}: echter Bestwert Sharpe {real:.3f} | Permutationen: Mittel {sims.mean():.3f}, 95%-Quantil {np.percentile(sims, 95):.3f}, Max {sims.max():.3f} | p = {p:.4f} (n={len(sims)})')
