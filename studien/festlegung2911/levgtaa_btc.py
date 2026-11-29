"""These pruefen: Ist SMA kurz bis 100 nur wegen Bitcoin gleichwertig? levGTAA mit/ohne BTC, BTC-Quote je S, Einzel-Trendfilter je Baustein."""
import levgtaa_indep as G
from levgtaa_indep import *
from boot import tranche, boot

SS = [1, 10, 20, 30, 40, 50, 60, 75, 100]
NEW = [(1, 3, 6, 12), (3, 6, 12)]; band = list(range(125, 226))

def weights_ex(S, Ls, rk_sets, excl=(), tilt=(0.40, 0.60)):
    keep = np.array([a not in excl for a in A])
    Wsum = 0
    for months in rk_sets:
        M = momf(months); M[:, ~keep] = np.nan
        order = np.argsort(-np.nan_to_num(M, nan=-9), 1); Wr = 0
        for L in Ls:
            elig = (M > 0) & (sma[S] > sma[L])
            e = np.take_along_axis(elig, order, 1); place = np.cumsum(e, 1) * e; n = e.sum(1, keepdims=True)
            ws = np.where(place == 1, np.where(n == 1, 0.5, tilt[0]), 0) + np.where(place == 2, tilt[1], 0)
            w = np.zeros_like(ws); np.put_along_axis(w, order, ws, 1); Wr = Wr + w
        Wsum = Wsum + Wr / len(Ls)
    return Wsum / len(rk_sets)

def run_W(named_W, start='1988-01-01'):
    res = {}
    for k in range(21):
        days = idx[me_pos - k]; days = days[days >= pd.Timestamp(start) - pd.Timedelta(days=40)]
        tg = {}
        for d in days:
            i = idx.get_loc(d); Wd = np.stack([W[i] for _, W in named_W]); tg[d] = np.hstack([Wd, 1 - Wd.sum(1, keepdims=True)])
        out = simulate(R, tg)
        for j, (nm, _) in enumerate(named_W):
            res.setdefault(nm, {})[k] = out[j].loc[start:]
    return {k: tranche(v) for k, v in res.items()}

def line(lab, r, a=None, b=None):
    m = metrics(r, a, b)
    return f"{lab:34s} Sharpe {m['Sharpe']:.3f}  CAGR {m['CAGR']*100:5.1f} %  MaxDD {m['MaxDD']*100:4.0f} %"

if __name__ == '__main__':
    # 1) ohne Bitcoin, ganze Historie
    Wno = [(f'S{S}', vt(weights_ex(S, band, NEW, excl=('BTC',)))) for S in SS]
    Wbt = [(f'S{S}', vt(weights_ex(S, band, NEW))) for S in SS]
    rno = run_W(Wno); rbt = run_W(Wbt)
    print('1) levGTAA OHNE Bitcoin (Nasdaq, UST, Gold), 1988-2026, Mittel 21 Entscheidungstage')
    for S in SS:
        r = rno[f'S{S}']; ph = [round(metrics(r, a, b)['Sharpe'], 2) for a, b in [('1988', '1999'), ('2000', '2012'), ('2013', '2026')]]
        print('  ' + line(f'S{S}', r) + f'  | Phasen 88-99/00-12/13-26 {ph}')
    print('\n2) Bitcoin-Zeit 10/2015-11/2026: mit vs. ohne Bitcoin; Ø BTC-Quote')
    for S in SS:
        W = dict(Wbt)[f'S{S}']; d = idx[me_pos]; d = d[d >= '2015-10-01']
        btc = W[idx.get_indexer(d), A.index('BTC')].mean()
        print(f"  S{S:<4d} mit BTC: {line('', rbt[f'S{S}'], '2015-10-01')[35:]} | ohne BTC: {line('', rno[f'S{S}'], '2015-10-01')[35:]} | Ø BTC-Quote {btc*100:4.1f} %")
    # Signifikanz ohne BTC: S50 gegen Nachbarn
    print('\n   Bootstrap ohne BTC, 1988-2026 (S50 minus X):')
    for S in [20, 30, 40, 75, 100]:
        o, se, _ = boot(rno['S50'], rno[f'S{S}']); print(f'   S50 - S{S}: Sharpe {o:+.3f} (SE {se:.3f})')
    # 3) Einzel-Trendfilter je Baustein: 3x Baustein, wenn SMA_S > SMA_L (Mittel ueber L 125-225), sonst Cash; monatlich
    print('\n3) Trendfilter allein je Baustein (3x gehebelt, Quote = Anteil der L mit SMA_S > SMA_L, sonst Cash), 1988-2026')
    for a in ['NDX', 'B710', 'GOLD']:
        j = A.index(a); named = []
        for S in SS:
            W = np.zeros((len(idx), len(A)))
            W[:, j] = np.mean([(sma[S][:, j] > sma[L][:, j]) for L in band], 0)
            named.append((f'S{S}', W))
        rr = run_W(named)
        print('  ' + a + ': ' + ' | '.join(f"S{S} {metrics(rr[f'S{S}'])['Sharpe']:.2f}/{metrics(rr[f'S{S}'])['MaxDD']*100:.0f}%" for S in SS))
