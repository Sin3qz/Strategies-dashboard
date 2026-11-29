"""MR-Rebound unabhaengig nachgerechnet: Nachbarschaft der Baender (S, L, R, Gate, Tilt), 5 Entscheidungstage je Monat."""
from common import *

A = ['NDX', 'EM', 'INDIA', 'TLT']
px = pd.DataFrame({'NDX': P['NDX'], 'EM': P['EM'], 'INDIA': P['INDIA'], 'TLT': P['TLT']}).loc['1994-01-01':]
idx = px.index
R = pd.DataFrame({'NDX': lev3('NDX'), 'EM': lev3('EM'), 'INDIA': lev3('INDIA'), 'TLT': lev3('B710')}).reindex(idx)
R['CASH'] = rf.reindex(idx)
BASKETS = [[0, 1, 3], [0, 2, 3]]
me = pd.Index(month_ends(idx)); mp = idx.get_indexer(me)[:-1]
OFFS = [0, 4, 8, 12, 16]
D = np.unique(np.concatenate([mp - k for k in OFFS])); D = D[idx[D] >= pd.Timestamp('1998-12-01')]
X = px.values
_sma = {}
def sma(n):
    if n not in _sma:
        _sma[n] = px.rolling(n).mean().values[D]
    return _sma[n]

def weights(Ss, Ls, Rs, Gs, tilt=(1 / 3, 2 / 3)):
    W = np.zeros((len(D), 4))
    rat = np.stack([np.stack([sma(s) / sma(l) - 1 for l in Ls]) for s in Ss])     # nS x nL x days x 4
    conf = [[(X[D] / X[D - r] - 1 > 0) & (X[D] > sma(g)) for g in Gs] for r in Rs]
    n = len(Ss) * len(Ls) * len(Rs) * len(Gs)
    for b in BASKETS:
        rb = rat[..., b]
        o = np.argsort(np.nan_to_num(rb, nan=9), -1)
        w1i, w2i = o[..., 0], o[..., 1]                    # schwaechstes, 2.-schwaechstes (Index im Korb)
        for r in range(len(Rs)):
            for g in range(len(Gs)):
                c = conf[r][g][:, b]                           # days x 3
                c1 = np.take_along_axis(np.broadcast_to(c, rb.shape), w1i[..., None], -1)[..., 0]
                c2 = np.take_along_axis(np.broadcast_to(c, rb.shape), w2i[..., None], -1)[..., 0]
                a1 = np.where(c1 & c2, tilt[0], np.where(c1, max(tilt[0], .5), 0))
                a2 = np.where(c1 & c2, tilt[1], np.where(c2, max(tilt[1], .5), 0))
                for k in range(3):
                    W[:, b[k]] += 0.5 * ((a1 * (w1i == k)).sum((0, 1)) + (a2 * (w2i == k)).sum((0, 1))) / n
    W[np.isnan(rat).any((0, 1, 3))] = 0
    return W

def run(cfgs):
    Ws = [weights(*c[1:]) for c in cfgs]
    res = {}
    for k in OFFS:
        days = mp - k; days = days[idx[days] >= pd.Timestamp('1999-06-01')]
        pos = {d: i for i, d in enumerate(D)}
        tg = {}
        for d in days:
            Wd = np.stack([W[pos[d]] for W in Ws]); tg[idx[d]] = np.hstack([Wd, 1 - Wd.sum(1, keepdims=True)])
        out = simulate(R, tg)
        for j, c in enumerate(cfgs):
            res.setdefault(c[0], {})[k] = out[j].loc['2000-01-01':]
    return res

if __name__ == '__main__':
    S0, L0, R0, G0 = range(75, 130, 5), range(175, 255, 5), (42, 50, 56), (100, 200, 250)
    cfgs = [('Basis S75-125 L175-250 R42/50/56 G100/200/250', S0, L0, R0, G0),
            ('S50-100', range(50, 105, 5), L0, R0, G0), ('S100-150', range(100, 155, 5), L0, R0, G0),
            ('L150-225', S0, range(150, 230, 5), R0, G0), ('L200-275', S0, range(200, 280, 5), R0, G0),
            ('R21/30/42', S0, L0, (21, 30, 42), G0), ('R63/75/84', S0, L0, (63, 75, 84), G0),
            ('G50/100/150', S0, L0, R0, (50, 100, 150)), ('G200/250/300', S0, L0, R0, (200, 250, 300)),
            ('Gate nur 200', S0, L0, R0, (200,))]
    res = run(cfgs)
    import boot
    tilt_cfg = [('Tilt 1/2-1/2', S0, L0, R0, G0, (0.5, 0.5)), ('Tilt 2/3-1/3', S0, L0, R0, G0, (2 / 3, 1 / 3))]
    res.update(run(tilt_cfg))
    pd.to_pickle(res, 'mr_res.pkl')
    rows = []
    for name, by in res.items():
        tr = boot.tranche(by)
        m = metrics(tr); row = dict(cfg=name, Sharpe=m['Sharpe'], CAGR=m['CAGR'], MaxDD=m['MaxDD'],
                                    MaxDD_worstday=min(metrics(r)['MaxDD'] for r in by.values()))
        for a, b in [('2000', '2008'), ('2009', '2017'), ('2018', '2026')]:
            row[f'Sh{a}-{b}'] = metrics(tr, a, b)['Sharpe']
        rows.append(row)
    pd.set_option('display.width', 250)
    print(pd.DataFrame(rows).set_index('cfg').round(3).to_string())
