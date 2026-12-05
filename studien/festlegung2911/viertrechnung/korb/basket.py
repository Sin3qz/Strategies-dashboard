"""1xGTAA: Korb-Varianten (EU50 statt EMU Value, EM breit statt EM Small Caps) in langer Historie und die drei
Fragen der Geldmarkt-Studie (Cash-Produkt, Huerde, Signalwaehrung).

Regel wie Bot: Momentum = Summe der 1/3/6/12-Monatsrenditen (21 Handelstage je Monat), Trend SMA_S > SMA_L,
Top-2 nach Momentum (alle Bausteine inkl. Huerde), Platz 1 = 40 %, Platz 2 = 60 %, Platz nur besetzt bei Trend und
Momentum > 0, sonst Cash; taeglich, 10 Tage Sperre nach jedem Wechsel, Handel zum Schluss des Folgetags, 0,1 % Kosten.
Gerechnet in EUR (Euro-Anleger), Sharpe gegen den EUR-Geldmarkt. Parameter: Mittel der Tagesrenditen ueber die
Nachbarschaft S 8/10/12 x L 150/160/170 (und Punkt 10/160).

Datenketten (USD, Gesamtrendite soweit verfuegbar):
  NDX   ^NDX -> QQQ (03/1999)          EMb  VEIEX -> EEM (04/2003)        EMs  DGS (10/2007) -> EEMS (08/2011)
  EU50  FEZ (10/2002)                  VAL  Fama-French Europe BIG HiBM (Value-Grosswerte Europa, USD) -> AW1T (08/2022)
  EMU   VEURX -> EZU (07/2000) -> AW1T (08/2022)  (so rechnet die Langhistorie des Bots: breiter EMU-Index)
  BOND  VFITX -> IEF   GOLD  BoE -> GC=F -> GLD   COM  ^SPGSCI -> DBC   USD-MM  T-Bill (^IRX) -> BIL (05/2007)
  EUR-MM  Euro-Tagesgeld (FRED IRSTCI01EZM156N, monatlich) -0,1 % p. a. -> XEON (01/2008)
  EURUSD  FRED DEXUSEU (1999) , davor DM/USD monatlich (EXGEUS) / 1,95583, taeglich interpoliert"""
import os, sys, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); F = os.path.join(H, '..', 'fresh')
sys.path.insert(0, F)
from choose import stationary_idx

X = pd.read_pickle(os.path.join(F, 'px.pkl')); Y = pd.read_pickle(os.path.join(H, 'extra.pkl'))
boe = pd.read_csv(os.path.join(F, '..', 'lang', 'gold_daily_boe.csv'), parse_dates=['date']).set_index('date')['usd']
days = X['^GSPC'].loc['1994-01-01':'2026-11-30'].index

def ff_daily(fn, col):
    rows = []
    with open(os.path.join(H, 'ff', fn)) as f:
        hdr = None
        for line in f:
            p = [x.strip() for x in line.split(',')]
            if hdr is None and len(p) > 3 and p[0] == '' and 'HiBM' in line:
                hdr = p; continue
            if hdr is not None:
                if len(p) != len(hdr) or not p[0].isdigit() or len(p[0]) != 8:
                    break
                rows.append((pd.Timestamp(p[0]), float(p[hdr.index(col)])))
    s = pd.Series(dict(rows)) / 100
    return (1 + s).cumprod()

def lvl(*parts, start=None):
    """Kette aus Kursreihen (Renditen der jeweils juengsten verfuegbaren Reihe) auf dem NYSE-Gitter."""
    r = pd.Series(np.nan, index=days)
    for s in parts:
        s = s[~s.index.duplicated()].sort_index()
        rs = s.reindex(days.union(s.index)).ffill(limit=5).reindex(days).pct_change()
        st = s.index[0] + pd.Timedelta(days=5)
        r = r.where(~((r.index >= st) & rs.notna()), rs)
    if start is not None:
        r[r.index < pd.Timestamp(start)] = np.nan
    out = (1 + r.fillna(0)).cumprod()
    return out.where(r.notna().cumsum() > 0)

