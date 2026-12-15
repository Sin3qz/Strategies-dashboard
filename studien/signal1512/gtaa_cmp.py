"""levGTAA: Anleihe-Signal TLT (heute) vs. IEF; Invest in beiden Faellen 3x IEF. Aktuelle Regel: SMA35 > SMA125..225,
MoM 1/3/6/12 + 3/6/12, Platz 1 40 % / Platz 2 60 % (einzeln 50 %), Vol-Target 55 % (42/63/84 Tage), Handel am
1. Handelstag des Folgemonats. Studien-Motor festlegung2911/levgtaa_indep (unabhaengig vom Bot), sonst alles gleich."""
import os, sys
os.environ['RAW_PKL'] = 'raw_1412.pkl'
from common import *
import kz

A = ['NDX', 'BTC', 'B710', 'GOLD']
FEE = {'NDX': 0.0165, 'B710': 0.0086, 'GOLD': 0.0422}      # am echten Produkt kalibrierte Restkosten (STUDIE.md 22.11.)
RET = pd.DataFrame({'NDX': lev3('NDX', FEE['NDX']), 'BTC': P['BTC'].pct_change(), 'B710': lev3('B710', FEE['B710']),
                    'GOLD': lev3('GOLD', FEE['GOLD'])})
SIGNALS = {'TLT (heute)': P['TLT'], 'IEF': P['B710'], 'IEF (vor 2002 VFITX)': splice(s('VFITX'), s('IEF'))}
LS = list(range(125, 226)); RK = [(1, 3, 6, 12), (3, 6, 12)]


def engine(bond_sig, with_btc=True):
    sig = {'NDX': P['NDX'], 'BTC': P['BTC'] if with_btc else P['BTC'] * np.nan, 'B710': bond_sig, 'GOLD': P['GOLD']}
    px = pd.DataFrame({a: sig[a] for a in A}).loc['1985-10-01':]
    idx = px.index
    R = RET.reindex(idx).copy(); R['CASH'] = rf.reindex(idx)
    if not with_btc:
        R['BTC'] = 0.0
    sma = {n: px.rolling(n, min_periods=n).mean().values for n in [35] + LS}
    W = 0
    for months in RK:
        M = np.stack([px.pct_change(21 * m).values for m in months]).mean(0)
        order = np.argsort(-np.nan_to_num(M, nan=-9), 1); Wr = 0
        for L in LS:
            elig = (M > 0) & (sma[35] > sma[L])
            e = np.take_along_axis(elig, order, 1); place = np.cumsum(e, 1) * e; n = e.sum(1, keepdims=True)
            ws = np.where(place == 1, np.where(n == 1, 0.5, 0.40), 0) + np.where(place == 2, 0.60, 0)
            w = np.zeros_like(ws); np.put_along_axis(w, order, ws, 1); Wr = Wr + w
        W = W + Wr / len(LS)
    W = W / len(RK)
    Rl = R[A].fillna(0); f = 0
    for nwin in (42, 63, 84):
        C = Rl.rolling(nwin).cov().values.reshape(len(idx), len(A), len(A))
        v = np.sqrt(np.einsum('ti,tij,tj->t', W, C, W) * 252)
        f = f + np.minimum(1, np.where(v > 0, 0.55 / np.where(v > 0, v, 1), 1))
    W = W * (f / 3)[:, None]
    me_pos = idx.get_indexer(pd.Index(month_ends(idx)))[:-1]
    out = {}
    for k in range(21):                                   # k = 0: echter Zeitplan (letzter Handelstag), 1..20: Tranchen
        days = idx[me_pos - k]; days = days[days >= pd.Timestamp('1987-11-15')]
        tg = {d: np.hstack([W[idx.get_loc(d)], 1 - W[idx.get_loc(d)].sum()])[None, :] for d in days}
        r = simulate(R[A + ['CASH']], tg)[0].loc['1988-01-01':]
        out[k] = r
    Wd = pd.DataFrame(W, index=idx, columns=A)
    return out, Wd


res, wts = {}, {}
for name, sig in SIGNALS.items():
    res[name], wts[name] = engine(sig)
pd.to_pickle((res, wts), 'gtaa_res.pkl')

FMT = {'CAGR': '{:.2%}', 'Vola': '{:.1%}', 'Sharpe': '{:.3f}', 'Sortino': '{:.3f}', 'MaxDD': '{:.1%}', 'Calmar': '{:.3f}',
       'Ulcer': '{:.1%}', 'UPI': '{:.2f}', 'LongestDD_J': '{:.1f}', 'WorstYear': '{:.1%}', 'BestYear': '{:.1%}',
       'PosYears': '{:.0%}', 'WorstMonth': '{:.1%}', 'PosMonths': '{:.1%}', 'Skew': '{:.2f}', 'VaR95_d': '{:.2%}',
       'Multiple': '{:,.0f}', 'AnteilAnleihe': '{:.1%}'}


def tab(start, end=None, k=0):
    rows = {}
    for name in res:
        m = kz.full(res[name][k].loc[start:end], rf)
        # mittleres Anleihe-Gewicht an den Monatsentscheidungen (nach Vol-Target)
        w = wts[name]['B710'].loc[start:end]; me = pd.Index(month_ends(w.index))
        m['AnteilAnleihe'] = w.reindex(me).mean()
        rows[name] = m
    return pd.DataFrame(rows)


