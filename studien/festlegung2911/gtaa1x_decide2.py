"""1xGTAA: Momentum-Satz und Cooldown am gewaehlten Punkt (Nachbarschaft S 5-10 x L 170-190), beide Datenbasen."""
import numpy as np, pandas as pd
import gtaa1x_indep as G
from common import metrics
D = pd.read_pickle('gtaa1x_decide.pkl')
PH1 = [('1996', '2005'), ('2006', '2015'), ('2016', '2026')]; PH2 = [('2013', '2017'), ('2018', '2021'), ('2022', '2026')]
NB = [(S, L) for S in (5, 8, 10) for L in (170, 180, 190)]
LBS = {'1/3/6/12': (1, 3, 6, 12), '1/3/6/9': (1, 3, 6, 9), '3/6/12': (3, 6, 12), '1/3/6': (1, 3, 6)}
K = ['Sh_1', 'DD_1', 'worst_1', 'Sh_2', 'DD_2', 'worst_2']

def evaluate(cfgs, cools):
    out = []
    for db, start, PH in [(1, '1996-07-01', PH1), (2, '2013-01-01', PH2)]:
        if db == 1:
            G.px = G.pd.DataFrame({a: G.P[a] for a in G.A}).loc['1994-05-01':]; G.idx = G.px.index
            R = G.px.pct_change(); R['CASH'] = G.rf.reindex(G.idx); G.Rv = np.nan_to_num(R.values)
        else:
            G.px = D['px2']; G.idx = G.px.index; G.Rv = np.nan_to_num(G.px.pct_change().values)
        res = G.run(cfgs, cools)
        for (S, L, lbs, cool), r in res.items():
            m = metrics(r, start)
            out.append(dict(db=db, S=S, L=L, lbs='/'.join(map(str, lbs)), cool=cool, Sh=m['Sharpe'], DD=m['MaxDD'],
                            worst=min(metrics(r, a, b)['Sharpe'] for a, b in PH)))
    o = pd.DataFrame(out)
    w = o.pivot_table(index=['S', 'L', 'lbs', 'cool'], columns='db', values=['Sh', 'DD', 'worst'])
    w.columns = [f'{a}_{b}' for a, b in w.columns]
    return w.reset_index()

w = evaluate([(S, L, v) for S, L in NB for v in LBS.values()], [10])
g = w.groupby('lbs')[K].mean(); g['rang'] = g.rank(ascending=False).mean(1)
print('Momentum-Satz (Mittel Nachbarschaft 8/180, Cooldown 10):'); print(g.round(3).sort_values('rang').to_string())
best = g.rang.idxmin()
w2 = evaluate([(S, L, LBS[best]) for S, L in NB], [5, 8, 10, 12, 15, 20])
g2 = w2.groupby('cool')[K].mean(); g2['rang'] = g2.rank(ascending=False).mean(1)
print(f'\nCooldown (Momentum {best}):'); print(g2.round(3).to_string())
x = w2[(w2.S == 8) & (w2.L == 180)].set_index('cool')[K]; print('\nPunkt 8/180 je Cooldown:'); print(x.round(3).to_string())
