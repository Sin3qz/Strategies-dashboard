import os, numpy as np, pandas as pd
from lev2 import simulate, sharpe, rf, H
from choose import sharpe_cols, plateau, stationary_idx
NEW = [(1, 3, 6, 12), (3, 6, 12)]; OLD = [(1, 3, 6, 9), (3, 6, 12)]
BAND = list(range(125, 226))
SS = [10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90, 100]
cf = {}
for S in SS:
    cf[('S', S, 'ohne')] = dict(S=S, Ls=BAND, rk=NEW, vt=0.55, excl=('BTC',))
    cf[('S', S, 'mit')] = dict(S=S, Ls=BAND, rk=NEW, vt=0.55)
    cf[('S9', S, 'ohne')] = dict(S=S, Ls=BAND, rk=OLD, vt=0.55, excl=('BTC',))
for lo in (100, 112, 125, 137, 150):
    for S in (30, 40, 50):
        cf[('B', lo, S)] = dict(S=S, Ls=list(range(lo, lo + 101)), rk=NEW, vt=0.55, excl=('BTC',))
for v in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, None):
    cf[('VT', v, 'mit')] = dict(S=40, Ls=BAND, rk=NEW, vt=v)
    cf[('VT', v, 'ohne')] = dict(S=40, Ls=BAND, rk=NEW, vt=v, excl=('BTC',))
keys = list(cf)
M = simulate([cf[k] for k in keys]); M.columns = range(len(keys))
pd.to_pickle((keys, M), os.path.join(H, 'lev2_returns.pkl')); print('fertig', len(keys))