def show(t, title):
    print('\n### ' + title)
    print(t.apply(lambda c: [FMT[i].format(v) for i, v in c.items()]).to_string())


show(tab('1988-01-01'), 'levGTAA 1988-01 bis 2026-12-14, echter Zeitplan (Handel nach Monatsletztem); Anleihe-Signal vor 2002 Ersatz')
show(tab('2004-01-01'), 'levGTAA 2004-01 bis 2026-12-14 (echte TLT/IEF-Reihen fuer das Signal)')
# Mittel ueber 21 Entscheidungstage (Tranchen)
for st in ('1988-01-01', '2004-01-01'):
    line = []
    for name in res:
        ms = [kz.full(res[name][k].loc[st:], rf) for k in range(21)]
        line.append(f"{name}: CAGR {np.mean([m['CAGR'] for m in ms]):.2%} Sharpe {np.mean([m['Sharpe'] for m in ms]):.3f} "
                    f"MaxDD Mittel {np.mean([m['MaxDD'] for m in ms]):.1%} / schlechteste {np.min([m['MaxDD'] for m in ms]):.1%}")
    print(f"\n21 Tranchen ab {st[:7]}: " + ' | '.join(line))
    shd = [kz.full(res['IEF'][k].loc[st:], rf)['Sharpe'] - kz.full(res['TLT (heute)'][k].loc[st:], rf)['Sharpe'] for k in range(21)]
    print(f"   Sharpe IEF minus TLT je Tranche: Mittel {np.mean(shd):+.3f}, IEF besser in {sum(x > 0 for x in shd)} von 21")
for a_, b_ in (('1988', '1999'), ('2000', '2009'), ('2010', '2019'), ('2020', '2026')):
    t = tab(a_, b_)
    print(f"{a_}-{b_}: " + ' | '.join(f"{k}: CAGR {t[k]['CAGR']:.1%} Sharpe {t[k]['Sharpe']:.2f} MaxDD {t[k]['MaxDD']:.0%}" for k in t))
r0 = {k: v[0] for k, v in res.items()}
y = pd.DataFrame({k: (1 + v).groupby(v.index.year).prod() - 1 for k, v in r0.items()})
y['Diff IEF-TLT'] = y['IEF'] - y['TLT (heute)']
print('\nJahre mit Unterschied > 2 Pp (IEF minus TLT):')
print(y[y['Diff IEF-TLT'].abs() > 0.02].map(lambda v: f'{v:+.1%}').to_string())
print(f"Jahre IEF besser: {(y['Diff IEF-TLT'] > 0.001).sum()}, TLT besser: {(y['Diff IEF-TLT'] < -0.001).sum()}, gleich: {(y['Diff IEF-TLT'].abs() <= 0.001).sum()}")
for st in ('1988-01-01', '2004-01-01'):
    bb = kz.boot(r0['TLT (heute)'].loc[st:], r0['IEF'].loc[st:], rf)
    print(f"\nBootstrap ab {st[:7]}, IEF minus TLT:")
    for k, v in bb.items():
        print(f"  {k}: Mittel {v['mittel']:+.4f}, 90-%-Band [{v['lo']:+.4f}, {v['hi']:+.4f}], P(IEF besser) {v['P_B_besser']:.0%}")
# Ohne Bitcoin (Gegenprobe, da Bitcoin erst ab 2014 und stark dominierend)
nb = {name: engine(sig, with_btc=False)[0][0] for name, sig in list(SIGNALS.items())[:2]}
for st in ('1988-01-01', '2004-01-01'):
    print(f"Ohne Bitcoin ab {st[:7]}: " + ' | '.join(f"{k}: CAGR {kz.full(v.loc[st:], rf)['CAGR']:.2%} Sharpe {kz.full(v.loc[st:], rf)['Sharpe']:.3f} MaxDD {kz.full(v.loc[st:], rf)['MaxDD']:.1%}" for k, v in nb.items()))
# Monatsentscheidungen: wie oft unterscheidet sich das Anleihe-Gewicht?
me = pd.Index(month_ends(wts['IEF'].index)); me = me[me >= '1988-01-01']
wt, wi = wts['TLT (heute)']['B710'].reindex(me), wts['IEF']['B710'].reindex(me)
print(f"\nMonatsentscheidungen 1988+: {len(me)}; Anleihe-Gewicht verschieden (>1 Pp) in {((wt - wi).abs() > 0.01).mean():.0%}; "
      f"Anleihe dabei: TLT-Signal {(wt > 0.01).mean():.0%}, IEF-Signal {(wi > 0.01).mean():.0%} der Monate")
# heutige Vorschau (Schluss 14.12.) und letzte Monatsentscheidung (30.11.)
for name in ('TLT (heute)', 'IEF'):
    for d in ('2026-11-30', '2026-12-14'):
        w = wts[name].loc[d]
        print(f"{name} Schluss {d}: " + ', '.join(f"{a} {w[a]:.1%}" for a in A) + f", Cash {1 - w.sum():.1%}")