# Wechselkurs (USD je EUR)
fd = pd.read_csv(os.path.join(H, 'DEXUSEU.csv'), parse_dates=['observation_date']).set_index('observation_date').iloc[:, 0]
fd = pd.to_numeric(fd, errors='coerce').dropna()
dm = pd.read_csv(os.path.join(H, 'EXGEUS.csv'), parse_dates=['observation_date']).set_index('observation_date').iloc[:, 0]
pre = (1.95583 / dm).loc[:'1998-12-31']
pre.index = pre.index + pd.Timedelta(days=14)                    # Monatsmittel in die Monatsmitte
fx = pd.concat([pre, fd]).sort_index()
fx = fx.reindex(days.union(fx.index)).interpolate().reindex(days).ffill()
yfx = X['EURUSD=X']; fx = fx.where(~fx.index.isin(yfx.index[yfx.index >= '2026-11-20']), yfx.reindex(fx.index))
# Geldmarkt
irx = (X['^IRX'] / 100 / 252).reindex(days).ffill()
tbill = (1 + irx.fillna(0)).cumprod()
usdmm = lvl(tbill, X['BIL'])                                    # USD-Geldmarkt in USD
ez = pd.read_csv(os.path.join(H, 'EZRATE.csv'), parse_dates=['observation_date']).set_index('observation_date').iloc[:, 0]
ez = (pd.to_numeric(ez, errors='coerce') / 100 - 0.001).reindex(days.union(ez.index)).ffill().reindex(days)
eurmm = lvl((1 + (ez / 252).fillna(0)).cumprod(), Y['XEON.DE'])  # EUR-Geldmarkt in EUR

aw_usd = (X['AW1T.DE'] * X['EURUSD=X'].reindex(X['AW1T.DE'].index).ffill()).dropna()
ffv = ff_daily('Europe_6_Portfolios_ME_BE-ME_Daily.csv', 'BIG HiBM')
A = {   # Risiko-Bausteine in USD
    'NDX': lvl(X['^NDX'], X['QQQ']), 'EMb': lvl(X['VEIEX'], X['EEM']), 'EMs': lvl(Y['DGS'], X['EEMS']),
    'EU50': lvl(Y['FEZ']), 'VAL': lvl(ffv, aw_usd), 'EMU': lvl(X['VEURX'], X['EZU'], aw_usd),
    'BOND': lvl(X['VFITX'], X['IEF']), 'GOLD': lvl(boe, X['GC=F'], X['GLD']), 'COM': lvl(X['^SPGSCI'], X['DBC']),
}
BASKETS = {'Bot: EM Small + EMU Value': ('EMs', 'VAL'), 'EM breit + EMU Value': ('EMb', 'VAL'),
           'EM Small + EU50': ('EMs', 'EU50'), 'EM breit + EU50': ('EMb', 'EU50'),
           'EM breit + EMU breit (Langhistorie Bot)': ('EMb', 'EMU')}

def engine(sig, hold_r, S, L, lbs=(1, 3, 6, 12), cool=10, tilt=(0.4, 0.6)):
    """sig: Signal-Kurse (n x k); hold_r: Tagesrenditen der Halte-Positionen (n x (k+1)), letzte Spalte = Cash fuer
    leere Plaetze. -> Tagesrenditen der Strategie."""
    P = sig.values; n, k = P.shape
    mom = sum(sig.pct_change(21 * m).values for m in lbs)
    trend = sig.rolling(S, min_periods=S).mean().values > sig.rolling(L, min_periods=L).mean().values
    valid = ~np.isnan(mom).any(1) & ~np.isnan(sig.rolling(L, min_periods=L).mean().values).any(1)
    r = np.nan_to_num(hold_r.values)
    hold = np.zeros(k + 1); hold[-1] = 1.0; tgt = hold.copy(); blocked = -1; pending = None; out = np.zeros(n)
    for i in range(n):
        g = hold * (1 + r[i]); tot = g.sum(); out[i] = tot - 1; hold = g / tot
        if pending is not None:
            out[i] = (1 + out[i]) * (1 - 0.001 * np.abs(pending - hold).sum()) - 1
            hold = pending; pending = None
        if not valid[i] or i <= blocked:
            continue
        order = np.argsort(-mom[i]); t = np.zeros(k + 1)
        for p, w in enumerate(tilt):
            a = order[p]
            if trend[i, a] and mom[i, a] > 0:
                t[a] += w
        t[-1] += 1 - t.sum()
        if np.abs(t - tgt).sum() > 1e-9:
            tgt = t; blocked = i + cool; pending = t.copy()
    return pd.Series(out, index=sig.index)

