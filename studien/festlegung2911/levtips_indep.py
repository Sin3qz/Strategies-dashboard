"""levTipsRegime unabhaengig nachgerechnet: Raster S&P-SMA x TIPS-SMA (TLT 200, Cooldown 10) + Nachbarschaft TLT/Cooldown."""
import os
from common import *

# --- TIPS-Ersatz vor 2001: Realrendite = TNX - (erwartete Inflation 10j + Inflationsrisikopraemie), Cleveland Fed monatlich
cl = pd.read_excel(os.environ.get('CLEV_XLSX', 'clev.xlsx'), sheet_name='Ten-year Expected Chart')
cl.index = pd.to_datetime(cl.iloc[:, 0]); be = (cl.iloc[:, 1] + cl.iloc[:, 3]) / 100
be = be.reindex(CAL.union(be.index)).interpolate('time').reindex(CAL).ffill()
real = tnx - be
tips_proxy = (1 + (tnx.shift(1) / 252 - 7.5 * real.diff()).fillna(0)).cumprod()
TIPS_LONG = splice(tips_proxy, s('VIPSX'), s('TIP'))

SPX = P['SPTR']; TLT = P['TLT']
R = pd.DataFrame({'SPX': lev3('SPTR'), 'B710': lev3('B710'), 'CASH': rf})

def targets(spx, tips, tlt, S, T, L=200):
    a = (spx > spx.rolling(S).mean()) & (tips > tips.rolling(T).mean())
    b = (tips < tips.rolling(T).mean()) & (tlt > tlt.rolling(L).mean())
    return np.where(a, 1, np.where(b, 2, 0))           # 1 Markt, 2 IEF, 0 Cash

def machine(tg, cool):
    """tg: days x configs. Nach Wechsel an Tag i: Tage i+1..i+cool gesperrt. Start Cash."""
    n, c = tg.shape; cur = np.zeros(c, int); frozen = np.full(c, -1); out = np.zeros((n, c), int)
    for i in range(n):
        ch = (tg[i] != cur) & (i > frozen)
        cur = np.where(ch, tg[i], cur); frozen = np.where(ch, i + cool, frozen); out[i] = cur
    return out

def returns(state):
    """Zustand am Schluss i -> Handel Schluss i+1 -> Rendite ab Tag i+2. Kosten 0,1 % je Seite (2x Umschlag bei Wechsel)."""
    st = pd.DataFrame(state, index=CAL).shift(2)           # gehalten am Tag t
    r = np.select([st.values == 1, st.values == 2], [R['SPX'].values[:, None], R['B710'].values[:, None]], R['CASH'].values[:, None])
    sw = (st.diff().fillna(0).values != 0)
    tc = np.where(sw, 0.001 * np.where((st.shift(1).values == 0) | (st.values == 0), 1, 2), 0)
    return pd.DataFrame(r - tc, index=CAL)

def grid(tips, Ss, Ts, Ls=(200,), cools=(10,)):
    cfg, tgs = [], []
    for S in Ss:
        for T in Ts:
            for L in Ls:
                tgs.append(targets(SPX, tips, TLT, S, T, L)); cfg.append((S, T, L))
    tg = np.stack(tgs, 1); res = {}
    for cool in cools:
        r = returns(machine(tg, cool))
        for j, c in enumerate(cfg):
            res[c + (cool,)] = r[j]
    return res

PER = {'1988-2000': ('1988', '2000'), '2001-2012': ('2001', '2012'), '2013-2026': ('2013', '2026')}

def table(res, start='1988'):
    rows = []
    for k, r in res.items():
        m = metrics(r, start); row = dict(S=k[0], T=k[1], TLT=k[2], cool=k[3], Sharpe=m['Sharpe'], CAGR=m['CAGR'], MaxDD=m['MaxDD'])
        m2 = metrics(r, '2001'); row.update(Sharpe01=m2['Sharpe'], MaxDD01=m2['MaxDD'])
        for p, (a, b) in PER.items():
            if a >= start[:4]:
                row['Sh' + p] = metrics(r, a, b)['Sharpe']
        rows.append(row)
    return pd.DataFrame(rows)

if __name__ == '__main__':
    # Validierung Ersatz: Signal-Uebereinstimmung mit echtem TIPS ab 2002 (SMA 180)
    real_t = splice(s('VIPSX'), s('TIP'))
    for T in (180, 220):
        a = (TIPS_LONG > TIPS_LONG.rolling(T).mean()); b = (real_t > real_t.rolling(T).mean())
        pr = (tips_proxy > tips_proxy.rolling(T).mean())
        m = b.loc['2002':].index
        print(f'TIPS-Ersatz vs echt, SMA{T}: Signal gleich an {(pr.loc[m] == b.loc[m]).mean():.1%} der Tage 2002-2026')
    res = grid(TIPS_LONG, range(150, 325, 5), range(120, 290, 10))
    pd.to_pickle(res, 'levtips_res.pkl')
    t = table(res); t.to_csv('levtips_grid.csv', index=False)
    res2 = grid(TIPS_LONG, [215, 225, 235, 280], [160, 180, 200, 220], Ls=(150, 175, 200, 225, 250), cools=(0, 5, 10, 15, 20))
    t2 = table(res2); t2.to_csv('levtips_nb.csv', index=False)
    print('fertig', len(t), len(t2))
