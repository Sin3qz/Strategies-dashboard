import os, numpy as np, pandas as pd
from lev2 import sharpe, rf, H
from choose import sharpe_cols, stationary_idx
keys, M = pd.read_pickle(os.path.join(H, 'lev2_returns.pkl'))
K = {k: i for i, k in enumerate(keys)}
SS = sorted({k[1] for k in keys if k[0] == 'S'})
PH = [('1988', '1999'), ('2000', '2012'), ('2013', '2026')]
def mdd(r):
    e = (1 + r.dropna()).cumprod(); return (e / e.cummax() - 1).min()
def prof(tag, which, a=None, b=None, Mx=None):
    Mx = M if Mx is None else Mx
    return np.array([sharpe(Mx[K[(tag, S, which)]], a, b) for S in SS])
def smooth1(v, d=10):
    return np.array([v[[j for j, t in enumerate(SS) if abs(t - S) <= d]].mean() for S in SS])
def center(v, tol=0.01):
    sm = smooth1(v); pl = [SS[j] for j in range(len(SS)) if sm[j] >= sm.max() - tol]
    return pl, np.mean(pl), sm

print('1) SMA kurz, ohne Bitcoin 1988-2026 (Hauptkennzahl), mit Bitcoin als Gegenprobe')
p0 = prof('S', 'ohne'); p1 = prof('S', 'mit'); p9 = prof('S9', 'ohne')
pl, c, sm = center(p0)
for j, S in enumerate(SS):
    r = M[K[('S', S, 'ohne')]]
    ph = [sharpe(r, a, b) for a, b in PH]
    print(f'  S{S:3d}: ohne BTC {p0[j]:.3f} (geglaettet {sm[j]:.3f}) MaxDD {mdd(r)*100:4.0f}% Phasen {[round(x, 2) for x in ph]} | mit BTC {p1[j]:.3f} | 1/3/6/9 statt 1/3/6/12 {p9[j]:.3f}')
print(f'  Plateau {pl}, Mitte {c:.1f}')
# Bootstrap der Plateau-Mitte (ohne BTC)
idx = M.loc['1988':].index; Mo = M.loc[idx, [K[('S', S, 'ohne')] for S in SS]].values; rv = rf.reindex(idx).values
rng = np.random.default_rng(3); cs = []
for b in range(300):
    ix = stationary_idx(len(rv), 126, rng); cs.append(center(sharpe_cols(Mo[ix], rv[ix]))[1])
q = np.percentile(cs, [10, 25, 50, 75, 90]); print(f'  Bootstrap Plateau-Mitte: 10% {q[0]:.0f} | 25% {q[1]:.0f} | Median {q[2]:.0f} | 75% {q[3]:.0f} | 90% {q[4]:.0f}')
# Out-of-Sample: Wahl in einer Haelfte, Pruefung in der anderen
for a, b, c2, d2 in [('1988', '2006', '2007', '2026'), ('2007', '2026', '1988', '2006')]:
    pa = prof('S', 'ohne', a, b); pb = prof('S', 'ohne', c2, d2)
    _, ca, _ = center(pa); best_a = SS[int(np.argmax(pa))]
    print(f'  OOS: Wahl {a}-{b}: Plateau-Mitte {ca:.0f}, Einzelbester S{best_a} | in {c2}-{d2}: Sharpe Einzelbester {pb[SS.index(best_a)]:.3f}, '
          f'nahe Mitte S{min(SS, key=lambda s: abs(s - ca))} {pb[SS.index(min(SS, key=lambda s: abs(s - ca)))]:.3f}, Durchschnitt aller S {pb.mean():.3f}; '
          f'Korrelation der Profile {np.corrcoef(pa, pb)[0, 1]:+.2f}')
print('  Momentum 1/3/6/12 besser als 1/3/6/9 bei', int((p0 > p9).sum()), 'von', len(SS), 'Laengen')
print('\n2) Band der langen SMAs (ohne BTC; Mittel ueber S 30/40/50)')
for lo in (100, 112, 125, 137, 150):
    v = [sharpe(M[K[('B', lo, S)]]) for S in (30, 40, 50)]
    w = [min(sharpe(M[K[('B', lo, S)]], a, b) for a, b in PH) for S in (30, 40, 50)]
    d = [mdd(M[K[('B', lo, S)]]) for S in (30, 40, 50)]
    print(f'  L {lo}-{lo+100}: Sharpe {np.mean(v):.3f}  schwaechste Phase {np.mean(w):.3f}  MaxDD {np.mean(d)*100:.0f}%')
print('\n3) Vol-Target (S40)')
for v in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, None):
    a = M[K[('VT', v, 'mit')]]; b = M[K[('VT', v, 'ohne')]]
    print(f"  VT {('aus' if v is None else f'{v:.0%}'):>4}: mit BTC Sharpe {sharpe(a):.3f} MaxDD {mdd(a)*100:.0f}% | ohne BTC Sharpe {sharpe(b):.3f} MaxDD {mdd(b)*100:.0f}%")
