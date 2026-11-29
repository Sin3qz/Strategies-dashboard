"""1xGTAA, zweite unabhaengige Parameterbestimmung (neuer Code, frische Daten).
Zwei Datenbasen: (1) Ersatzindizes 1996-2026 (^NDX, VEIEX->EEM, VEURX->EZU, VFITX->IEF, Gold BoE->GC=F, GSCI->DBC, T-Bill),
(2) echte Bot-ETFs 2013-2026 (QQQ, EEMS, AW1T in USD vor 08/2022 mit EZU verkettet, IEF, GLD, DBC, BIL).
Vorab festgelegt: Kennzahl = Mittel der Sharpe beider Datenbasen; Glaettung kurz +-1 Rasterschritt, lang +-20;
Plateau innerhalb 0,01; gewaehlt = Schwerpunkt; Block-Bootstrap der Plateau-Mitte."""
import os, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__))
X = pd.read_pickle(os.path.join(H, 'px.pkl'))
boe = pd.read_csv(os.environ.get('GOLD_BOE_CSV', os.path.join(H, 'gold_daily_boe.csv')), parse_dates=['date']).set_index('date')['usd']

def build(cols, start):
    days = X['^GSPC'].loc[start:].index
    out = {}
    for name, parts in cols.items():
        r = pd.Series(np.nan, index=days)
        for s in parts:
            s = s[~s.index.duplicated()].sort_index()
            rs = s.reindex(days.union(s.index)).ffill(limit=5).reindex(days).pct_change()
            st = s.index[0] + pd.Timedelta(days=5)
            r = r.where(~((r.index >= st) & rs.notna()), rs)
        lvl = (1 + r.fillna(0)).cumprod()
        out[name] = lvl.where(r.notna().cumsum() > 0)
    return pd.DataFrame(out)

rf_all = (X['^IRX'] / 100 / 252)
cash_idx = (1 + rf_all.reindex(X['^GSPC'].index).ffill().fillna(0)).cumprod()
DB1 = build({'NDX': [X['^NDX']], 'EM': [X['VEIEX'], X['EEM']], 'EU': [X['VEURX'], X['EZU']], 'BOND': [X['VFITX'], X['IEF']],
             'GOLD': [boe, X['GC=F']], 'COM': [X['^SPGSCI'], X['DBC']], 'CASH': [cash_idx]}, '1994-05-01')
aw = (X['AW1T.DE'] * X['EURUSD=X'].reindex(X['AW1T.DE'].index).ffill()).dropna()
DB2 = build({'NDX': [X['QQQ']], 'EM': [X['EEMS']], 'EU': [X['EZU'], aw], 'BOND': [X['IEF']], 'GOLD': [X['GLD']],
             'COM': [X['DBC']], 'CASH': [X['BIL']]}, '2011-09-01')

def run(P, S, L, lbs=(1, 3, 6, 12), cool=10, tilt=(0.4, 0.6)):
    v = P.values; n, k = v.shape
    mom = sum(P.pct_change(21 * m).values for m in lbs)
    trend = (P.rolling(S, min_periods=S).mean().values > P.rolling(L, min_periods=L).mean().values)
    valid = ~np.isnan(mom).any(1) & ~np.isnan(P.rolling(L, min_periods=L).mean().values).any(1)
    r = np.nan_to_num(P.pct_change().values)
    hold = np.zeros(k); hold[-1] = 1.0           # Start in Cash (letzte Spalte)
    tgt_cur = hold.copy(); blocked = -1; pending = None; out = np.zeros(n)
    for i in range(n):
        g = hold * (1 + r[i]); tot = g.sum(); out[i] = tot - 1; hold = g / tot
        if pending is not None:
            out[i] = (1 + out[i]) * (1 - 0.001 * np.abs(pending - hold).sum()) - 1
            hold = pending; pending = None
        if not valid[i] or i <= blocked:
            continue
        order = np.argsort(-mom[i]); t = np.zeros(k)
        for p, w in enumerate(tilt):
            a = order[p]
            if trend[i, a] and mom[i, a] > 0:
                t[a] += w
        t[-1] += 1 - t.sum()
        if np.abs(t - tgt_cur).sum() > 1e-9:
            tgt_cur = t; blocked = i + cool; pending = t.copy()
    return pd.Series(out, index=P.index)

SS = [5, 8, 10, 12, 15, 18, 20, 25, 30]; LS = list(range(100, 260, 10))
PER = {1: ('1996-07-01', '2026-11-27'), 2: ('2013-01-01', '2026-11-27')}

if __name__ == '__main__':
    print('DB1 ab', DB1.dropna().index[0].date(), '| DB2 ab', DB2.dropna().index[0].date())
    res = {}
    for db, P in [(1, DB1), (2, DB2)]:
        keys = [(S, L) for S in SS for L in LS]
        M = pd.concat([run(P, S, L) for S, L in keys], axis=1); M.columns = range(len(keys))
        res[db] = (keys, M)
    pd.to_pickle(res, os.path.join(H, 'gtaa2_returns.pkl')); print('fertig')
