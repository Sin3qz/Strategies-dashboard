"""1xGTAA Cash-Varianten in EUR mit echten Produkten (Bot-Code fuer die Entscheidungen, equity.simulate fuer die Kurve).
V1 Rangliste 7 (T-Bill-Huerde), USD-Geldmarkt-Baustein = USD-MM, leere Plaetze = USD-MM  (heute Bot/Signalseite)
V2 Rangliste 7, Baustein = USD-MM, leere Plaetze = XEON                                    (heute Performance-Seite)
V3 Rangliste 7, Baustein = XEON, leere Plaetze = XEON
V4 Rangliste 6 (ohne Huerde), leere Plaetze = XEON
V5 Rangliste 6, leere Plaetze = USD-MM
USD-MM zweifach: Yahoo-Kurs XFFE.DE (Fehlkurse!) und sauber als BIL x USD/EUR."""
import os, sys, numpy as np, pandas as pd
REPO = '/home/user/1xgtaa-signalbot'; DASH = '/home/user/Strategies-dashboard/dashboard-data'
os.chdir(REPO); sys.path.insert(0, REPO)
from strategies import runner as R, gtaa_botcore as GB, common as U
from strategies.constants import CFG
raw = R._load_raw(); emu = raw['EMU_VALUE']; ezu = U.fetch_close('EZU', 3); first = emu.index[0]
base = ezu[ezu.index <= first]; pre = ezu[ezu.index < first] / base.iloc[-1] * emu.iloc[0]
raw['EMU_VALUE'] = pd.concat([pre, emu]).sort_index()
closes, _ = R.closes_on_grid(raw)
def decisions(cl):
    idx, allocs, cds, ind, _ = GB.compute_series(cl, CFG, live=True)
    d = pd.DataFrame([{a: round(al.get(a, 0.0), 4) for a in cl.columns} for al in allocs]); d.insert(0, 'date', [x.date().isoformat() for x in idx])
    d['rebalance'] = 'on_change'
    for a in closes.columns:
        if a not in d: d[a] = 0.0
    return d
from yahooquery import Ticker as _T
def _y(t):
    h = _T(t, asynchronous=False).history(period='max', interval='1d', adj_ohlc=False).reset_index(); h['date'] = pd.to_datetime(h['date'].astype(str).str[:10])
    return h.set_index('date')['adjclose' if 'adjclose' in h else 'close'].astype(float)
_xeon, _fx = _y('XEON.DE'), _y('EURUSD=X')
def _on(s): return s.reindex(closes.index.union(s.index)).ffill().reindex(closes.index)
xe_eur = _on(_xeon); xe_usd = _on(_xeon) * _on(_fx)
print('XEON ab', _xeon.index[0].date(), '| 12-M-Rendite XEON (EUR) Anteil Tage > 0 seit 2012:', f"{(xe_eur.pct_change(252).loc['2012':] > 0).mean():.0%}", '| BIL (USD):', f"{(closes['CASH_USD'].pct_change(252).loc['2012':] > 0).mean():.0%}")
dec7 = decisions(closes); dec6 = decisions(closes.drop(columns=['CASH_USD']))
c2 = closes.copy(); c2['CASH_USD'] = xe_eur; dec7e = decisions(c2.dropna())
c3 = closes.copy(); c3['CASH_USD'] = xe_usd; dec7u = decisions(c3.dropna())
sys.path.insert(0, DASH); os.chdir(DASH)
import equity as E, pandas_market_calendars as mcal
sched = mcal.get_calendar('XNYS').schedule(start_date='2009-01-01', end_date=pd.Timestamp.today().normalize())
grid = pd.DatetimeIndex(pd.to_datetime(sched.index.date)); nxt = grid.searchsorted(pd.Timestamp(dec7['date'].iloc[-1]), side='right'); grid = grid[grid <= grid[min(nxt, len(grid) - 1)]]
prices, last, issues, own, prices_long = E.load_prices(grid)
from yahooquery import Ticker
def yclose(t):
    h = Ticker(t, asynchronous=False).history(period='max', interval='1d', adj_ohlc=False).reset_index(); h['date'] = pd.to_datetime(h['date'].astype(str).str[:10])
    return h.set_index('date')['adjclose' if 'adjclose' in h else 'close'].astype(float)
bil, fx = yclose('BIL'), yclose('EURUSD=X')
clean = (bil / fx.reindex(bil.index.union(fx.index)).ffill().reindex(bil.index)).reindex(grid.union(bil.index)).ffill().reindex(grid)
prices['USDCLEAN'] = clean; prices_long['USDCLEAN'] = clean
t0 = prices['UST3'].first_valid_index(); orig = dict(E.MAP['1xgtaa'])
def run(dec, asset_prod, cash_in):
    E.MAP['1xgtaa'] = dict(orig, CASH_USD=asset_prod)
    s = E.simulate('1xgtaa', dec, prices_long, grid, own, [], not_before=t0, cash_in=cash_in)
    E.MAP['1xgtaa'] = orig
    return s
V = {'H1 Signal BIL': run(dec7, 'MM', 'MM'), 'H2 Signal XEON (EUR)': run(dec7e, 'MM', 'MM'), 'H3 Signal XEON (in USD)': run(dec7u, 'MM', 'MM'), 'H4 ohne Huerde': run(dec6, 'MM', 'MM')}
out = pd.DataFrame(V).dropna(); out.to_pickle('/tmp/claude-0/-home-user/704a328a-df1a-556d-9dee-d5b7b68beb77/scratchpad/fresh/hurdle.pkl')
mm = prices['MM'].reindex(out.index).pct_change().fillna(0); mm.to_pickle('/tmp/claude-0/-home-user/704a328a-df1a-556d-9dee-d5b7b68beb77/scratchpad/fresh/hurdle_mm.pkl')
for k, d in [('H1', dec7), ('H2', dec7e), ('H3', dec7u)]:
    w = d.set_index('date').loc['2014-12-17':]; print(k, 'Geldmarkt-Baustein im Portfolio an', f"{(w['CASH_USD'] > 0).mean():.0%}", 'der Tage')
