"""Einheitliche Regel fuer alle Strategien: Bereichsmittel; Sharpe primaer; Kandidaten innerhalb 0,01 gleichwertig;
unter diesen entscheidet die schwaechste Marktphase."""
import sys, numpy as np, pandas as pd
from common import metrics

def pick(df, sh, worst, tol=0.01):
    best = df[sh].max(); tie = df[df[sh] >= best - tol]
    return tie.sort_values(worst, ascending=False), tie[worst].idxmax()

which = sys.argv[1]
if which == 'tips':
    import levtips_indep as L
    t = pd.read_csv('levtips_grid_ext.csv')
    t['worst'] = t[['Sh1988-2000', 'Sh2001-2012', 'Sh2013-2026']].min(1)
    t['Sh'] = (t.Sh87 + t.Sharpe01) / 2
    rows = []
    for r in t.itertuples():
        if not (170 <= r.S <= 300 and 100 <= r.T <= 260): continue
        q = t[(abs(t.S - r.S) <= 20) & (abs(t['T'] - r.T) <= 20)]
        rows.append(dict(S=r.S, T=r.T, Sh=q.Sh.mean(), worst=q.worst.mean(), DD87=q.DD87.mean(), DD01=q.MaxDD01.mean()))
    sm = pd.DataFrame(rows).set_index(['S', 'T'])
    tie, p = pick(sm, 'Sh', 'worst')
    print(f'levTips: {len(tie)} gleichwertige Bereiche, Wahl {p}'); print(tie.head(12).round(3).to_string())
elif which == '1x':
    D = pd.read_pickle('gtaa1x_decide.pkl'); t1, t2 = D['t1'], D['t2']
    m = t1.merge(t2, on=['S', 'L', 'lbs', 'cool'], suffixes=('_1', '_2'))
    SS = sorted(m.S.unique()); rows = []
    for r in m.itertuples():
        i = SS.index(r.S); q = m[m.S.isin(SS[max(0, i - 1):i + 2]) & (abs(m.L - r.L) <= 20)]
        rows.append(dict(S=r.S, L=r.L, Sh=((q.Sh_1 + q.Sh_2) / 2).mean(), worst=((q.worst_1 + q.worst_2) / 2).mean(),
                         DD1=q.DD_1.mean(), DD2=q.DD_2.mean()))
    sm = pd.DataFrame(rows).set_index(['S', 'L'])
    tie, p = pick(sm, 'Sh', 'worst')
    print(f'1xGTAA SMA: {len(tie)} gleichwertige Bereiche, Wahl {p}'); print(tie.head(12).round(3).to_string())
    for k in [(8, 180), (15, 160), (8, 150)]:
        print(k, sm.loc[k].round(3).to_dict())
elif which == 'mr':
    import mr_indep as M
    from boot import tranche
    SB = {'S50-100': range(50, 105, 5), 'S75-125': range(75, 130, 5), 'S100-150': range(100, 155, 5)}
    LB = {'L150-225': range(150, 230, 5), 'L175-250': range(175, 255, 5), 'L200-275': range(200, 280, 5)}
    RB = {'R21/30/42': (21, 30, 42), 'R42/50/56': (42, 50, 56), 'R63/75/84': (63, 75, 84)}
    GB = {'G50/100/150': (50, 100, 150), 'G100/200/250': (100, 200, 250), 'G200/250/300': (200, 250, 300), 'G200': (200,)}
    TB = {'1/3-2/3': (1 / 3, 2 / 3), '1/2-1/2': (0.5, 0.5)}
    cfgs = []
    for s, S in SB.items():
        for l, Lr in LB.items():
            for r, R in RB.items():
                for g, Gs in GB.items():
                    for tl, T in TB.items():
                        cfgs.append(((s, l, r, g, tl), S, Lr, R, Gs, T))
    res = {}
    for i in range(0, len(cfgs), 36):
        res.update(M.run(cfgs[i:i + 36]))
    rows = []
    for k, by in res.items():
        tr = tranche(by); m = metrics(tr)
        ph = [metrics(tr, a, b)['Sharpe'] for a, b in [('2000', '2008'), ('2009', '2017'), ('2018', '2026')]]
        rows.append(dict(S=k[0], L=k[1], R=k[2], G=k[3], tilt=k[4], Sh=m['Sharpe'], CAGR=m['CAGR'], DD=m['MaxDD'], worst=min(ph)))
    f = pd.DataFrame(rows); f.to_csv('mr_factorial.csv', index=False)
    print('Haupteffekte (Mittel ueber alle anderen Dimensionen):')
    for dim in ['S', 'L', 'R', 'G', 'tilt']:
        g = f.groupby(dim)[['Sh', 'worst', 'CAGR', 'DD']].mean(); tie, p = pick(g, 'Sh', 'worst')
        print(f'  {dim}: Wahl {p}'); print('   ' + g.round(3).to_string().replace('\n', '\n   '))
    base = f[(f.S == 'S75-125') & (f.L == 'L175-250') & (f.R == 'R42/50/56') & (f.G == 'G100/200/250')]
    print(base.round(3).to_string(index=False))
