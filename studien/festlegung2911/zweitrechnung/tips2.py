"""levTipsRegime, zweite unabhaengige Parameterbestimmung (neuer Code, frische Daten).
Vorab festgelegt: Kennzahl = Mittel aus Sharpe 1993-2026 (TIPS vor 2001 Ersatz) und 2001-2026 (echte TIPS);
Glaettung +-20 (S&P und TIPS); Plateau = innerhalb 0,01 vom besten; gewaehlt = Schwerpunkt des Plateaus.
Zusaetzlich: Block-Bootstrap (300 Ziehungen, Bloecke 126 Tage) der Plateau-Mitte."""
import os, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__))
X = pd.read_pickle(os.path.join(H, 'px.pkl'))
days = X['^GSPC'].loc['1986-01-01':].index

def al(s):
    return s.reindex(days.union(s.index)).ffill(limit=5).reindex(days)

def chain(*ser):
    """Renditen der juengeren Reihe ab ihrem Beginn, davor die der aelteren; Ergebnis als Kursindex."""
    r = pd.Series(np.nan, index=days)
    for s in ser:
        rs = al(s).pct_change()
        start = s.index[0] + pd.Timedelta(days=5)
        r = r.where(~((r.index >= start) & rs.notna()), rs)
    lvl = (1 + r.fillna(0)).cumprod()
    return lvl.where(r.notna().cumsum() > 0)

rf = (al(X['^IRX']).ffill() / 100 / 252).fillna(0.03 / 252)
tnx = al(X['^TNX']).ffill() / 100
cl = pd.read_excel(os.environ.get('CLEV_XLSX', os.path.join(H, 'clev.xlsx')), sheet_name='Ten-year Expected Chart')
cl.index = pd.to_datetime(cl.iloc[:, 0])
be = ((cl.iloc[:, 1] + cl.iloc[:, 3]) / 100).reindex(days.union(cl.index)).interpolate('time').reindex(days).ffill()
real = tnx - be
tips_proxy = (1 + (tnx.shift(1) / 252 - 8.0 * real.diff()).fillna(0)).cumprod()
TIPS = chain(tips_proxy, X['VIPSX'], X['TIP'])
SPX = al(X['^SP500TR']); TLT = chain(X['VUSTX'], X['TLT'])
BOND = chain(X['VFITX'], X['IEF'])
FEE = 0.0095 / 252
r_spx = 3 * SPX.pct_change() - 2 * rf - FEE
r_bond = 3 * BOND.pct_change() - 2 * rf - FEE

def sma(s, n):
    return s.rolling(n, min_periods=n).mean()

def run(S, T, L=200, cool=10):
    a = ((SPX > sma(SPX, S)) & (TIPS > sma(TIPS, T))).values
    b = ((TIPS < sma(TIPS, T)) & (TLT > sma(TLT, L))).values
    ok = (sma(SPX, S).notna() & sma(TIPS, T).notna() & sma(TLT, L).notna()).values
    tgt = np.where(a, 1, np.where(b, 2, 0))
    st = np.zeros(len(days), int); cur = 0; block_until = -1
    for i in range(len(days)):
        if ok[i] and tgt[i] != cur and i > block_until:
            cur = tgt[i]; block_until = i + cool
        st[i] = cur
    held = np.r_[0, 0, st[:-2]]                      # Signal Schluss t, Handel Schluss t+1, Rendite ab t+2
    ret = np.where(held == 1, r_spx.values, np.where(held == 2, r_bond.values, rf.values))
    ch = np.r_[False, held[1:] != held[:-1]]
    sides = np.where((np.r_[0, held[:-1]] == 0) | (held == 0), 1, 2)
    ret = ret - np.where(ch, 0.001 * sides, 0)
    return pd.Series(ret, index=days)

def sharpe(r):
    ex = r - rf.reindex(r.index)
    return ex.mean() / ex.std() * np.sqrt(252)

PER = {'lang': ('1993-01-01', '2026-11-27'), 'echt': ('2001-10-01', '2026-11-27')}
SS = list(range(150, 325, 5)); TT = list(range(80, 290, 5))

if __name__ == '__main__':
    # Pruefung TIPS-Ersatz gegen echte TIPS (Signal SMA 160)
    real_t = chain(X['VIPSX'], X['TIP'])
    m = real_t.loc['2002':].index
    agree = ((tips_proxy > sma(tips_proxy, 160)) == (real_t > sma(real_t, 160))).loc[m].mean()
    print(f'TIPS-Ersatz gleiches Signal (SMA160) an {agree:.1%} der Tage 2002-2026')
    R = {}
    for S in SS:
        for T in TT:
            R[(S, T)] = run(S, T)
    keys = list(R); M = pd.concat([R[k] for k in keys], axis=1); M.columns = range(len(keys))
    pd.to_pickle((keys, M), os.path.join(H, 'tips2_returns.pkl'))
    print('fertig', len(keys))
