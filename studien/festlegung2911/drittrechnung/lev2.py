"""levGTAA, dritte unabhaengige Rechnung (frische Daten, neuer Code).
Monatliche Entscheidung (5 Entscheidungstage je Monat: Monatsletzter und 4/8/12/16 Handelstage davor, als Tranchen gemittelt),
Handel zum Schluss des Folgetags, Gewichte laufen mit, 0,1 % Kosten je Umschlag, 3x = 3 r - 2 rf - 0,95 % p. a."""
import os, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__))
X = pd.read_pickle(os.path.join(H, 'px.pkl'))
boe = pd.read_csv(os.environ.get('GOLD_BOE_CSV', os.path.join(H, 'gold_daily_boe.csv')), parse_dates=['date']).set_index('date')['usd']
days = X['^GSPC'].loc['1985-10-01':'2026-11-27'].index

def al(s):
    s = s[~s.index.duplicated()].sort_index()
    return s.reindex(days.union(s.index)).ffill(limit=5).reindex(days)

def chain(*ser):
    r = pd.Series(np.nan, index=days)
    for s in ser:
        rs = al(s).pct_change(); st = s.index[0] + pd.Timedelta(days=5)
        r = r.where(~((r.index >= st) & rs.notna()), rs)
    return ((1 + r.fillna(0)).cumprod()).where(r.notna().cumsum() > 0)

rf = (al(X['^IRX']).ffill() / 100 / 252).fillna(0.03 / 252)
A = ['NDX', 'BTC', 'BOND', 'GOLD']
SIG = pd.DataFrame({'NDX': al(X['^NDX']), 'BTC': al(X['BTC-USD']), 'BOND': chain(X['VUSTX'], X['TLT']), 'GOLD': chain(boe, X['GC=F'])})
INV = pd.DataFrame({'NDX': al(X['^NDX']), 'BTC': al(X['BTC-USD']), 'BOND': chain(X['VFITX'], X['IEF']), 'GOLD': chain(boe, X['GC=F'])})
FEE = 0.0095 / 252
LEV = np.array([3, 1, 3, 3])
RI = INV.pct_change().values
RL = LEV * RI - (LEV - 1) * rf.values[:, None] - np.where(LEV > 1, FEE, 0)       # Tagesrenditen der Produkte
RL_cov = np.nan_to_num(RL)
_sma = {}
def sma(n):
    if n not in _sma:
        _sma[n] = SIG.rolling(n, min_periods=n).mean().values
    return _sma[n]
_mom = {}
def mom(months):
    if months not in _mom:
        _mom[months] = np.mean([SIG.pct_change(21 * m).values for m in months], 0)
    return _mom[months]

def target(rows, S, Ls, rk_sets, tilt=(0.4, 0.6), excl=()):
    """Zielgewichte (vor Vol-Target) an den Zeilen rows."""
    keep = np.array([a not in excl for a in A]); W = np.zeros((len(rows), 4))
    for months in rk_sets:
        M = mom(months)[rows].copy(); M[:, ~keep] = np.nan
        order = np.argsort(-np.nan_to_num(M, nan=-1e9), 1)
        smS = sma(S)[rows]
        for L in Ls:
            el = (M > 0) & (smS > sma(L)[rows])
            es = np.take_along_axis(el, order, 1); pl = np.cumsum(es, 1) * es; n = es.sum(1, keepdims=True)
            ws = np.where(pl == 1, np.where(n == 1, 0.5, tilt[0]), 0.0) + np.where(pl == 2, tilt[1], 0.0)
            w = np.zeros_like(ws); np.put_along_axis(w, order, ws, 1); W += w
    return W / (len(rk_sets) * len(Ls))

def vol_target(rows, W, target_vol=0.55, wins=(42, 63, 84)):
    f = np.zeros(len(rows))
    for k, i in enumerate(rows):
        fk = []
        for n in wins:
            pr = RL_cov[i - n + 1:i + 1] @ W[k]
            v = pr.std(ddof=1) * np.sqrt(252)
            fk.append(min(1.0, target_vol / v) if v > 0 else 1.0)
        f[k] = np.mean(fk)
    return W * f[:, None]

ME = pd.Series(days, index=days).groupby([days.year, days.month]).max().values
me_pos = days.get_indexer(ME)[:-1]
OFFS = (0, 4, 8, 12, 16)

def simulate(cfgs, start='1987-06-01'):
    """cfgs: Liste von dicts (S, Ls, rk, vt, excl). Rueckgabe DataFrame Tagesrenditen (Tranchenmittel) je cfg."""
    out = []
    for c in cfgs:
        tr = []
        for k in OFFS:
            rows = me_pos - k; rows = rows[days[rows] >= pd.Timestamp(start)]
            W = target(rows, c['S'], c['Ls'], c['rk'], excl=c.get('excl', ()))
            if c.get('vt') is not None:
                W = vol_target(rows, W, c['vt'])
            pos = dict(zip(rows, W)); hold = np.zeros(4); cash = 1.0; ret = np.zeros(len(days)); pend = None
            for i in range(rows[0], len(days)):
                g = hold * (1 + np.nan_to_num(RL[i])); gc = cash * (1 + rf.values[i]); tot = g.sum() + gc
                ret[i] = tot - 1; hold = g / tot; cash = gc / tot
                if pend is not None:
                    turn = np.abs(pend - hold).sum() + abs((1 - pend.sum()) - cash)
                    ret[i] = (1 + ret[i]) * (1 - 0.001 * turn / 2 * 2) - 1
                    hold = pend.copy(); cash = 1 - pend.sum(); pend = None
                if i in pos:
                    pend = pos[i]
            tr.append(ret)
        r = pd.Series(np.mean(tr, 0), index=days)
        out.append(r.loc['1988-01-01':])
    return pd.concat(out, axis=1)

def sharpe(r, a=None, b=None):
    x = r.loc[a:b]; ex = x - rf.reindex(x.index)
    return ex.mean() / ex.std() * np.sqrt(252)
