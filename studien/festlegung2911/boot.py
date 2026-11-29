"""Gepaarter Block-Bootstrap (Bloecke 63 Tage) der Sharpe-Differenz zweier Tranchen-Portfolios (Mittel der 21 Entscheidungstage)."""
import numpy as np, pandas as pd

def tranche(by):
    return pd.concat(by.values(), axis=1).mean(1).dropna()

def sharpe(x):
    return x.mean() / x.std() * np.sqrt(252)

def boot(a, b, n=2000, block=63, seed=1):
    d = pd.concat([a, b], axis=1).dropna().values
    T = len(d); nb = T // block; rng = np.random.default_rng(seed); diffs = []
    for _ in range(n):
        st = rng.integers(0, T - block, nb)
        ix = (st[:, None] + np.arange(block)).ravel()
        x = d[ix]
        diffs.append(sharpe(pd.Series(x[:, 0])) - sharpe(pd.Series(x[:, 1])))
    diffs = np.array(diffs)
    obs = sharpe(pd.Series(d[:, 0])) - sharpe(pd.Series(d[:, 1]))
    return obs, diffs.std(), (diffs <= 0).mean()
