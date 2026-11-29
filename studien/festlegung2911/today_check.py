"""Unabhaengige Nachrechnung der heute im Dashboard angezeigten Werte (Schluss 27.11.2026) aus frisch geladenen Yahoo-Kursen."""
import os, json, numpy as np, pandas as pd
from yahooquery import Ticker

T = ['^NDX', 'BTC-USD', 'TLT', 'GC=F', '^SP500TR', 'TIP', 'QQQ', 'EEMS', 'AW1T.DE', 'EURUSD=X', 'IEF', 'GLD', 'DBC', 'BIL', 'EEM', '^BSESN']
h = Ticker(T, asynchronous=False).history(period='3y', interval='1d', adj_ohlc=False)
h = h.reset_index(); h['date'] = pd.to_datetime(h['date'].astype(str).str[:10])
C = h.pivot_table(index='date', columns='symbol', values='adjclose' if 'adjclose' in h else 'close')
CL = h.pivot_table(index='date', columns='symbol', values='close')
ex = {x['key']: x for x in json.load(open(os.environ.get('EXPLAIN_JSON', 'explain.json')))}
END = pd.Timestamp('2026-11-27')
bad = []
def cmp(lab, mine, dash, tol=2e-4, rel=False):
    d = abs(mine - dash) / (abs(dash) if rel else 1)
    ok = d <= tol
    if not ok: bad.append(lab)
    print(f"{'OK ' if ok else 'ABW'} {lab:42s} eigen {mine:14.6f}  Dashboard {dash:14.6f}")

def ser(t, end=END, col=C):
    s = col[t].dropna(); return s[s.index <= end]

# --- levGTAA (Signal-Ticker, 1 Monat = 21 Handelstage, Momentum = Mittel; SMA50 vs SMA125..225)
print('== levGTAA ==')
for a in ex['levgtaa']['today']['assets']:
    end = pd.Timestamp(a['close_date']); s = ser(a['ticker'], end)
    if a['ticker'] == 'BTC-USD':   # Bot: BTC auf NYSE-Tage ausgerichtet, nur letzte Zeile = juengster Tagesschluss
        nyse = ser('^NDX').index; b = s.reindex(nyse.union(s.index)).ffill().reindex(nyse); b.iloc[-1] = s.iloc[-1]; s = b
    cmp(a['asset'] + ' Kurs', s.iloc[-1], a['close'], 1e-4, True)
    for m in ['1', '3', '6', '12']:
        cmp(f"{a['asset']} Rendite {m} M", s.iloc[-1] / s.iloc[-1 - 21 * int(m)] - 1, a['r'][m], 3e-4)
    s50 = s.iloc[-50:].mean(); cmp(a['asset'] + ' SMA50', s50, a['sma30'], 1e-4, True)
    tr = np.array([s50 / s.iloc[-L:].mean() - 1 for L in range(125, 226)])
    cmp(a['asset'] + ' Anteil SMA50>SMA L', (tr > 0).mean(), a['cross_share'], 0.011)
    cmp(a['asset'] + ' Ø SMA50/SMA L - 1', tr.mean(), a['trend'], 3e-4)

# --- levTips
print('== levTipsRegime ==')
for r in ex['levtipsregime']['today']['rows']:
    s = ser(r['ticker']); v = s.iloc[-r['sma']:].mean()
    cmp(f"{r['ticker']} SMA{r['sma']}", v, r['sma_val'], 2e-4, True)
    cmp(f"{r['ticker']} Abstand", s.iloc[-1] / v - 1, r['dist'], 3e-4)
x = {r['ticker']: r['dist'] for r in ex['levtipsregime']['today']['rows']}
state = 'MARKET' if x['^SP500TR'] > 0 and x['TIP'] > 0 else ('IEF' if x['TIP'] < 0 and x['TLT'] > 0 else 'CASH')
print('   Zustand eigen', state, '| Dashboard', ex['levtipsregime']['today']['state'])
if state != ex['levtipsregime']['today']['state']: bad.append('levTips Zustand')
# alte Linien 280/220 am selben Tag (zur Info: haette die Umstellung einen Handel ausgeloest?)
sp, ti = ser('^SP500TR'), ser('TIP')
print(f"   Info alte Linien: S&P/SMA280-1 {sp.iloc[-1]/sp.iloc[-280:].mean()-1:+.4f}, TIPS/SMA220-1 {ti.iloc[-1]/ti.iloc[-220:].mean()-1:+.4f}")

