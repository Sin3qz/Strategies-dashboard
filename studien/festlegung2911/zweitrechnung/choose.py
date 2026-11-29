"""Vorab festgelegte Auswahlregel + Block-Bootstrap der Plateau-Mitte (fuer beide Strategien)."""
import numpy as np, pandas as pd

def sharpe_cols(M, rfv):
    ex = M - rfv[:, None]
    return ex.mean(0) / ex.std(0, ddof=1) * np.sqrt(252)

def smooth(sh, grid, d1, d2, step1=None):
    """sh: dict (a,b) -> Wert. Glaettung: |a-a'|<=d1 (oder +-step1 Rasterschritte), |b-b'|<=d2."""
    A = sorted({k[0] for k in grid}); out = {}
    for (a, b) in grid:
        if step1 is not None:
            i = A.index(a); As = set(A[max(0, i - step1):i + step1 + 1])
            nb = [k for k in grid if k[0] in As and abs(k[1] - b) <= d2]
        else:
            nb = [k for k in grid if abs(k[0] - a) <= d1 and abs(k[1] - b) <= d2]
        out[(a, b)] = np.mean([sh[k] for k in nb])
    return out

def plateau(sm, tol=0.01, cand=None):
    keys = [k for k in sm if cand is None or cand(k)]
    best = max(sm[k] for k in keys)
    pl = [k for k in keys if sm[k] >= best - tol]
    return pl, (np.mean([k[0] for k in pl]), np.mean([k[1] for k in pl]))

def stationary_idx(n, mean_block, rng):
    idx = np.empty(n, int); i = 0
    while i < n:
        s = rng.integers(0, n); L = rng.geometric(1 / mean_block)
        take = min(L, n - i); idx[i:i + take] = (s + np.arange(take)) % n; i += take
    return idx
