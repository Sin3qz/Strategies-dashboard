"""Out-of-Sample: Plateau-Mitte in einer Zeithaelfte waehlen, in der anderen pruefen (levTips, 1xGTAA)."""
import os, numpy as np, pandas as pd
from choose import sharpe_cols, smooth, plateau
H = os.path.dirname(os.path.abspath(__file__))
X = pd.read_pickle(os.path.join(H, 'px.pkl')); rf = X['^IRX'] / 100 / 252

def analyse(name, keys, M, halves, d1, d2, step1, cand=None):
    out = {}
    for a, b in halves:
        Mx = M.loc[a:b]; r = rf.reindex(Mx.index).ffill().fillna(0).values
        sh = dict(zip(keys, sharpe_cols(Mx.values, r)))
        out[(a, b)] = (sh, smooth(sh, keys, d1, d2, step1))
    (h1, (s1, g1)), (h2, (s2, g2)) = list(out.items())
    ks = [k for k in keys if cand is None or cand(k)]
    print(f'{name}: Korrelation der geglaetteten Flaechen zwischen den Haelften {np.corrcoef([g1[k] for k in ks], [g2[k] for k in ks])[0, 1]:+.2f}, '
          f'der Einzelpunkte {np.corrcoef([s1[k] for k in ks], [s2[k] for k in ks])[0, 1]:+.2f}')
    for (ha, (sa, ga)), (hb, (sb, gb)) in [((h1, out[h1]), (h2, out[h2])), ((h2, out[h2]), (h1, out[h1]))]:
        pl, c = plateau(ga, cand=cand)
        near = min(ks, key=lambda k: ((k[0] - c[0]) / 20) ** 2 + ((k[1] - c[1]) / 20) ** 2)
        best = max(ks, key=lambda k: sa[k])
        allv = np.array([sb[k] for k in ks])
        pct = lambda v: (allv < v).mean() * 100
        print(f'  Wahl {ha[0]}-{ha[1]}: Mitte {c[0]:.0f}/{c[1]:.0f} -> in {hb[0]}-{hb[1]} Sharpe {sb[near]:.3f} (besser als {pct(sb[near]):.0f} % aller Kombinationen); '
              f'Einzelbester {best} -> {sb[best]:.3f} ({pct(sb[best]):.0f} %); Mittel aller {allv.mean():.3f}')

keys, M = pd.read_pickle(os.path.join(H, 'tips2_returns.pkl'))
analyse('levTipsRegime (S&P x TIPS)', keys, M, [('1993-01-01', '2009-12-31'), ('2010-01-01', '2026-11-27')], 20, 20, None,
        cand=lambda k: 170 <= k[0] <= 300 and 100 <= k[1] <= 260)
res = pd.read_pickle(os.path.join(H, 'gtaa2_returns.pkl'))
keys, M = res[1]
analyse('1xGTAA Ersatzindizes (kurz x lang)', keys, M, [('1996-07-01', '2010-12-31'), ('2011-01-01', '2026-11-27')], None, 20, 1)
keys, M = res[2]
analyse('1xGTAA echte ETFs (kurz x lang)', keys, M, [('2013-01-01', '2019-12-31'), ('2020-01-01', '2026-11-27')], None, 20, 1)
