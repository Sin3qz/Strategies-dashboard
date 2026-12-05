"""1xGTAA – Validierung der finalen Regel (Stand 05.12.2026).

Regel: 7 Bausteine (Nasdaq, EM, EMU Value, UST 7-10, Gold, Rohstoffe, Geldmarkt-Huerde BIL), Momentum = Summe
1/3/6/12 M, Trend SMA10 > SMA160, Top-2 nach Momentum mit festen Slots 40/60 (Platz nur bei Trend & Mom > 0),
taeglich, 10 Tage Sperre, Handel Schluss Folgetag, 0,1 % Kosten; Signale USD, gehalten in EUR, Cash = XEON.

Unabhaengige Engine (nicht der Bot-Code). Datenketten aus ../eu50/basket.py."""
import os, sys, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); E = os.path.join(H, '..')
sys.path.insert(0, E); os.chdir(E)
import basket as B

def engine(sig, hold_r, S=10, L=160, lbs=(1, 3, 6, 12), cool=10, tilt=(0.4, 0.6), cost=0.001, delay=0,
           merge_mm=False, hcol=None, trend_mode='smax'):
    """-> (Tagesrenditen, Zielgewichte n x (k+1), Zahl der Wechsel, Umschlag je Jahr)"""
    P = sig.values; n, k = P.shape
    mom = sum(sig.pct_change(21 * m).values for m in lbs)
    smaL = sig.rolling(L, min_periods=L).mean().values
    smaS = P if S <= 1 else sig.rolling(S, min_periods=S).mean().values
    trend = smaS > smaL
    valid = ~np.isnan(mom).any(1) & ~np.isnan(smaL).any(1)
    r = np.nan_to_num(hold_r.values)
    hold = np.zeros(k + 1); hold[-1] = 1.0; tgt = hold.copy(); blocked = -1; queue = []
    out = np.zeros(n); T = np.zeros((n, k + 1)); nchg = 0; turn = 0.0
    for i in range(n):
        g = hold * (1 + r[i]); tot = g.sum(); out[i] = tot - 1; hold = g / tot
        if queue and queue[0][0] == i:
            _, w = queue.pop(0); tc = np.abs(w - hold).sum(); turn += tc
            out[i] = (1 + out[i]) * (1 - cost * tc) - 1; hold = w.copy()
        T[i] = tgt
        if not valid[i] or i <= blocked:
            continue
        order = np.argsort(-mom[i]); t = np.zeros(k + 1)
        for p, w in enumerate(tilt):
            a = order[p]
            if trend[i, a] and mom[i, a] > 0:
                t[a] += w
        t[-1] += 1 - t.sum()
        if merge_mm and hcol is not None:
            t[-1] += t[hcol]; t[hcol] = 0.0
        if np.abs(t - tgt).sum() > 1e-9:
            tgt = t; blocked = i + cool; queue.append((i + 1 + delay, t.copy())); nchg += 1; T[i] = tgt
    yrs = n / 252
    return pd.Series(out, index=sig.index), pd.DataFrame(T, index=sig.index, columns=list(hold_r.columns)), nchg / yrs, turn / yrs

def inputs(basket, start):
    em, eu = B.BASKETS[basket]
    names = ['NDX', em, eu, 'BOND', 'GOLD', 'COM']
    usd = pd.DataFrame({k: B.A[k] for k in names}).loc[start:]
    hr = usd.div(B.fx.loc[start:], axis=0).pct_change()
    sig = usd.copy(); sig['H'] = B.usdmm.loc[start:]
    hr['H'] = B.eur_r.loc[start:]; hr['CASH'] = B.eur_r.loc[start:]
    ok = sig.notna().all(1)
    return sig[ok], hr[ok], names

def stats(x, rf):
    x = x.dropna(); rf = rf.reindex(x.index).fillna(0); e = x - rf
    eq = (1 + x).cumprod(); yrs = len(x) / 252; dd = eq / eq.cummax() - 1
    cagr = eq.iloc[-1] ** (1 / yrs) - 1; yr = (1 + x).groupby(x.index.year).prod() - 1
    # laengste Unterwasser-Phase (Handelstage)
    uw = (dd < 0).astype(int); runs = uw.groupby((uw == 0).cumsum()).sum().max()
    return dict(CAGR=cagr, Vola=x.std() * np.sqrt(252), Sharpe=e.mean() / e.std() * np.sqrt(252),
                Sortino=e.mean() / np.sqrt((np.minimum(e, 0) ** 2).mean()) * np.sqrt(252), MaxDD=dd.min(),
                Calmar=cagr / -dd.min(), worst=yr.min(), worstY=int(yr.idxmin()), posY=(yr > 0).mean(), UW=runs / 252)

def fmt(n, s, extra=''):
    return (f'{n:44s} CAGR {s["CAGR"]*100:5.1f} % | Vola {s["Vola"]*100:4.1f} % | Sharpe {s["Sharpe"]:.2f} | Sortino {s["Sortino"]:.2f} | '
            f'MaxDD {s["MaxDD"]*100:6.1f} % | Calmar {s["Calmar"]:.2f} | schlechtestes Jahr {s["worst"]*100:6.1f} % ({s["worstY"]}) | '
            f'Jahre>0 {s["posY"]*100:3.0f} % | max. unter Wasser {s["UW"]:.1f} J{extra}')

