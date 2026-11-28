import sys, numpy as np, pandas as pd
from multiprocessing import Pool
DAYS = list(range(0, 20)) + [-1]
def met3(r):
    s = (1 + r).cumprod(); dd = (s / s.cummax() - 1).min(); th = np.array_split(r.values, 3)
    return dict(Sharpe=r.mean() / r.std() * np.sqrt(252), CAGR=s.iloc[-1] ** (252 / len(r)) - 1, MaxDD=dd, **{f"D{i+1}": x.mean() / x.std() * np.sqrt(252) for i, x in enumerate(th)})
def lev(a):
    import engine as E
    lab, kw = a; rets, dds = [], []
    for d in DAYS:
        s, _ = E.run(rankings={"a": (1, 3, 6, 12), "b": (3, 6, 12)}, K=50, Ls=range(125, 226), day=d, **kw); s = s[s.index >= "1987-09-01"]; rets.append(s.pct_change()); dds.append((s / s.cummax() - 1).min())
    r = pd.concat(rets, axis=1).dropna().mean(axis=1); return dict(Test="levGTAA " + lab, **met3(r), DD_tage=np.mean(dds))
def mr(a):
    import mrengine as ME
    lab, tilt = a; rets, dds = [], []
    for d in DAYS:
        s = ME.run(tilt=tilt, day=d); s = s[s.index >= "1995-07-01"]; rets.append(s.pct_change()); dds.append((s / s.cummax() - 1).min())
    r = pd.concat(rets, axis=1).dropna().mean(axis=1); return dict(Test="MR Tilt " + lab, **met3(r), DD_tage=np.mean(dds))
def one(a):
    import gtaa1x_real as X
    lab, w = a; out = []
    for c in (8, 10, 12):
        cfg = dict(X.CFG, S=15, L=160, lookbacks=(1, 3, 6, 12), cooldown_days=c, weights=list(w)); cfg.pop("prev", None)
        idx, allocs, cds, ind, _ = X.G.compute_series(X.CL, cfg, live=False)
        W = np.array([[al.get(k, 0.0) for k in X.COLS] for al in allocs]); W = np.vstack([np.zeros(len(X.COLS)), W[:-1]])
        first = idx.searchsorted(pd.Timestamp("2012-09-01")); wv = W[first].copy(); V = 1 - 0.001 * wv.sum(); eq = []
        for j in range(first, len(idx)):
            if j > first:
                g = 1 + X.RET[j] @ wv + (1 - wv.sum()) * X.RFV[j]; wv = wv * (1 + X.RET[j]) / g if g > 0 else wv; V *= g
                if not np.allclose(W[j], W[j - 1]): V *= 1 - 0.001 * np.abs(W[j] - wv).sum(); wv = W[j].copy()
            eq.append(V)
        out.append(pd.Series(eq, index=idx[first:]).pct_change().dropna())
    r = pd.concat(out, axis=1).mean(axis=1); return dict(Test="1xGTAA Gewichte " + lab + " (echte Assets, Ø Cooldown 8-12)", **met3(r), DD_tage=np.nan)
def _call(name, a): return globals()[name](a)
if __name__ == "__main__":
    jobs = [(lev, ("VT-Fenster 21/42/63", dict(windows=(21, 42, 63)))), (lev, ("VT-Fenster 42/63/84", dict(windows=(42, 63, 84)))), (lev, ("VT-Fenster 63/84/126", dict(windows=(63, 84, 126)))),
            (lev, ("Tilt 50/50", dict(tilt=(0.5, 0.5)))), (lev, ("Tilt 40/60", dict(tilt=(0.4, 0.6)))), (lev, ("Tilt 30/70", dict(tilt=(0.3, 0.7)))),
            (mr, ("1/2-1/2", (0.5, 0.5))), (mr, ("1/3-2/3", (1 / 3, 2 / 3))), (mr, ("1/4-3/4", (0.25, 0.75))),
            (one, ("50/50", (0.5, 0.5))), (one, ("40/60", (0.4, 0.6))), (one, ("30/70", (0.3, 0.7)))]

    with Pool(3, maxtasksperchild=1) as p: res = p.starmap(globals()["_call"], [(j[0].__name__, j[1]) for j in jobs], chunksize=1)
    print(pd.DataFrame(res).round(3).to_string(index=False))
