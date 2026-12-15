"""levTipsRegime: Anleihe-Signal TLT (heute) vs. IEF; Invest im Anleihe-Zustand in beiden Faellen 3x IEF.
Teil A: Bot-Kern (target_live + machine aus dem Bot-Repo) auf Yahoo-Daten -> Abgleich mit der Bot-Historie, heutiges Signal.
Teil B: Langzeit-Backtest 1988-2026 mit dem unabhaengigen Studien-Motor (festlegung2911), sonst alles gleich."""
import os, sys, json
os.environ['RAW_PKL'] = 'raw_1412.pkl'
sys.path.insert(0, '/home/user/levtipsregime-signalbot')
from common import *
from strategies import levspybits as B
import kz

# ---------------- Teil A: Bot-Kern auf echten Yahoo-Reihen ----------------
grid = CAL[CAL >= '1990-01-02']
def yh(t): return s(t).reindex(grid.union(s(t).index)).ffill().reindex(grid)
spy, tip, tlt, ief = yh('^SP500TR'), yh('TIP'), yh('TLT'), yh('IEF')
out = {}
for name, bond in (('TLT', tlt), ('IEF', ief)):
    tg = B.target_live(spy, tip, bond)
    al, rem = B.machine(tg)
    out[name] = (pd.Series(al, index=grid), pd.Series(rem, index=grid))
hist = pd.read_csv('/home/user/levtipsregime-signalbot/history_265_165_10_USD.txt', header=None, parse_dates=[0], index_col=0)
code = {'CASH': 0, 'MARKET': 1, 'IEF': 2}
hb = hist[6].map(code)
a = out['TLT'][0].reindex(hb.index)
print(f"Abgleich Bot-Historie (Signal TLT): {len(hb)} Tage, Abweichungen {(a != hb).sum()}")
d = grid[-1]
for name in ('TLT', 'IEF'):
    al, rem = out[name]
    bond = tlt if name == 'TLT' else ief
    st = {0: 'CASH', 1: 'MARKT (3x S&P 500)', 2: '3x IEF'}[int(al.iloc[-1])]
    since = al[al != al.iloc[-1]].index[-1] if (al != al.iloc[-1]).any() else al.index[0]
    nxt = grid[grid.get_loc(since) + 1]
    print(f"Variante Signal {name}: Schluss {d.date()} -> {st}; Zustand seit Schluss {nxt.date()}, Sperre noch {int(rem.iloc[-1])} Tage; "
          f"{name} {bond.iloc[-1]:.2f} vs SMA200 {bond.rolling(200).mean().iloc[-1]:.2f} ({bond.iloc[-1] / bond.rolling(200).mean().iloc[-1] - 1:+.2%}), "
          f"TIP {tip.iloc[-1] / tip.rolling(165).mean().iloc[-1] - 1:+.2%} zur SMA165, S&P {spy.iloc[-1] / spy.rolling(265).mean().iloc[-1] - 1:+.2%} zur SMA265")
    # letzte Wechsel
    ch = al[al.diff() != 0].iloc[-6:]
    print('   letzte Wechsel (Schluss):', ', '.join(f"{i.date()} {['Cash','Markt','IEF'][int(v)]}" for i, v in ch.items()))
diff = (out['TLT'][0] != out['IEF'][0]).loc['2004-10-01':]
print(f"Echte Daten ab 10/2004: Zustand verschieden an {diff.mean():.1%} der Tage")
# Ein Jahr nach Signal-Variante: Wechselzeitpunkte in den Anleihe-Zustand je Variante (2022-2026)
for name in ('TLT', 'IEF'):
    al = out[name][0].loc['2021-01-01':]
    ch = al[al.diff() != 0]
    print(f"   {name}: Wechsel seit 2021: " + ', '.join(f"{i.strftime('%d.%m.%y')} {['C','M','I'][int(v)]}" for i, v in ch.items()))

# ---------------- Teil B: Langzeit-Backtest (Studien-Motor) ----------------
cl = pd.read_excel('clev.xlsx', sheet_name='Ten-year Expected Chart')
cl.index = pd.to_datetime(cl.iloc[:, 0]); be = (cl.iloc[:, 1] + cl.iloc[:, 3]) / 100
be = be.reindex(CAL.union(be.index)).interpolate('time').reindex(CAL).ffill()
real = tnx - be
tips_proxy = (1 + (tnx.shift(1) / 252 - 7.5 * real.diff()).fillna(0)).cumprod()
TIPS_LONG = splice(tips_proxy, s('VIPSX'), s('TIP'))
SPX = P['SPTR']
FEE = {'SPX': 0.0307, 'B710': 0.0086}             # am echten Produkt kalibrierte Restkosten (STUDIE.md, 22.11.2026)
R = pd.DataFrame({'SPX': lev3('SPTR', FEE['SPX']), 'B710': lev3('B710', FEE['B710']), 'CASH': rf})
SIGNALS = {'TLT (heute)': P['TLT'],                                  # VUSTX bis 07/2002, dann TLT
           'IEF': P['B710'],                                         # 10j-Treasury aus ^TNX bis 07/2002, dann IEF
           'IEF (vor 2002 VFITX)': splice(s('VFITX'), s('IEF'))}    # Gegenprobe mit echtem Fonds vor 2002

