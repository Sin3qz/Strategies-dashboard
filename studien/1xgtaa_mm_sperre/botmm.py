"""1xGTAA mit dem Bot-Code: Sperre bei reinem Geldmarkt<->Cash-Wechsel (heute) vs. Baustein = Cash (merge)."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.environ.get('BOT_DIR', '../../../1xgtaa-signalbot'))   # Bot-Repo (Code unveraendert benutzt)
from strategies import gtaa_botcore as G
from strategies.constants import CFG
L = os.environ.get('DATA_DIR', 'lang') + '/'   # raw.pkl (Yahoo), gold_daily_boe.csv, FRED DEXUSEU/EXGEUS/IR3TIB01*.csv – nicht im Repo
raw = pd.read_pickle(L + 'raw.pkl')
def ser(k):
    s = raw[k]; s = s.iloc[:, 0] if hasattr(s, 'columns') else s
    s = s.dropna(); s.index = pd.to_datetime(s.index).tz_localize(None).normalize(); return s[~s.index.duplicated()]
def chain(old, new):
    old, new = ser(old) if isinstance(old, str) else old, ser(new)
    j = new.index[0]; o = old.loc[:j]
    return pd.concat([o.iloc[:-1] * new.iloc[0] / o.iloc[-1], new]) if o.index[-1] == j else pd.concat([o * new.iloc[0] / o.iloc[-1], new])
boe = pd.read_csv(L + 'gold_daily_boe.csv', parse_dates=['date']).set_index('date')['usd'].dropna()
irx = ser('^IRX'); bill = (1 + irx.shift(1).fillna(irx.iloc[0]) / 100 / 252).cumprod()
px = pd.DataFrame({'NASDAQ100': chain('^NDX', 'QQQ'), 'EM': chain('VEIEX', 'EEM'), 'EMU': chain('VEURX', 'EZU'),
                   'BONDS_7_10': chain('VFITX', 'IEF'), 'GOLD': chain(chain(boe, 'GC=F'), 'GLD'),
                   'COMMODITIES': chain('^SPGSCI', 'DBC'), 'CASH_USD': chain(bill, 'BIL')})
grid = ser('^NDX').loc['1996-01-02':'2026-12-14'].index
px = px.reindex(grid).ffill().dropna()
# EUR-Bewertung: FX taeglich (DEXUSEU ab 1999, davor DM), EUR-Geldmarkt monatlich -0,1 % p. a.
fx = pd.read_csv(L + 'DEXUSEU.csv', parse_dates=['observation_date']).set_index('observation_date').iloc[:, 0]
dm = pd.read_csv(L + 'EXGEUS.csv', parse_dates=['observation_date']).set_index('observation_date').iloc[:, 0]
fx = pd.to_numeric(fx, errors='coerce').dropna(); fx = pd.concat([(1.95583 / dm).loc[:fx.index[0] - pd.Timedelta(days=1)], fx])
fx = fx.reindex(fx.index.union(grid)).interpolate('time').reindex(grid).ffill().bfill()
ez = pd.read_csv(L + 'IR3TIB01EZM156N.csv', parse_dates=['observation_date']).set_index('observation_date').iloc[:, 0]
de = pd.read_csv(L + 'IR3TIB01DEM156N.csv', parse_dates=['observation_date']).set_index('observation_date').iloc[:, 0]
eur = pd.concat([de.loc[:ez.index[0] - pd.Timedelta(days=1)], ez]).reindex(grid, method='ffill').ffill()
eur_r = (eur - 0.1) / 100 / 252
hr = (px.div(fx, axis=0)).pct_change()
hr['CASH_USD'] = eur_r; cash_r = eur_r          # Baustein wie Cash in XEON gehalten
ASSETS = list(px.columns)

def run(S=10, Lg=160, merge=False, cost=0.001, delay=0, cool=10):
    cfg = dict(CFG); cfg.pop('prev', None); cfg.update(S=S, L=Lg, cooldown_days=cool)
    orig = G._sig
    if merge:
        G._sig = lambda a: orig({k: v for k, v in a.items() if k != 'CASH_USD'})
    try:
        idx, allocs, cds, ind, _ = G.compute_series(px, cfg)
    finally:
        G._sig = orig
    W = pd.DataFrame(allocs, index=idx).reindex(columns=ASSETS).fillna(0.0)
    if merge:                                     # Merge darf nur die Erkennung aendern, nicht die gehaltenen Gewichte
        pass
    Wh = W.shift(1 + delay).fillna(0.0)          # Entscheidung Schluss i -> Handel Schluss i+1 -> Rendite ab i+2
    risk = [a for a in ASSETS if a != 'CASH_USD']
    ret = (Wh[risk] * hr[risk]).sum(1) + (1 - Wh[risk].sum(1)) * cash_r       # Baustein + Cash = XEON
    ch = Wh.shift(-1).fillna(Wh.iloc[-1]) - Wh   # Gewichtsaenderung am Handelstag (vereinfacht ohne Drift)
    tw = ch[risk].abs().sum(1) + (ch[risk].sum(1)).abs()  # XEON als ein Produkt
    ret = ret - cost * tw.shift(1).fillna(0)
    sigs = [G._sig(a) for a in allocs]; rk = [G._sig({k: v for k, v in a.items() if k != 'CASH_USD'}) for a in allocs]
    chg = np.array([i > 0 and sigs[i] != sigs[i - 1] for i in range(len(sigs))])
    real = np.array([i > 0 and rk[i] != rk[i - 1] for i in range(len(rk))])
    return ret.loc['1997-01-02':], pd.Series(chg, idx), pd.Series(real, idx), W

def stats(x):
    rf = eur_r.reindex(x.index); e = x - rf; eq = (1 + x).cumprod(); y = len(x) / 252
    return dict(CAGR=eq.iloc[-1] ** (1 / y) - 1, Sharpe=e.mean() / e.std() * np.sqrt(252), MaxDD=(eq / eq.cummax() - 1).min())
def sh(M, rf):
    e = M - rf; return e.mean(0) / e.std(0) * np.sqrt(252)
def stat_idx(n, b, rng):
    ix = np.empty(n, int); i = rng.integers(n)
    for t in range(n):
        if t == 0 or rng.random() < 1 / b: i = rng.integers(n)
        else: i = (i + 1) % n
        ix[t] = i
    return ix
def boot(a, b, rf, nb=1000, seed=11):
    rng = np.random.default_rng(seed); M = np.c_[a, b]; d = []
    for _ in range(nb):
        ix = stat_idx(len(a), 126, rng); s = sh(M[ix], rf[ix][:, None]); d.append(s[0] - s[1])
    d0 = sh(M, rf[:, None]); d0 = d0[0] - d0[1]; return d0, d0 / np.std(d), np.mean(np.array(d) <= 0)

if __name__ == '__main__':
    NB = [(S, Lg) for S in (8, 10, 12) for Lg in (150, 160, 170)]
    base = {}; mrg = {}
    for S, Lg in NB:
        base[(S, Lg)] = run(S, Lg); mrg[(S, Lg)] = run(S, Lg, merge=True)
    a, ca, ra, Wa = base[(10, 160)]; b, cb, rb, Wb = mrg[(10, 160)]
    yrs = len(ca.loc['1997':]) / 252
    print(f'Punkt 10/160 ab 1997: Wechsel/J heute {ca.loc["1997":].sum()/yrs:.2f}, davon nur Geldmarkt<->Cash {(ca & ~ra).loc["1997":].sum()/yrs:.2f} '
          f'(insgesamt {(ca & ~ra).loc["1997":].sum()} Mal) | mit Merge {cb.loc["1997":].sum()/yrs:.2f}')
    ph = (ca & ~ra); print('  Schein-Wechsel (Datum):', ', '.join(d.strftime('%m/%Y') for d in ph[ph].index))
    diff = (Wa.drop(columns='CASH_USD') - Wb.drop(columns='CASH_USD')).abs().sum(1) > 1e-9
    print(f'  Tage mit anderer Risiko-Allokation (heute vs. Merge): {diff.loc["1997":].sum()} von {len(diff.loc["1997":])} '
          f'({diff.loc["1997":].mean()*100:.1f} %)')
    for nm, st in (('1997-2026', '1997-01-02'), ('2008-2026', '2008-11-03'), ('2014-2026', '2014-12-18')):
        A = pd.concat([base[k][0] for k in NB], axis=1).mean(1).loc[st:]; Bm = pd.concat([mrg[k][0] for k in NB], axis=1).mean(1).loc[st:]
        sa, sb = stats(A), stats(Bm); pa, pb = stats(a.loc[st:]), stats(b.loc[st:])
        rf = eur_r.reindex(A.index).values
        d0, z, p = boot(Bm.values, A.values, rf); d1, z1, _ = boot(b.loc[st:].values, a.loc[st:].values, rf)
        print(f'{nm}: Nachbarschaft Sharpe heute {sa["Sharpe"]:.3f} | Merge {sb["Sharpe"]:.3f} | Diff {d0:+.3f} (z {z:+.2f}) || '
              f'Punkt 10/160 heute {pa["Sharpe"]:.3f} CAGR {pa["CAGR"]*100:.2f} % MaxDD {pa["MaxDD"]*100:.1f} % | Merge {pb["Sharpe"]:.3f} '
              f'CAGR {pb["CAGR"]*100:.2f} % MaxDD {pb["MaxDD"]*100:.1f} % | Diff {d1:+.3f} (z {z1:+.2f})')
    for lab, kw in (('Kosten 0,05 %', dict(cost=0.0005)), ('Kosten 0,2 %', dict(cost=0.002)), ('Handel 1 Tag später', dict(delay=1))):
        x = run(**kw)[0]; y = run(merge=True, **kw)[0]
        print(f'  Punkt, {lab}: Sharpe heute {stats(x)["Sharpe"]:.3f} | Merge {stats(y)["Sharpe"]:.3f}')
    yr = pd.DataFrame({'heute': (1 + a).groupby(a.index.year).prod() - 1, 'merge': (1 + b).groupby(b.index.year).prod() - 1})
    yr['diff_pp'] = (yr["merge"] - yr["heute"]) * 100; print(yr[yr.diff_pp.abs() > 0.005].round(4).to_string())
