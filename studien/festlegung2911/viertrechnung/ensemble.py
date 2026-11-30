"""Ensemble (Mittel ueber einen vorab plausiblen Parameterbereich) gegen Einzelwerte: Kennzahlen, Bootstrap, Handelsaufwand."""
import os, sys, numpy as np, pandas as pd
from ofit import perf, sharpe_cols
from choose import stationary_idx
H = os.path.dirname(os.path.abspath(__file__))
X = pd.read_pickle(os.path.join(H, 'px.pkl')); RF = X['^IRX'] / 100 / 252

def boot_diff(a, b, rfv, n=500, seed=1):
    rng = np.random.default_rng(seed); obs = sharpe_cols(np.c_[a, b], rfv); d = []
    for _ in range(n):
        ix = stationary_idx(len(rfv), 126, rng); s = sharpe_cols(np.c_[a[ix], b[ix]], rfv[ix]); d.append(s[0] - s[1])
    return obs[0] - obs[1], np.std(d)

def show(name, M, keys, members, singles, starts):
    K = {k: i for i, k in enumerate(keys)}
    for st in starts:
        Mx = M.loc[st:]; rfv = RF.reindex(Mx.index).ffill().fillna(0).values
        ens = Mx[[K[k] for k in members]].mean(1).values
        pe = perf(ens, rfv); print(f'\n{name} ab {st[:4]}: Ensemble aus {len(members)} Varianten: Sharpe {pe["Sharpe"]:.3f} Sortino {pe["Sortino"]:.3f} CAGR {pe["CAGR"]*100:.1f}% MaxDD {pe["MaxDD"]*100:.0f}% Calmar {pe["Calmar"]:.2f}')
        for lab, k in singles:
            s = Mx[K[k]].values; p = perf(s, rfv); d, se = boot_diff(ens, s, rfv)
            print(f'   {lab:14s} Sharpe {p["Sharpe"]:.3f} Sortino {p["Sortino"]:.3f} CAGR {p["CAGR"]*100:.1f}% MaxDD {p["MaxDD"]*100:.0f}% | Ensemble minus Einzelwert {d:+.3f} (SE {se:.3f}, z {d/se:+.1f})')
        sh = sharpe_cols(Mx[[K[k] for k in members]].values, rfv)
        print(f'   Einzelwerte im Bereich: Sharpe min {sh.min():.3f} | 10% {np.percentile(sh, 10):.3f} | Median {np.median(sh):.3f} | 90% {np.percentile(sh, 90):.3f} | max {sh.max():.3f}')

which = sys.argv[1]
if which == 'tips':
    import tips2 as T
    keys, M = pd.read_pickle(os.path.join(H, 'tips2_returns.pkl'))
    mem = [k for k in keys if 220 <= k[0] <= 300 and 140 <= k[1] <= 220 and k[0] % 10 == 0 and k[1] % 10 == 0]
    show('levTipsRegime', M, keys, mem, [('alt 280/220', (280, 220)), ('225/180', (225, 180)), ('neu 260/160', (260, 160))], ['1993-01-01', '2001-10-01'])
    # Handelsaufwand: Wechsel je Jahr, Einzelwert vs. Ensemble (Anteile in 1/n-Schritten)
    def states(S, Tt, L=200, cool=10):
        a = ((T.SPX > T.sma(T.SPX, S)) & (T.TIPS > T.sma(T.TIPS, Tt))).values; b = ((T.TIPS < T.sma(T.TIPS, Tt)) & (T.TLT > T.sma(T.TLT, L))).values
        ok = (T.sma(T.SPX, S).notna() & T.sma(T.TIPS, Tt).notna() & T.sma(T.TLT, L).notna()).values
        tg = np.where(a, 1, np.where(b, 2, 0)); st = np.zeros(len(T.days), int); cur = 0; bl = -1
        for i in range(len(T.days)):
            if ok[i] and tg[i] != cur and i > bl: cur = tg[i]; bl = i + cool
            st[i] = cur
        return pd.Series(st, index=T.days)
    S1 = states(260, 160).loc['2001-10':]
    E = pd.concat([states(*k) for k in mem], axis=1).loc['2001-10':]
    frac = pd.DataFrame({'Markt': (E == 1).mean(1), 'IEF': (E == 2).mean(1), 'Cash': (E == 0).mean(1)})
    yrs = len(S1) / 252
    print(f'\nHandelsaufwand 2001-2026: Einzelwert 260/160: {(S1.diff() != 0).sum() / yrs:.1f} Wechsel/Jahr, Umschlag {(S1.diff() != 0).sum() * 1.0 / yrs:.1f}x/Jahr')
    chg = (frac.diff().abs().sum(1) / 2)
    print(f'   Ensemble ({len(mem)} Varianten): Tage mit Aenderung {(chg > 1e-9).sum() / yrs:.0f}/Jahr, Umschlag {chg.sum() / yrs:.1f}x/Jahr')
    for step in (0.25, 1 / 3, 0.5):
        q = (frac / step).round() * step; q = q.div(q.sum(1), axis=0)
        c2 = q.diff().abs().sum(1) / 2
        print(f'   Ensemble gerundet auf {step:.0%}-Schritte: Tage mit Handel {(c2 > 1e-9).sum() / yrs:.0f}/Jahr, Umschlag {c2.sum() / yrs:.1f}x/Jahr')
    print('   Anteil Tage je Mischung (Ensemble):', {f'Markt {int(m*100)}%': round(v, 3) for m, v in (frac.Markt.round(1).value_counts(normalize=True).sort_index().items())})
elif which == '1x':
    res = pd.read_pickle(os.path.join(H, 'gtaa2_returns.pkl'))
    for db, st in [(1, '1996-07-01'), (2, '2013-01-01')]:
        keys, M = res[db]
        mem = [k for k in keys if 5 <= k[0] <= 20 and 150 <= k[1] <= 200]
        show(f'1xGTAA DB{db}', M, keys, mem, [('alt 8/150', (8, 150)), ('15/160', (15, 160)), ('neu 10/170', (10, 170))], [st])
elif which == 'lev':
    keys, M = pd.read_pickle(os.path.join(H, 'lev2_returns.pkl'))
    for tag in ('ohne', 'mit'):
        ks = [k for k in keys if k[0] == 'S' and k[2] == tag]
        mem = [k for k in ks if 30 <= k[1] <= 60]
        show(f'levGTAA {tag} BTC (Ensemble SMA kurz 30-60)', M, keys, mem, [('S40', ('S', 40, tag)), ('S50', ('S', 50, tag))], ['1988-01-01'])
