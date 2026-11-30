"""1xGTAA: Signalwaehrung USD vs. EUR und Geldmarkt-Huerde. Entscheidungen mit dem Bot-Code (gtaa_botcore.compute_series),
Kurve mit equity.simulate (echte Produkte in EUR, Cash = XEON). Nachbarschaft S 8/10/12 x L 150/160/170 (Mittel der
Tagesrenditen) und Punkt 10/160. Varianten:
 A  Signale USD (wie Bot), Huerde BIL, gehalten XEON
 B  Signale EUR (USD-Reihen / EURUSD; EMU Value original in EUR), Huerde XEON (EUR), gehalten XEON
 C  Signale EUR, ohne Geldmarkt-Baustein
 D  Signale USD, ohne Geldmarkt-Baustein"""
import os, sys, numpy as np, pandas as pd
REPO = '/home/user/1xgtaa-signalbot'; DASH = '/home/user/Strategies-dashboard/dashboard-data'
OUT = '/tmp/claude-0/-home-user/704a328a-df1a-556d-9dee-d5b7b68beb77/scratchpad/fresh/'
os.chdir(REPO); sys.path.insert(0, REPO)
from strategies import runner as R, gtaa_botcore as GB, common as U
from strategies.constants import CFG
from yahooquery import Ticker
def yc(t):
    h = Ticker(t, asynchronous=False).history(period='max', interval='1d', adj_ohlc=False).reset_index(); h['date'] = pd.to_datetime(h['date'].astype(str).str[:10])
    return h.set_index('date')['adjclose' if 'adjclose' in h else 'close'].astype(float)
raw = R._load_raw(); emu = raw['EMU_VALUE']; ezu = U.fetch_close('EZU', 3); first = emu.index[0]
base = ezu[ezu.index <= first]; pre = ezu[ezu.index < first] / base.iloc[-1] * emu.iloc[0]
raw['EMU_VALUE'] = pd.concat([pre, emu]).sort_index()
usd, _ = R.closes_on_grid(raw)
on = lambda s: s.reindex(usd.index.union(s.index)).ffill().reindex(usd.index)
fx = on(yc('EURUSD=X')); xeon = on(yc('XEON.DE'))
eur = usd.div(fx, axis=0); eur['CASH_USD'] = xeon
eur = eur.dropna()
NB = [(S, L) for S in (8, 10, 12) for L in (150, 160, 170)]
def dec(cl, S, L):
    cfg = dict(CFG, S=S, L=L); cfg.pop('prev', None)
    idx, allocs, cds, ind, _ = GB.compute_series(cl, cfg, live=True)
    d = pd.DataFrame([{a: round(al.get(a, 0.0), 4) for a in cl.columns} for al in allocs]); d.insert(0, 'date', [x.date().isoformat() for x in idx]); d['rebalance'] = 'on_change'
    for a in usd.columns:
        if a not in d: d[a] = 0.0
    return d
variants = {'A USD + BIL': usd, 'B EUR + XEON': eur, 'C EUR ohne': eur.drop(columns=['CASH_USD']), 'D USD ohne': usd.drop(columns=['CASH_USD'])}
decs = {(v, S, L): dec(cl, S, L) for v, cl in variants.items() for S, L in NB}
sys.path.insert(0, DASH); os.chdir(DASH)
import equity as E, pandas_market_calendars as mcal
sched = mcal.get_calendar('XNYS').schedule(start_date='2009-01-01', end_date=pd.Timestamp.today().normalize())
grid = pd.DatetimeIndex(pd.to_datetime(sched.index.date)); d0 = next(iter(decs.values()))
nxt = grid.searchsorted(pd.Timestamp(d0['date'].iloc[-1]), side='right'); grid = grid[grid <= grid[min(nxt, len(grid) - 1)]]
prices, last, issues, own, prices_long = E.load_prices(grid)
t0 = prices['UST3'].first_valid_index(); orig = dict(E.MAP['1xgtaa']); E.MAP['1xgtaa'] = dict(orig, CASH_USD='MM')
curves = {k: E.simulate('1xgtaa', d, prices_long, grid, own, [], not_before=t0, cash_in='MM') for k, d in decs.items()}
pd.to_pickle(curves, OUT + 'euro_curves.pkl'); pd.to_pickle(prices['MM'], OUT + 'euro_mm.pkl')
pd.to_pickle({k: (d.set_index('date')) for k, d in decs.items() if k[1:] == (10, 160)}, OUT + 'euro_decs.pkl')
print('fertig', len(curves))
