"""MR-Rebound, dritte unabhaengige Rechnung (frische Daten, neuer Code). Monatlich, 5 Entscheidungstage je Monat als Tranchen.
Regel je Korb (A: Nasdaq/EM/TLT, B: Nasdaq/India/TLT) und Variante: zwei schwaechste nach SMA_S/SMA_L-1, bestaetigt wenn
Rebound > 0 und Kurs > SMA_G; beide -> 1/3 + 2/3, eines -> max(Slot, 50 %), sonst Cash. Baender in 5er-Schritten."""
import os, numpy as np, pandas as pd
from lev2 import al, chain, rf, X, FEE, days, me_pos, OFFS
H = os.path.dirname(os.path.abspath(__file__))
A = ['NDX', 'EM', 'IN', 'TLT']
SIG = pd.DataFrame({'NDX': al(X['^NDX']), 'EM': chain(X['VEIEX'], X['EEM']), 'IN': al(X['^BSESN']), 'TLT': chain(X['VUSTX'], X['TLT'])})
INV = pd.DataFrame({'NDX': al(X['^NDX']), 'EM': chain(X['VEIEX'], X['EEM']), 'IN': al(X['^BSESN']), 'TLT': chain(X['VFITX'], X['IEF'])})
RL = 3 * INV.pct_change().values - 2 * rf.values[:, None] - FEE
V = SIG.values
_s = {}
def sma(n):
    if n not in _s:
        _s[n] = SIG.rolling(n, min_periods=n).mean().values
    return _s[n]

def target(rows, Ss, Ls, Rs, Gs, tilt=(1 / 3, 2 / 3)):
    W = np.zeros((len(rows), 4)); nvar = len(Ss) * len(Ls) * len(Rs) * len(Gs)
    conf = {(R, G): ((V[rows] / V[rows - R] - 1) > 0) & (V[rows] > sma(G)[rows]) for R in Rs for G in Gs}
    for b in ([0, 1, 3], [0, 2, 3]):
        for S in Ss:
            for L in Ls:
                x = sma(S)[rows][:, b] / sma(L)[rows][:, b] - 1
                o = np.argsort(np.where(np.isnan(x), np.inf, x), 1, kind='stable')
                i0, i1 = o[:, 0], o[:, 1]; ok = ~np.isnan(x).any(1)
                for c in conf.values():
                    cb = c[:, b]; c0 = cb[np.arange(len(rows)), i0] & ok; c1 = cb[np.arange(len(rows)), i1] & ok
                    w0 = np.where(c0 & c1, tilt[0], np.where(c0, max(tilt[0], .5), 0)); w1 = np.where(c0 & c1, tilt[1], np.where(c1, max(tilt[1], .5), 0))
                    for j in range(3):
                        W[:, b[j]] += 0.5 * (w0 * (i0 == j) + w1 * (i1 == j))
    return W / nvar

def simulate(cfgs, start='1999-06-01'):
    out = []
    for c in cfgs:
        tr = []
        for k in OFFS:
            rows = me_pos - k; rows = rows[days[rows] >= pd.Timestamp(start)]
            W = target(rows, *c); pos = dict(zip(rows, W))
            hold = np.zeros(4); cash = 1.0; ret = np.zeros(len(days)); pend = None
            for i in range(rows[0], len(days)):
                g = hold * (1 + np.nan_to_num(RL[i])); gc = cash * (1 + rf.values[i]); tot = g.sum() + gc
                ret[i] = tot - 1; hold = g / tot; cash = gc / tot
                if pend is not None:
                    turn = np.abs(pend - hold).sum() + abs((1 - pend.sum()) - cash)
                    ret[i] = (1 + ret[i]) * (1 - 0.001 * turn) - 1; hold = pend.copy(); cash = 1 - pend.sum(); pend = None
                if i in pos:
                    pend = pos[i]
            tr.append(ret)
        out.append(pd.Series(np.mean(tr, 0), index=days).loc['2000-01-01':])
    return pd.concat(out, axis=1)

if __name__ == '__main__':
    S0 = range(75, 130, 5); R0 = (42, 50, 56); G0 = (200,)
    cf = {}
    for lo in (150, 160, 170, 175, 180, 190, 200, 210, 220, 230):
        cf[('L', lo)] = (S0, range(lo, lo + 80, 5), R0, G0)
    for lo in (50, 60, 70, 75, 80, 90, 100):
        cf[('S', lo)] = (range(lo, lo + 55, 5), range(200, 280, 5), R0, G0)
    for R in [(21, 30, 42), (30, 42, 50), (42, 50, 56), (50, 56, 63), (63, 75, 84)]:
        cf[('R', R)] = (S0, range(200, 280, 5), R, G0)
    for G in [(100,), (150,), (200,), (250,), (100, 200, 250), (150, 200, 250)]:
        cf[('G', G)] = (S0, range(200, 280, 5), R0, G)
    keys = list(cf); M = simulate([cf[k] for k in keys]); M.columns = range(len(keys))
    pd.to_pickle((keys, M), os.path.join(H, 'mr2_returns.pkl')); print('fertig', len(keys))