def bench(hr_risk, names, start, ev):
    """EUR-Benchmarks, monatlich rebalanciert, ohne Kosten."""
    spx = B.lvl(B.X['^SP500TR']).loc[start:]; spx_r = (spx / B.fx.loc[start:]).pct_change()
    def mrebal(R, w):
        R = R.loc[ev:].fillna(0); out = []; h = np.array(w, float); m = None
        for d, row in R.iterrows():
            if m is not None and d.month != m:
                h = np.array(w, float)
            g = h * (1 + row.values); out.append(g.sum() / h.sum() - 1); h = g; m = d.month
        return pd.Series(out, index=R.index)
    ew = mrebal(hr_risk[names], [1 / 6] * 6)
    b6040 = mrebal(pd.concat([spx_r, hr_risk['BOND']], axis=1), [0.6, 0.4])
    return {'Gleichgewicht 6 Bausteine (B&H, mtl. rebal.)': ew, 'S&P 500 TR in EUR': spx_r.loc[ev:].fillna(0),
            '60/40 S&P 500 / UST 7-10 (EUR)': b6040}

def boot_pair(a, b, rf, nb=1000, seed=11):
    rng = np.random.default_rng(seed); n = len(a); M = np.c_[a, b]; out = []
    for _ in range(nb):
        ix = B.stationary_idx(n, 126, rng); out.append(B.sh(M[ix], rf[ix][:, None]))
    out = np.array(out); d = out[:, 0] - out[:, 1]; d0 = B.sh(M, rf[:, None]); d0 = d0[0] - d0[1]
    return d0, d0 / d.std(), (d <= 0).mean()

def boot_ci(x, rf, nb=1000, seed=5):
    rng = np.random.default_rng(seed); n = len(x); res = []
    for _ in range(nb):
        ix = B.stationary_idx(n, 126, rng); xs = pd.Series(x[ix]); eq = (1 + xs).cumprod()
        res.append((eq.iloc[-1] ** (252 / n) - 1, B.sh(x[ix], rf[ix]), (eq / eq.cummax() - 1).min()))
    return np.percentile(np.array(res), [5, 50, 95], axis=0)

WINS = {'1997-2026 (Proxy-Korb EM breit + EMU Value)': ('EM breit + EMU Value', '1996-01-02', '1997-01-02'),
        '11/2008-2026 (Bot-Korb EM Small + EMU Value)': ('Bot: EM Small + EMU Value', '2007-11-05', '2008-11-03')}
END = '2026-11-27'