def targets(spx, tips, bond, S=265, T=165, L=200):
    a = (spx > spx.rolling(S).mean()) & (tips > tips.rolling(T).mean())
    b = (tips < tips.rolling(T).mean()) & (bond > bond.rolling(L).mean())
    return np.where(a, 1, np.where(b, 2, 0))

def machine(tg, cool=10):
    cur, frozen, o = 0, -1, np.zeros(len(tg), int)
    for i, t in enumerate(tg):
        if t != cur and i > frozen:
            cur, frozen = t, i + cool
        o[i] = cur
    return o

def rets(state):
    st = pd.Series(state, index=CAL).shift(2)                         # Schluss i -> Handel i+1 -> Rendite ab i+2
    r = np.select([st.values == 1, st.values == 2], [R['SPX'].values, R['B710'].values], R['CASH'].values)
    sw = st.diff().fillna(0).values != 0
    tc = np.where(sw, 0.001 * np.where((st.shift(1).values == 0) | (st.values == 0), 1, 2), 0)
    return pd.Series(r - tc, index=CAL), st

res, sts = {}, {}
for k, sig in SIGNALS.items():
    res[k], sts[k] = rets(machine(targets(SPX, TIPS_LONG, sig)))
pd.to_pickle((res, sts), 'tips_res.pkl')

def tab(start, end=None, keys=None):
    rows = {}
    for k in keys or res:
        rows[k] = kz.full(res[k].loc[start:end], rf, sts[k].loc[start:end], 2)
    return pd.DataFrame(rows)

pd.set_option('display.width', 220)
FMT = {'CAGR': '{:.2%}', 'Vola': '{:.1%}', 'Sharpe': '{:.3f}', 'Sortino': '{:.3f}', 'MaxDD': '{:.1%}', 'Calmar': '{:.3f}',
       'Ulcer': '{:.1%}', 'UPI': '{:.2f}', 'LongestDD_J': '{:.1f}', 'WorstYear': '{:.1%}', 'BestYear': '{:.1%}',
       'PosYears': '{:.0%}', 'WorstMonth': '{:.1%}', 'PosMonths': '{:.1%}', 'Skew': '{:.2f}', 'VaR95_d': '{:.2%}',
       'Multiple': '{:,.0f}', 'AnteilAnleihe': '{:.1%}', 'WechselProJahr': '{:.2f}'}
def show(t, title):
    print('\n### ' + title)
    print(t.apply(lambda c: [FMT[i].format(v) for i, v in c.items()]).to_string())

show(tab('1988-01-01'), 'levTipsRegime 1988-01 bis 2026-12-14 (TIPS vor 2001 Ersatz, Anleihe-Signal vor 2002 Ersatz)')
show(tab('2004-10-01'), 'levTipsRegime 2004-10 bis 2026-12-14 (alles echte Yahoo-Reihen TIP/TLT/IEF)')
for a_, b_ in (('1988', '1999'), ('2000', '2009'), ('2010', '2019'), ('2020', '2026')):
    t = tab(a_, b_)
    print(f"{a_}-{b_}: " + ' | '.join(f"{k}: CAGR {t[k]['CAGR']:.1%} Sharpe {t[k]['Sharpe']:.2f} MaxDD {t[k]['MaxDD']:.0%}" for k in t))
y = pd.DataFrame({k: (1 + v.loc['1988':]).groupby(v.loc['1988':].index.year).prod() - 1 for k, v in res.items()})
y['Diff IEF-TLT'] = y['IEF'] - y['TLT (heute)']
print('\nJahre mit Unterschied > 1 Pp (IEF minus TLT):')
print(y[y['Diff IEF-TLT'].abs() > 0.01].map(lambda v: f'{v:+.1%}').to_string())
print(f"Jahre IEF besser: {(y['Diff IEF-TLT'] > 0.001).sum()}, TLT besser: {(y['Diff IEF-TLT'] < -0.001).sum()}, gleich: {(y['Diff IEF-TLT'].abs() <= 0.001).sum()}")
for st_ in ('1988-01-01', '2004-10-01'):
    bb = kz.boot(res['TLT (heute)'].loc[st_:], res['IEF'].loc[st_:], rf)
    print(f"\nBootstrap ab {st_[:7]} (2000 Ziehungen, Bloecke ~63 Tage), IEF minus TLT:")
    for k, v in bb.items():
        print(f"  {k}: Mittel {v['mittel']:+.4f}, 90-%-Band [{v['lo']:+.4f}, {v['hi']:+.4f}], P(IEF besser) {v['P_B_besser']:.0%}")
dd = (sts['TLT (heute)'] != sts['IEF']).loc['1988':]
print(f"\nZustand verschieden an {dd.mean():.1%} der Tage (1988+)")
