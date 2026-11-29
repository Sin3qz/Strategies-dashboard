"""levGTAA unabhaengig nachgerechnet: SMA kurz x Ranglisten-Satz x Band, 21 Entscheidungstage je Monat."""
import sys, itertools
from common import *

A = ['NDX', 'BTC', 'B710', 'GOLD']
SIG = {'NDX': P['NDX'], 'BTC': P['BTC'], 'B710': P['TLT'], 'GOLD': P['GOLD']}   # Signal TLT fuer Anleihe
px = pd.DataFrame({a: SIG[a] for a in A}).loc['1985-10-01':]
idx = px.index
R = pd.DataFrame({'NDX': lev3('NDX'), 'BTC': P['BTC'].pct_change(), 'B710': lev3('B710'), 'GOLD': lev3('GOLD')}).reindex(idx)
R['CASH'] = rf.reindex(idx)
X = px.values

def mom(months):
    return np.nanmean(np.stack([X / np.roll(X, 21 * m, 0) - 1 for m in months]), 0) if True else None

def momf(months):
    out = np.stack([px.pct_change(21 * m).values for m in months])
    return out.mean(0)  # NaN, wenn eine Periode fehlt

sma = {n: px.rolling(n, min_periods=n).mean().values for n in sorted(set([1, 10, 20, 30, 40, 50, 60, 75, 100] + list(range(100, 251))))}

def weights(S, Ls, rk_sets, tilt=(0.40, 0.60)):
    Wsum = 0
    for months in rk_sets:
        M = momf(months)                                       # days x A
        order = np.argsort(-np.nan_to_num(M, nan=-9), 1)       # absteigend
        Wr = 0
        for L in Ls:
            elig = (M > 0) & (sma[S] > sma[L])                 # NaN -> False
            e_sorted = np.take_along_axis(elig, order, 1)
            place = np.cumsum(e_sorted, 1) * e_sorted
            n = e_sorted.sum(1, keepdims=True)
            w_sorted = np.where(place == 1, np.where(n == 1, 0.5, tilt[0]), 0) + np.where(place == 2, tilt[1], 0)
            w = np.zeros_like(w_sorted); np.put_along_axis(w, order, w_sorted, 1)
            Wr = Wr + w
        Wsum = Wsum + Wr / len(Ls)
    return Wsum / len(rk_sets)

Rl = R[A].fillna(0)
COV = {n: Rl.rolling(n).cov().values.reshape(len(idx), len(A), len(A)) for n in (42, 63, 84)}

def vt(W, target=0.55):
    f = 0
    for n, C in COV.items():
        v = np.sqrt(np.einsum('ti,tij,tj->t', W, C, W) * 252)
        f = f + np.minimum(1, np.where(v > 0, target / np.where(v > 0, v, 1), 1))
    return W * (f / 3)[:, None]

me = pd.Index(month_ends(idx))
me_pos = idx.get_indexer(me)[:-1]   # letzter (laufender) Monat raus

def run(cfgs, start='1988-01-01'):
    """cfgs: Liste (name, S, Ls, rk_sets, vt_target). Rueckgabe {name: {offset: Tagesrenditen}}"""
    Ws = [vt(weights(S, Ls, rk), tg) for _, S, Ls, rk, tg in cfgs]
    res = {}
    for k in range(21):
        days = idx[me_pos - k]; days = days[days >= pd.Timestamp(start) - pd.Timedelta(days=40)]
        tg = {}
        for d in days:
            i = idx.get_loc(d)
            Wd = np.stack([W[i] for W in Ws])
            tg[d] = np.hstack([Wd, 1 - Wd.sum(1, keepdims=True)])
        out = simulate(R, tg)
        for j, c in enumerate(cfgs):
            res.setdefault(c[0], {})[k] = out[j].loc[start:]
    return res

def summarize(res, periods=(('1988', '1999'), ('2000', '2012'), ('2013', '2026'))):
    rows = []
    for name, by in res.items():
        m = [metrics(r) for r in by.values()]
        row = dict(cfg=name, Sharpe=np.mean([x['Sharpe'] for x in m]), CAGR=np.mean([x['CAGR'] for x in m]),
                   MaxDD_mean=np.mean([x['MaxDD'] for x in m]), MaxDD_worst=np.min([x['MaxDD'] for x in m]),
                   MaxDD_ME=m[0]['MaxDD'], Sharpe_ME=m[0]['Sharpe'])
        for a, b in periods:
            row[f'Sh{a[2:]}-{b[2:]}'] = np.mean([metrics(r, a, b)['Sharpe'] for r in by.values()])
        row['Sh_worstsub'] = min(row[f'Sh{a[2:]}-{b[2:]}'] for a, b in periods)
        rows.append(row)
    return pd.DataFrame(rows).set_index('cfg')

if __name__ == '__main__':
    NEW = [(1, 3, 6, 12), (3, 6, 12)]; OLD = [(1, 3, 6, 9), (3, 6, 12)]
    band = list(range(125, 226))
    cfgs = []
    for S in [1, 10, 20, 30, 40, 50, 60, 75, 100]:
        cfgs.append((f'S{S} 1/3/6/12+3/6/12 L125-225', S, band, NEW, 0.55))
        cfgs.append((f'S{S} 1/3/6/9+3/6/12 L125-225', S, band, OLD, 0.55))
    for S in [30, 50]:
        for lo in (100, 150):
            cfgs.append((f'S{S} 1/3/6/12+3/6/12 L{lo}-{lo+100}', S, list(range(lo, lo + 101)), NEW, 0.55))
    for tg in (0.40, 0.70):
        cfgs.append((f'S50 1/3/6/12+3/6/12 L125-225 VT{int(tg*100)}', 50, band, NEW, tg))
    for tilt in []:
        pass
    res = run(cfgs)
    pd.to_pickle(res, 'levgtaa_res.pkl')
    t = summarize(res)
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
    print(t.round(3).to_string())
    t.to_csv('levgtaa_indep.csv')