if __name__ == '__main__':
    store = {}
    for w, (bk, st, ev) in WINS.items():
        print(f'\n################ {w} ################')
        sig, hr, names = inputs(bk, st); hcol = list(hr.columns).index('H')
        rf = B.eur_r.reindex(hr.index).fillna(0)
        r, T, nch, to = engine(sig, hr); r = r.loc[ev:END]; rfe = rf.loc[ev:END]
        store[w] = r
        # Nachbarschaft
        nb = pd.concat([engine(sig, hr, S, L)[0] for S, L in B.NB], axis=1).mean(1).loc[ev:END]
        print('-- 1) Finale Regel gegen Benchmarks (EUR, Sharpe gegen XEON/Euro-Geldmarkt) --')
        expo = 1 - T.loc[ev:END, ['H', 'CASH']].sum(1)
        print(fmt('1xGTAA final (SMA10/160)', stats(r, rfe), f' | {nch:.1f} Wechsel/J, Umschlag {to*100:.0f} %/J, investiert Ø {expo.mean()*100:.0f} %'))
        print(fmt('1xGTAA Nachbarschaft S8-12 x L150-170', stats(nb, rfe)))
        bm = bench(hr, names, st, ev)
        for n, x in bm.items():
            x = x.loc[:END]; s = stats(x, rfe)
            d0, z, p = boot_pair(r.values, x.reindex(r.index).fillna(0).values, rfe.values)
            print(fmt(n, s, f' | Sharpe-Diff 1xGTAA {d0:+.2f} (z {z:+.2f}, p {p:.3f})'))
        print(fmt('Euro-Geldmarkt (XEON-Kette)', stats(rfe, rfe * 0)))
        lo = boot_ci(r.values, rfe.values)
        print(f'   Bootstrap 90 %-Band (Block 126, 1000 Ziehungen): CAGR {lo[0,0]*100:.1f}–{lo[2,0]*100:.1f} % | Sharpe {lo[0,1]:.2f}–{lo[2,1]:.2f} | MaxDD {lo[0,2]*100:.0f} bis {lo[2,2]*100:.0f} %')
        # Teilperioden
        print('-- 2) Teilperioden (Sharpe / CAGR) --')
        ew = bm['Gleichgewicht 6 Bausteine (B&H, mtl. rebal.)']; sp = bm['S&P 500 TR in EUR']
        for a, b in [('1997', '2002'), ('2003', '2007'), ('2008', '2012'), ('2013', '2019'), ('2020', '2026')]:
            rr = r.loc[a:b]
            if len(rr) < 200: continue
            s1, s2, s3 = stats(rr, rfe), stats(ew.loc[a:b], rfe), stats(sp.loc[a:b], rfe)
            print(f'   {a}-{b}: 1xGTAA {s1["Sharpe"]:5.2f} / {s1["CAGR"]*100:5.1f} % / DD {s1["MaxDD"]*100:5.0f} % | '
                  f'EW6 {s2["Sharpe"]:5.2f} / {s2["CAGR"]*100:5.1f} % / DD {s2["MaxDD"]*100:5.0f} % | S&P {s3["Sharpe"]:5.2f} / {s3["CAGR"]*100:5.1f} % / DD {s3["MaxDD"]*100:5.0f} %')
        yr = pd.DataFrame({'1x': (1 + r).groupby(r.index.year).prod() - 1, 'EW6': (1 + ew).groupby(ew.index.year).prod() - 1,
                           'SP': (1 + sp).groupby(sp.index.year).prod() - 1})
        print('   Jahre: ' + ' '.join(f'{y}:{v["1x"]*100:+.0f}/{v["EW6"]*100:+.0f}/{v["SP"]*100:+.0f}' for y, v in yr.iterrows()))
        # Krisen
        print('-- 3) Krisen (Rendite im Fenster, 1xGTAA / EW6 / S&P) --')
        for n, a, b in [('Dotcom 2000-02', '2000-03-24', '2002-10-09'), ('Finanzkrise', '2007-10-09', '2009-03-09'),
                        ('Euro-Krise 2011', '2011-04-29', '2011-10-03'), ('Covid', '2020-02-19', '2020-03-23'),
                        ('2022 Zinswende', '2022-01-03', '2022-10-12'), ('Apr. 2025 Zoelle', '2025-02-19', '2025-04-08')]:
            if pd.Timestamp(a) < r.index[0]: continue
            f = lambda x: ((1 + x.loc[a:b]).prod() - 1) * 100
            print(f'   {n:18s} {f(r):+6.1f} % | {f(ew):+6.1f} % | {f(sp):+6.1f} %')
        # Robustheit
        print('-- 4) Robustheit (Punkt 10/160; Sharpe-Diff zur finalen Regel, z aus gepaartem Block-Bootstrap) --')
        V = {'Kosten 0,3 %': dict(cost=0.003), 'Kosten 0,5 %': dict(cost=0.005), 'Handel 1 Tag spaeter': dict(delay=1),
             'Handel 2 Tage spaeter': dict(delay=2), 'Cooldown 0': dict(cool=0), 'Cooldown 5': dict(cool=5),
             'Cooldown 15': dict(cool=15), 'Cooldown 20': dict(cool=20), 'Tilt 50/50': dict(tilt=(0.5, 0.5)),
             'Tilt 60/40 (umgekehrt)': dict(tilt=(0.6, 0.4)), 'Top-1 100 %': dict(tilt=(1.0,)),
             'Top-3 je 1/3': dict(tilt=(1 / 3, 1 / 3, 1 / 3)), 'Lookbacks 3/6/12': dict(lbs=(3, 6, 12)),
             'Lookbacks 1/3/6': dict(lbs=(1, 3, 6)), 'Lookback 12': dict(lbs=(12,)), 'Lookbacks 6/12': dict(lbs=(6, 12)),
             'Trend Kurs > SMA160': dict(S=1), 'Geldmarkt-Baustein = Cash (kein Scheinwechsel)': dict(merge_mm=True, hcol=hcol)}
        for n, kw in V.items():
            x, _, nc, tov = engine(sig, hr, **kw); x = x.loc[ev:END]; s = stats(x, rfe)
            d0, z, p = boot_pair(x.values, r.values, rfe.values)
            print(f'   {n:48s} Sharpe {s["Sharpe"]:.2f} ({d0:+.3f}, z {z:+.2f}) | CAGR {s["CAGR"]*100:5.1f} % | MaxDD {s["MaxDD"]*100:5.1f} % | {nc:4.1f} Wechsel/J')
        # Plateau
        print('-- 5) Plateau: Sharpe ueber S x L --')
        Ss, Ls = [1, 5, 8, 10, 12, 15, 20, 30], [100, 120, 140, 160, 180, 200, 250]
        G = pd.DataFrame(index=Ss, columns=Ls, dtype=float)
        for S in Ss:
            for L in Ls:
                G.loc[S, L] = stats(engine(sig, hr, S, L)[0].loc[ev:END], rfe)['Sharpe']
        print(G.round(2).to_string())
        print(f'   Median {np.nanmedian(G.values):.2f}, Min {np.nanmin(G.values):.2f}, Max {np.nanmax(G.values):.2f}; 10/160 = {G.loc[10,160]:.2f}')
    pd.to_pickle(store, os.path.join(H, 'final_returns.pkl'))