# --- 1xGTAA (EMU Value in USD)
print('== 1xGTAA ==')
nyse = ser('QQQ').index
aw = ser('AW1T.DE').reindex(nyse.union(ser('AW1T.DE').index)).ffill().reindex(nyse)
fx = ser('EURUSD=X').reindex(nyse.union(ser('EURUSD=X').index)).ffill().reindex(nyse)
mine = {}
for r in ex['1xgtaa']['today']['rows']:
    s = (aw * fx).dropna() if r['ticker'] == 'AW1T.DE' else ser(r['ticker']).reindex(nyse).ffill()
    rr = {m: s.iloc[-1] / s.iloc[-1 - 21 * m] - 1 for m in (1, 3, 6, 12)}
    mom = sum(rr.values()); ss = s.iloc[-15:].mean(); sl = s.iloc[-160:].mean()
    for m in (1, 3, 6, 12):
        cmp(f"{r['ticker']} Rendite {m} M", rr[m], r['r'][str(m)], 3e-4)
    cmp(f"{r['ticker']} Momentum (Summe)", mom, r['mom'], 6e-4)
    cmp(f"{r['ticker']} SMA15/SMA160-1", ss / sl - 1, r['trend'], 3e-4)
    mine[r['ticker']] = (mom, ss > sl)
order = sorted(mine, key=lambda k: -mine[k][0])
print('   Rangfolge eigen:', order, '| Dashboard:', [r['ticker'] for r in sorted(ex['1xgtaa']['today']['rows'], key=lambda r: r['pos'])])
w = {order[0]: 0.4 if mine[order[0]][0] > 0 and mine[order[0]][1] else 0, order[1]: 0.6 if mine[order[1]][0] > 0 and mine[order[1]][1] else 0}
print('   Quoten eigen:', w, 'Cash', round(1 - sum(w.values()), 3), '| Dashboard Cash', ex['1xgtaa']['today']['cash'])

# --- MR-Rebound: exakt 51 x 76 x 3 x 3 Varianten je Korb
print('== MR-Rebound ==')
tk = {'NASDAQ100': '^NDX', 'EM': 'EEM', 'INDIA': '^BSESN', 'TLT_LONG': 'TLT'}
nyse = ser('^NDX').index
px = pd.DataFrame({k: ser(v).reindex(nyse.union(ser(v).index)).ffill().reindex(nyse) for k, v in tk.items()})
X = px.values; n = len(X)
sm = {L: X[-L:].mean(0) for L in set(range(75, 126)) | set(range(175, 251)) | {100, 200, 250}}
W = {k: 0.0 for k in tk}
for bk in (['NASDAQ100', 'EM', 'TLT_LONG'], ['NASDAQ100', 'INDIA', 'TLT_LONG']):
    ix = [list(tk).index(k) for k in bk]; acc = np.zeros(3); cnt = 0
    for S in range(75, 126):
        for L in range(175, 251):
            rat = sm[S][ix] / sm[L][ix] - 1; o = np.argsort(rat, kind='stable')
            for R in (42, 50, 56):
                reb = X[-1, ix] / X[-1 - R, ix] - 1 > 0
                for G in (100, 200, 250):
                    c = reb & (X[-1, ix] > sm[G][ix]); c1, c2 = c[o[0]], c[o[1]]
                    if c1 and c2: acc[o[0]] += 1 / 3; acc[o[1]] += 2 / 3
                    elif c1: acc[o[0]] += 0.5
                    elif c2: acc[o[1]] += 2 / 3
                    cnt += 1
    for j, k in enumerate(bk):
        W[k] += 0.5 * acc[j] / cnt
dw = ex['mrreboundgtaa']['today']['w']
for k in tk:
    cmp(f'MR Quote {k}', W[k], dw.get(k, 0.0), 2e-3)
print('\nAbweichungen:', bad if bad else 'keine')