NB = [(S, L) for S in (8, 10, 12) for L in (150, 160, 170)]
eur_r = eurmm.pct_change()                                      # XEON (EUR)
usdmm_eur_r = (usdmm / fx).pct_change()                          # USD-Geldmarkt in EUR

def variant(basket, v, start):
    em, eu = BASKETS[basket]
    names = ['NDX', em, eu, 'BOND', 'GOLD', 'COM']
    usd = pd.DataFrame({k: A[k] for k in names}).loc[start:]
    riskr_eur = (usd.div(fx.loc[start:], axis=0)).pct_change()
    cur, hurdle, mm_slot, mm_empty = v
    sig = usd.copy() if cur == 'USD' else usd.div(fx.loc[start:], axis=0)
    if hurdle == 'BIL':
        sig['H'] = usdmm.loc[start:] if cur == 'USD' else (usdmm / fx).loc[start:]
    elif hurdle == 'EURMM':
        sig['H'] = (eurmm * fx).loc[start:] if cur == 'USD' else eurmm.loc[start:]
    hr = riskr_eur.copy()
    pick = {'XEON': eur_r, 'USDMM': usdmm_eur_r}
    if hurdle:
        hr['H'] = pick[mm_slot].loc[start:]
    hr['CASH'] = pick[mm_empty].loc[start:]
    ok = sig.notna().all(1)
    sig, hr = sig[ok], hr[ok]
    return pd.concat([engine(sig, hr, S, L) for S, L in NB], axis=1).mean(1), engine(sig, hr, 10, 160)

V = {'A USD-Signale, Huerde BIL, gehalten XEON (Vorschlag)': ('USD', 'BIL', 'XEON', 'XEON'),
     'B USD-Signale, Huerde BIL, gehalten USD-MM (Bot heute)': ('USD', 'BIL', 'USDMM', 'USDMM'),
     'C USD-Signale, Huerde BIL, Baustein USD-MM, leer XEON': ('USD', 'BIL', 'USDMM', 'XEON'),
     'D USD-Signale, ohne Huerde, leer XEON': ('USD', None, None, 'XEON'),
     'E USD-Signale, Huerde EUR-Geldmarkt (in USD), XEON': ('USD', 'EURMM', 'XEON', 'XEON'),
     'F EUR-Signale, Huerde EUR-Geldmarkt, XEON': ('EUR', 'EURMM', 'XEON', 'XEON'),
     'G EUR-Signale, Huerde BIL (in EUR), XEON': ('EUR', 'BIL', 'XEON', 'XEON'),
     'H EUR-Signale, ohne Huerde, XEON': ('EUR', None, None, 'XEON')}

def stats(x, rf):
    x, rf = x.dropna(), rf.reindex(x.dropna().index).fillna(0)
    e = x - rf; eq = (1 + x).cumprod(); yrs = len(x) / 252
    dn = e[e < 0]
    return dict(CAGR=eq.iloc[-1] ** (1 / yrs) - 1, Vola=x.std() * np.sqrt(252), Sharpe=e.mean() / e.std() * np.sqrt(252),
                Sortino=e.mean() / np.sqrt((np.minimum(e, 0) ** 2).mean()) * np.sqrt(252), MaxDD=(eq / eq.cummax() - 1).min())

def sh(a, rf):
    e = a - rf; return e.mean(0) / e.std(0) * np.sqrt(252)

WIN = {'sehr lang (ab 1997)': ('1996-01-02', '1997-01-02', ['EM breit + EMU Value', 'EM breit + EMU breit (Langhistorie Bot)']),
       'lang (ab 11/2003)': ('2002-10-25', '2003-11-03', ['EM breit + EMU Value', 'EM breit + EU50', 'EM breit + EMU breit (Langhistorie Bot)']),
       'alle vier (ab 11/2008)': ('2007-11-05', '2008-11-03', list(BASKETS))}

if __name__ == '__main__':
    res = {}
    for w, (st, ev, bks) in WIN.items():
        for b in bks:
            for vn, v in V.items():
                res[(w, b, vn)] = variant(b, v, st)
                print(w, '|', b, '|', vn[:1], 'fertig', flush=True)
    pd.to_pickle(res, os.path.join(H, 'basket_res.pkl'))
