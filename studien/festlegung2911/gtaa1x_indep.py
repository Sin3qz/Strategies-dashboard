"""1xGTAA unabhaengig nachgerechnet (Ersatzindizes 1995+): Raster SMA kurz x SMA lang, Ranglisten, Cooldown."""
from common import *

A = ['NDX', 'EM', 'EU', 'B710', 'GOLD', 'COM', 'CASH']
px = pd.DataFrame({a: P[a] for a in A}).loc['1994-05-01':]
idx = px.index
R = px.pct_change(); R['CASH'] = rf.reindex(idx)
Rv = np.nan_to_num(R.values)

def target(S, L, lbs, tilt=(0.4, 0.6)):
    mom = sum(px.pct_change(21 * m).values for m in lbs)
    trend = px.rolling(S).mean().values > px.rolling(L).mean().values
    ok = trend & (mom > 0)
    order = np.argsort(-np.nan_to_num(mom, nan=-9), 1)
    W = np.zeros_like(mom)
    rows = np.arange(len(idx))
    for p, w in enumerate(tilt):
        a = order[:, p]
        W[rows, a] += np.where(ok[rows, a], w, 0)
    W[:, -1] += 1 - W.sum(1)                              # leerer Platz -> Cash (Geldmarkt)
    valid = ~np.isnan(mom).any(1) & ~np.isnan(px.rolling(L).mean().values).any(1)
    return W, valid

def run(cfgs, cools):
    Ws = []; Vs = []
    for S, L, lbs in cfgs:
        W, v = target(S, L, lbs); Ws.append(W); Vs.append(v)
    W = np.stack(Ws, 1); V = np.stack(Vs, 1)            # days x configs x assets
    out = {}
    for cool in cools:
        nC = len(cfgs); cur = np.zeros((nC, len(A))); cur[:, -1] = 1; frozen = np.full(nC, -1)
        hold = np.zeros((nC, len(A))); hold[:, -1] = 1
        ret = np.zeros((len(idx), nC)); pending = None
        for i in range(len(idx)):
            # Rendite des Tages mit gehaltenen (mitlaufenden) Gewichten
            g = hold * (1 + Rv[i]); tot = g.sum(1); ret[i] = tot - 1; hold = g / tot[:, None]
            if pending is not None:                          # Handel zum Schluss heute (Signal gestern)
                m = ~np.isnan(pending[:, 0])
                to = np.where(m, np.abs(np.nan_to_num(pending) - hold).sum(1), 0); ret[i] = (1 + ret[i]) * (1 - 0.001 * to) - 1
                hold = np.where(np.isnan(pending), hold, pending); pending = None
            tg = W[i]; can = V[i] & (i > frozen)
            if pending is not None: pass
            ch = can & (np.abs(tg - cur).sum(1) > 1e-9)
            if ch.any():
                cur = np.where(ch[:, None], tg, cur); frozen = np.where(ch, i + cool, frozen)
                pending = np.where(ch[:, None], tg, np.nan)
        for j, c in enumerate(cfgs):
            out[c[:2] + (c[2], cool)] = pd.Series(ret[:, j], index=idx)
    return out

PER = [('1996', '2005'), ('2006', '2015'), ('2016', '2026')]

def table(res, start='1996-07-01'):
    rows = []
    for (S, L, lbs, cool), r in res.items():
        m = metrics(r, start)
        row = dict(S=S, L=L, lbs='/'.join(map(str, lbs)), cool=cool, Sharpe=m['Sharpe'], CAGR=m['CAGR'], MaxDD=m['MaxDD'])
        for a, b in PER:
            row[f'Sh{a}-{b}'] = metrics(r, a, b)['Sharpe']
        rows.append(row)
    return pd.DataFrame(rows)

if __name__ == '__main__':
    N12 = (1, 3, 6, 12); N9 = (1, 3, 6, 9)
    cfgs = [(S, L, N12) for S in [1, 5, 8, 10, 12, 15, 18, 20, 25, 30, 40] for L in range(100, 260, 10)]
    cfgs += [(S, L, N9) for S in [8, 15, 20] for L in [150, 160, 180]]
    res = run(cfgs, [10]); t = table(res); t.to_csv('gtaa1x_grid.csv', index=False)
    res2 = run([(15, 160, N12), (8, 150, N12), (20, 160, N12), (15, 180, N12)], [0, 5, 8, 10, 12, 15, 20])
    table(res2).to_csv('gtaa1x_cool.csv', index=False)
    pd.to_pickle({**res, **res2}, 'gtaa1x_res.pkl')
    print('fertig')
