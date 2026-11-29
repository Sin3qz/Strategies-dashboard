"""1xGTAA festlegen: zwei Datenbasen (Ersatzindizes 1996+, echte Bot-ETFs 2012+), vorab festgelegte Rangregel."""
import numpy as np, pandas as pd
import gtaa1x_indep as G
from common import metrics, rf, CAL
from yahooquery import Ticker

N12, N9, N36, N13 = (1, 3, 6, 12), (1, 3, 6, 9), (3, 6, 12), (1, 3, 6)
SS = [5, 8, 10, 12, 15, 18, 20, 25, 30]; LS = list(range(100, 260, 10))

def table(res, start, phases):
    rows = []
    for (S, L, lbs, cool), r in res.items():
        m = metrics(r, start); ph = [metrics(r, a, b)['Sharpe'] for a, b in phases]
        rows.append(dict(S=S, L=L, lbs=lbs, cool=cool, Sh=m['Sharpe'], DD=m['MaxDD'], worst=min(ph), CAGR=m['CAGR']))
    return pd.DataFrame(rows)

# --- Datenbasis 1: Ersatzindizes (Modul-Standard)
PH1 = [('1996', '2005'), ('2006', '2015'), ('2016', '2026')]
cf = [(S, L, N12) for S in SS for L in LS]
t1 = table(G.run(cf, [10]), '1996-07-01', PH1)

# --- Datenbasis 2: echte Bot-ETFs (EMU Value vor Start mit EZU verkettet, in USD)
tk = ['QQQ', 'EEMS', 'AW1T.DE', 'EURUSD=X', 'EZU', 'IEF', 'GLD', 'DBC', 'BIL']
h = Ticker(tk, asynchronous=False).history(period='max', interval='1d', adj_ohlc=False).reset_index()
h['date'] = pd.to_datetime(h['date'].astype(str).str[:10])
C = h.pivot_table(index='date', columns='symbol', values='adjclose')
nyse = C['QQQ'].dropna().index
C = C.reindex(nyse.union(C.index)).ffill(limit=5).reindex(nyse)
aw = (C['AW1T.DE'] * C['EURUSD=X'])
ezr = C['EZU'].pct_change(); awr = aw.pct_change()
emu = (1 + awr.where(aw.notna() & aw.shift(1).notna(), ezr).fillna(0)).cumprod()
px2 = pd.DataFrame({'NDX': C['QQQ'], 'EM': C['EEMS'], 'EU': emu, 'B710': C['IEF'], 'GOLD': C['GLD'], 'COM': C['DBC'], 'CASH': C['BIL']}).loc['2011-09-01':].dropna()
print('echte ETFs ab', px2.index[0].date(), 'EMU Value echt ab', aw.dropna().index[0].date())
G.px = px2; G.idx = px2.index
R2 = px2.pct_change(); G.Rv = np.nan_to_num(R2.values)
PH2 = [('2013', '2017'), ('2018', '2021'), ('2022', '2026')]
t2 = table(G.run(cf, [10]), '2013-01-01', PH2)

def ranks(t1, t2, keys):
    m = t1.merge(t2, on=keys, suffixes=('_1', '_2'))
    K = ['Sh_1', 'DD_1', 'worst_1', 'Sh_2', 'DD_2', 'worst_2']
    return m, K

m, K = ranks(t1, t2, ['S', 'L', 'lbs', 'cool'])
allr = {}
for d in (10, 20, 30):
    sm = []
    for r in m.itertuples():
        i = SS.index(r.S)
        q = m[m.S.isin(SS[max(0, i - 1):i + 2]) & (abs(m.L - r.L) <= d)]
        sm.append(dict(S=r.S, L=r.L, **{k: q[k].mean() for k in K}))
    sm = pd.DataFrame(sm); sm['rang'] = sm[K].rank(ascending=False).mean(1)
    for r in sm.itertuples(): allr.setdefault((r.S, r.L), []).append(r.rang)
    b = sm.sort_values('rang').iloc[0]; print(f'+-{d}: bester Bereich S{int(b.S)}/L{int(b.L)}')
ms = pd.Series({k: np.mean(v) for k, v in allr.items()}).sort_values()
print('mittlerer Rang (3 Breiten), beste 10:'); print(ms.head(10).round(1).to_string())
for k in [(15, 160), (8, 150)]:
    print(k, 'Platz', int((ms < ms[k]).sum()) + 1, 'von', len(ms))
print('Rohwerte beste 5 + alt:'); print(m.set_index(['S', 'L']).loc[list(ms.head(5).index) + [(15, 160), (8, 150)], K].round(3).to_string())
pd.to_pickle(dict(t1=t1, t2=t2, ms=ms, px2=px2), 'gtaa1x_decide.pkl')
