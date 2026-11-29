"""Vorab festgelegte Entscheidungsregeln (siehe Chat), unabhaengig von frueheren Entscheidungen."""
import sys
from levgtaa_btc import *

which = sys.argv[1]
if which == 'lev':
    SS = list(range(20, 85, 5))
    for S in SS:
        if S not in sma: sma[S] = px.rolling(S, min_periods=S).mean().values
    Wno = [(f'S{S}', vt(weights_ex(S, band, NEW, excl=('BTC',)))) for S in SS]
    Wbt = [(f'S{S}', vt(weights_ex(S, band, NEW))) for S in SS]
    rno = run_W(Wno); rbt = run_W(Wbt)
    rows = []
    for S in SS:
        a, b = rno[f'S{S}'], rbt[f'S{S}']
        ph = [metrics(a, x, y)['Sharpe'] for x, y in [('1988', '1999'), ('2000', '2012'), ('2013', '2026')]]
        rows.append(dict(S=S, Sh_ohneBTC=metrics(a)['Sharpe'], DD_ohneBTC=metrics(a)['MaxDD'], worstPhase_ohneBTC=min(ph),
                         Sh_mitBTC=metrics(b)['Sharpe'], DD_mitBTC=metrics(b)['MaxDD']))
    t = pd.DataFrame(rows).set_index('S')
    t['Sh_ohneBTC_glatt'] = [t.Sh_ohneBTC[(t.index >= S - 10) & (t.index <= S + 10)].mean() for S in t.index]
    t['worst_glatt'] = [t.worstPhase_ohneBTC[(t.index >= S - 10) & (t.index <= S + 10)].mean() for S in t.index]
    t['Sh_mitBTC_glatt'] = [t.Sh_mitBTC[(t.index >= S - 10) & (t.index <= S + 10)].mean() for S in t.index]
    print(t.round(3).to_string())
    for S in (40, 50):
        o, se, _ = boot(rbt['S40'], rbt['S50']) if S == 40 else (None, None, None)
    o, se, _ = boot(rbt['S40'], rbt['S50']); print(f'\nmit BTC: S40 - S50 Sharpe {o:+.3f} (SE {se:.3f})')
    o, se, _ = boot(rno['S40'], rno['S50']); print(f'ohne BTC: S40 - S50 Sharpe {o:+.3f} (SE {se:.3f})')
else:
    t = pd.read_csv('levtips_grid.csv')
    res = pd.read_pickle('levtips_res.pkl')
    t['Sh87'] = [metrics(res[(r.S, r.T, r.TLT, r.cool)], '1987-04-01')['Sharpe'] for r in t.itertuples()]
    t['DD87'] = [metrics(res[(r.S, r.T, r.TLT, r.cool)], '1987-04-01')['MaxDD'] for r in t.itertuples()]
    t['worst'] = t[['Sh1988-2000', 'Sh2001-2012', 'Sh2013-2026']].min(1)
    K = ['Sharpe01', 'Sh87', 'MaxDD01', 'DD87', 'worst']
    allr = {}
    for d in (10, 20, 30):
        sm = []
        for r in t.itertuples():
            if not (170 <= r.S <= 300 and 140 <= r.T <= 260): continue
            q = t[(abs(t.S - r.S) <= d) & (abs(t['T'] - r.T) <= d)]
            sm.append(dict(S=r.S, T=r.T, **{k: q[k].mean() for k in K}))
        sm = pd.DataFrame(sm)
        sm['rang'] = sm[K].rank(ascending=False).mean(1)
        for r in sm.itertuples(): allr.setdefault((r.S, r.T), []).append(r.rang)
        top = sm.sort_values('rang').head(8)
        print(f'\nNachbarschaft +-{d}: beste 8 nach Durchschnittsrang ({len(sm)} Punkte)')
        print(top.round(3).to_string(index=False))
        for S, T in [(225, 180), (280, 220)]:
            x = sm[(sm.S == S) & (sm['T'] == T)]
            print(f'   {S}/{T}: Rang-Platz {int((sm.rang < x.rang.iloc[0]).sum()) + 1} von {len(sm)}')
    ms = pd.Series({k: np.mean(v) for k, v in allr.items()}).sort_values()
    print('\nMittlerer Rang ueber alle drei Glaettungsbreiten, beste 12:'); print(ms.head(12).round(1).to_string())
    print('TIPS-Profil bei S&P 270-290 (mittlerer Rang):')
    m2 = ms.reset_index(); m2.columns = ['S', 'T', 'r']
    print(m2[(m2.S >= 270) & (m2.S <= 290)].groupby('T').r.mean().round(1).to_string())
    print('S&P-Profil (mittlerer Rang ueber alle T 140-260):'); print(m2.groupby('S').r.mean().round(1).to_string())
