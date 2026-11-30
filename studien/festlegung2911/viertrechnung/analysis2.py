import os, sys, numpy as np, pandas as pd
from ofit import *
H = os.path.dirname(os.path.abspath(__file__))
X = pd.read_pickle(os.path.join(H, 'px.pkl')); RF = (X['^IRX'] / 100 / 252)
which = sys.argv[1]
pd.set_option('display.width', 250)

def report(name, keys, M, start, periods, cand, scale, cands, wf_first, wf_min):
    M = M.loc[start:]; idx = M.index; rfv = RF.reindex(idx).ffill().fillna(0).values; Mv = M.values
    A = nb_matrix(keys, scale); K = {k: i for i, k in enumerate(keys)}
    ok = np.array([cand(k) for k in keys])
    sh = sharpe_cols(Mv, rfv); sm = A @ sh
    ps = [sharpe_cols(Mv[(idx >= a) & (idx <= b)], rfv[(idx >= a) & (idx <= b)]) for a, b in periods]
    jmm, reg = sel_minimax(ps, keys, A, cand)
    jpl, c, pl = plateau_center(sm, keys, cand=cand)
    jb = sel_best(sh, keys, A, cand)
    print(f'\n===== {name}, {start[:4]}-2026, {ok.sum()} Kandidaten =====')
    print(f'Einzelbester: {keys[jb]} | Plateau-Mitte: {c.round(1)} -> {keys[jpl]} | Minimax-Regret (5 Phasen, geglaettet): {keys[jmm]} (max. Regret {reg[jmm]:.3f})')
    rows = []
    for lab, k in cands + [('Einzelbester', keys[jb]), ('Minimax-Regret', keys[jmm])]:
        j = K[k]; p = perf(Mv[:, j], rfv)
        rows.append(dict(Variante=f'{lab} {k}', Sharpe=p['Sharpe'], Sharpe_glatt=sm[j], Sortino=p['Sortino'], CAGR=p['CAGR'], MaxDD=p['MaxDD'],
                         Calmar=p['Calmar'], schwaechste_Phase=min(x[j] for x in ps), max_Regret=reg[j],
                         Rang_glatt=int((sm[ok] > sm[j]).sum()) + 1, im_Plateau=bool(pl[j])))
    print(pd.DataFrame(rows).set_index('Variante').round(3).to_string())
    print(f'Phasen: {[f"{a[:4]}-{b[:4]}" for a, b in periods]}')
    for lab, k in cands:
        print(f'   {lab:12s} {[round(x[K[k]], 2) for x in ps]}')
    # CSCV / PBO
    cs = cscv(Mv, rfv, keys, A, cand=cand)
    for k, v in cs.items():
        print(f'CSCV {k:15s}: PBO {v["PBO"]:.2f} | mittlerer OOS-Rang {v["Rang"]:.2f} (0,5 = Zufall) | OOS-Sharpe ggue. Median {v["Vorsprung"]:+.3f}')
    # Walk-Forward
    for sel in ('plateau', 'best'):
        wf, picks = walk_forward(Mv, rfv, idx, keys, A, wf_first, sel, cand, wf_min)
        m = ~np.isnan(wf.values)
        fixed = {lab: sharpe_cols(Mv[m][:, [K[k]]], rfv[m])[0] for lab, k in cands}
        ens = sharpe_cols(Mv[m][:, ok].mean(1, keepdims=True), rfv[m])[0]
        allm = np.nanmean(sharpe_cols(Mv[m][:, ok], rfv[m]))
        print(f'Walk-Forward ({sel}) {idx[m][0].year}-2026: Sharpe {sharpe_cols(wf.values[m][:, None], rfv[m])[0]:.3f} | fest: '
              + ', '.join(f'{l} {v:.3f}' for l, v in fixed.items()) + f' | Mittel aller {allm:.3f} | Ensemble aller {ens:.3f}')
        print('   Wahl je Jahr: ' + ' '.join(f"{y % 100:02d}:{p[0]}/{p[1]}" for y, p in list(picks.items())[::2]))
    # Deflated Sharpe
    ntr = ok.sum(); neff = eff_trials(Mv[:, ok][:, ::max(1, ok.sum() // 300)])
    for lab, k in cands:
        d1, s, s0 = deflated_sharpe(Mv[:, K[k]], rfv, sh[ok] / np.sqrt(252), ntr)
        d2, _, s0e = deflated_sharpe(Mv[:, K[k]], rfv, sh[ok] / np.sqrt(252), int(round(neff)))
        print(f'Deflated Sharpe {lab:12s}: Sharpe {s:.3f}; Erwartungswert des Besten aus {ntr} Zufallsversuchen {s0:.3f} -> DSR {d1:.3f} | '
              f'mit {neff:.0f} effektiven Versuchen: Schwelle {s0e:.3f}, DSR {d2:.3f}')

if which == 'tips':
    keys, M = pd.read_pickle(os.path.join(H, 'tips2_returns.pkl'))
    cand = lambda k: 170 <= k[0] <= 300 and 100 <= k[1] <= 260
    cands = [('alt 280/220', (280, 220)), ('Zw. 225/180', (225, 180)), ('neu 260/160', (260, 160)), ('oberer Huegel', (265, 210))]
    per = [('1993-01-01', '1999-12-31'), ('2000-01-01', '2006-12-31'), ('2007-01-01', '2013-12-31'), ('2014-01-01', '2019-12-31'), ('2020-01-01', '2026-11-27')]
    report('levTipsRegime (TIPS vor 2001 Ersatz)', keys, M, '1993-01-01', per, cand, (20, 20), cands, 2003, 10)
    per2 = [('2001-10-01', '2006-12-31'), ('2007-01-01', '2011-12-31'), ('2012-01-01', '2016-12-31'), ('2017-01-01', '2021-12-31'), ('2022-01-01', '2026-11-27')]
    report('levTipsRegime nur echte TIPS', keys, M, '2001-10-01', per2, cand, (20, 20), cands, 2009, 7)
else:
    res = pd.read_pickle(os.path.join(H, 'gtaa2_returns.pkl'))
    cands = [('alt 8/150', (8, 150)), ('Zw. 15/160', (15, 160)), ('20/160', (20, 160)), ('neu 10/170', (10, 170))]
    cand = lambda k: True
    keys, M = res[1]
    report('1xGTAA Ersatzindizes', keys, M, '1996-07-01', [('1996-07-01', '2001-12-31'), ('2002-01-01', '2007-12-31'), ('2008-01-01', '2013-12-31'), ('2014-01-01', '2019-12-31'), ('2020-01-01', '2026-11-27')],
           cand, (2.5, 20), cands, 2005, 8)
    keys, M = res[2]
    report('1xGTAA echte ETFs', keys, M, '2013-01-01', [('2013-01-01', '2015-12-31'), ('2016-01-01', '2018-12-31'), ('2019-01-01', '2021-12-31'), ('2022-01-01', '2024-12-31'), ('2025-01-01', '2026-11-27')],
           cand, (2.5, 20), cands, 2018, 5)
