"""Kennzahlen und Bootstrap fuer den Vergleich Signal TLT vs. Signal IEF (Tagesrenditen, Handelstage)."""
import numpy as np, pandas as pd


def full(r, rf, state=None, bond_code=None):
    r = r.dropna(); rf = rf.reindex(r.index).fillna(0)
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    ex = r - rf
    vol = r.std() * np.sqrt(252)
    sharpe = ex.mean() / ex.std() * np.sqrt(252)
    dn = np.sqrt((np.minimum(ex, 0) ** 2).mean()) * np.sqrt(252)
    sortino = ex.mean() * 252 / dn
    dd = eq / eq.cummax() - 1
    maxdd = dd.min()
    ulcer = np.sqrt((dd ** 2).mean())
    # laengste Unterwasser-Phase (Handelstage bis neues Hoch)
    under = (dd < 0).astype(int).values; best = cur = 0
    for u in under:
        cur = cur + 1 if u else 0; best = max(best, cur)
    y = (1 + r).groupby(r.index.year).prod() - 1
    y = y[[(r.index.year == yy).sum() > 200 for yy in y.index]]          # nur volle Jahre
    m = (1 + r).groupby([r.index.year, r.index.month]).prod() - 1
    out = dict(CAGR=cagr, Vola=vol, Sharpe=sharpe, Sortino=sortino, MaxDD=maxdd, Calmar=cagr / abs(maxdd),
               Ulcer=ulcer, UPI=(cagr - rf.mean() * 252) / ulcer, LongestDD_J=best / 252,
               WorstYear=y.min(), BestYear=y.max(), PosYears=(y > 0).mean(), WorstMonth=m.min(), PosMonths=(m > 0).mean(),
               Skew=r.skew(), VaR95_d=np.percentile(r, 5), Multiple=eq.iloc[-1])
    if state is not None:
        st = state.reindex(r.index)
        out['AnteilAnleihe'] = (st == bond_code).mean()
        out['WechselProJahr'] = (st.diff().fillna(0) != 0).sum() / yrs
    return out


def boot(ra, rb, rf, n=2000, block=63, seed=7):
    """Stationaerer Block-Bootstrap (gleiche Ziehung fuer beide Reihen): Anteil, in dem B besser ist als A,
    fuer Sharpe, CAGR, MaxDD; plus Mittel und 90-%-Band der Differenz B - A."""
    d = pd.concat([ra, rb, rf], axis=1).dropna(); A, B, F = d.iloc[:, 0].values, d.iloc[:, 1].values, d.iloc[:, 2].values
    N = len(d); rng = np.random.default_rng(seed); p = 1 / block
    res = {k: [] for k in ('Sharpe', 'CAGR', 'MaxDD')}
    for _ in range(n):
        new = rng.random(N) < p; new[0] = True
        bid = np.cumsum(new) - 1; bstart_t = np.flatnonzero(new)
        off = np.arange(N) - bstart_t[bid]
        idx = (rng.integers(0, N, len(bstart_t))[bid] + off) % N
        a, b, f = A[idx], B[idx], F[idx]
        def sh(x): e = x - f; return e.mean() / e.std() * np.sqrt(252)
        def cg(x): return np.prod(1 + x) ** (252 / N) - 1
        def md(x): q = np.cumprod(1 + x); return (q / np.maximum.accumulate(q) - 1).min()
        res['Sharpe'].append(sh(b) - sh(a)); res['CAGR'].append(cg(b) - cg(a)); res['MaxDD'].append(md(b) - md(a))
    return {k: dict(P_B_besser=float(np.mean(np.array(v) > 0)), mittel=float(np.mean(v)),
                    lo=float(np.percentile(v, 5)), hi=float(np.percentile(v, 95))) for k, v in res.items()}
