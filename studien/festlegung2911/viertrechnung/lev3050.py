"""levGTAA SMA kurz 30/35/40/45/50: Paarvergleiche gegen 40 (Leistung + Robustheit), zwei Rechenwege, mit/ohne Bitcoin."""
import os, sys, numpy as np, pandas as pd
from ofit import sharpe_cols, perf
from choose import stationary_idx
import levround as LR, lev2
H = os.path.dirname(os.path.abspath(__file__))
CAND = [30, 35, 40, 45, 50]; SS = LR.SS; B = list(range(125, 226)); NEW = [(1, 3, 6, 12), (3, 6, 12)]

def sh(x, r):
    e = x - r; return e.mean() / e.std(ddof=1) * np.sqrt(252)

def perf_duels(name, M, rv):
    """M: Spalten in Reihenfolge SS."""
    j40 = SS.index(40); rng = np.random.default_rng(71)
    idxs = [stationary_idx(len(rv), 126, rng) for _ in range(1000)]
    print(f'== {name}: Sharpe ' + ' | '.join(f'S{s} {sh(M[:, SS.index(s)], rv):.4f}' for s in CAND))
    n = len(rv); p16 = np.array_split(np.arange(n), 16); h = n // 2
    for s in CAND:
        if s == 40: continue
        a, b = M[:, SS.index(s)], M[:, j40]; d0 = sh(a, rv) - sh(b, rv)
        se = np.std([sh(a[ix], rv[ix]) - sh(b[ix], rv[ix]) for ix in idxs])
        w = sum(sh(a[p], rv[p]) > sh(b[p], rv[p]) for p in p16)
        o1, o2 = sh(a[:h], rv[:h]) - sh(b[:h], rv[:h]), sh(a[h:], rv[h:]) - sh(b[h:], rv[h:])
        pa, pb = perf(a, rv), perf(b, rv)
        print(f'   S{s} gegen S40: {d0:+.4f} (z {d0/se:+.2f}) | besser in {w}/16 Bloecken | Haelften {o1:+.4f}/{o2:+.4f} | MaxDD {pa["MaxDD"]*100:.1f} vs {pb["MaxDD"]*100:.1f} %')

if __name__ == '__main__':
    Mf, rf_ = LR.engine_fresh(); perf_duels('frische Rechnung, ohne Bitcoin', Mf, rf_)
    Mb = lev2.simulate([dict(S=S, Ls=B, rk=NEW, vt=0.55) for S in SS]).loc['1988-01-01':]
    perf_duels('frische Rechnung, mit Bitcoin', Mb.values, lev2.rf.reindex(Mb.index).values)
    Me, re_ = LR.engine_first(); perf_duels('erste Rechnung, ohne Bitcoin', Me, re_)
    # Robustheit: Anteil im Plateau (Glaettung +-10, Toleranz 0,01), beide Rechnungen ohne BTC gemittelt, gepaart
    S = np.array(SS, float)
    def sm(v): return np.array([v[np.abs(S - s) <= 10].mean() for s in S])
    rng = np.random.default_rng(72); I = []
    for _ in range(600):
        row = []
        for Mv, rv in [(Mf, rf_), (Me, re_)]:
            ix = stationary_idx(len(rv), 126, rng); v = sm(sharpe_cols(Mv[ix], rv[ix])); row.append(v >= v.max() - 0.01)
        I.append(np.mean(row, 0))
    I = np.array(I); j40 = SS.index(40)
    print('== Robustheit (Anteil der Ziehungen im Plateau, beide Rechnungen ohne Bitcoin): ' + ' | '.join(f'S{s} {I[:, SS.index(s)].mean():.0%}' for s in CAND))
    for s in CAND:
        if s == 40: continue
        d = I[:, SS.index(s)] - I[:, j40]; se = d.std(ddof=1) / np.sqrt(len(d))
        print(f'   S{s} gegen S40: {d.mean()*100:+.1f} Pp. (z {d.mean()/se:+.2f})')
