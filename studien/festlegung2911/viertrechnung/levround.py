"""levGTAA SMA kurz: gleichmaessiges Raster 20-100 (5er), ohne Bitcoin, zwei unabhaengige Rechnungen (frisch: lev2; erste: indep),
Plateau (geglaettet +-10, Toleranz 0,01), Mitte, Bootstrap: Anteil im Plateau je Kandidat."""
import os, sys, numpy as np, pandas as pd
from choose import stationary_idx
from ofit import sharpe_cols
H = os.path.dirname(os.path.abspath(__file__))
SS = list(range(20, 105, 5)); NB = 300
B = list(range(125, 226)); NEW = [(1, 3, 6, 12), (3, 6, 12)]

def engine_fresh():
    import lev2
    M = lev2.simulate([dict(S=S, Ls=B, rk=NEW, vt=0.55, excl=('BTC',)) for S in SS])
    return M.loc['1988-01-01':].values, lev2.rf.reindex(M.loc['1988-01-01':].index).values

def engine_first():
    sys.path.insert(0, os.path.join(H, '..', 'indep'))
    cwd = os.getcwd(); os.chdir(os.path.join(H, '..', 'indep'))
    import levgtaa_btc as LB
    for S in SS:
        if S not in LB.sma:
            LB.sma[S] = LB.px.rolling(S, min_periods=S).mean().values
    tr = LB.run_W([(f'S{S}', LB.vt(LB.weights_ex(S, B, NEW, excl=('BTC',)))) for S in SS])
    os.chdir(cwd)
    M = pd.concat([tr[f'S{S}'] for S in SS], axis=1).loc['1988-01-01':].dropna()
    return M.values, LB.rf.reindex(M.index).values

def analyse(name, Mv, rv):
    S = np.array(SS, float)
    def sm(sh): return np.array([sh[np.abs(S - s) <= 10].mean() for s in S])
    rng = np.random.default_rng(41); base = sm(sharpe_cols(Mv, rv)); pl0 = base >= base.max() - 0.01
    inpl = np.zeros(len(SS)); cents = []
    for _ in range(NB):
        ix = stationary_idx(len(rv), 126, rng); v = sm(sharpe_cols(Mv[ix], rv[ix])); p = v >= v.max() - 0.01
        inpl += p; cents.append(S[p].mean())
    q = np.percentile(cents, [25, 50, 75])
    print(f'{name}: Plateau {S[pl0].min():.0f}-{S[pl0].max():.0f}, Mitte {S[pl0].mean():.1f} | Bootstrap-Mitte 25% {q[0]:.0f} Median {q[1]:.0f} 75% {q[2]:.0f}')
    print('   ' + ' '.join(f'S{int(s)}:{base[j]:.3f}/{inpl[j]/NB:.0%}' for j, s in enumerate(S)))
    return inpl / NB, base

if __name__ == '__main__':
    a, _ = analyse('Frische Rechnung (VFITX, 0,95 %)', *engine_fresh())
    b, _ = analyse('Erste Rechnung (TNX-Anleihe, 0,85 %)', *engine_first())
    print('Mittel beider Rechnungen, Anteil im Plateau: ' + ' '.join(f'S{s}:{(a[j]+b[j])/2:.0%}' for j, s in enumerate(SS)))
