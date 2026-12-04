"""Auswertung von basket.py: Kennzahlen je Fenster, Korb und Variante (Nachbarschafts-Mittel), gepaarter Block-Bootstrap."""
import os, numpy as np, pandas as pd
import basket as B
H = os.path.dirname(os.path.abspath(__file__))
res = pd.read_pickle(os.path.join(H, 'basket_res.pkl'))
END = '2026-11-27'
rng0 = 7

def boot(M, rf, nb=1000, seed=0):
    rng = np.random.default_rng(seed); n = len(rf); out = []
    for _ in range(nb):
        ix = B.stationary_idx(n, 126, rng); out.append(B.sh(M[ix], rf[ix][:, None]))
    return np.array(out)

for w, (st, ev, bks) in B.WIN.items():
    print(f'\n===== Fenster {w}: Auswertung {ev[:7]} bis 11/2026 =====')
    keys = [(w, b, v) for b in bks for v in B.V]
    nbM = pd.concat({k: res[k][0] for k in keys}, axis=1).loc[ev:END]
    ptM = pd.concat({k: res[k][1] for k in keys}, axis=1).loc[ev:END]
    nbM = nbM.dropna(); ptM = ptM.reindex(nbM.index)
    rf = B.eur_r.reindex(nbM.index).fillna(0)
    BS = boot(nbM.values, rf.values, seed=rng0)
    s0 = B.sh(nbM.values, rf.values[:, None]); col = {k: i for i, k in enumerate(nbM.columns)}
    # 1) Korbvergleich mit Variante A (Vorschlag) und B (Bot heute)
    print('-- Koerbe (Nachbarschaft S 8/10/12 x L 150/160/170; Punkt 10/160 in Klammern) --')
    ref = bks[0] if w != 'alle vier (ab 11/2008)' else 'Bot: EM Small + EMU Value'
    for b in bks:
        vA = list(B.V)[0]; k = (w, b, vA); st_ = B.stats(nbM[k], rf); sp = B.stats(ptM[k], rf)
        line = (f'{b:40s} CAGR {st_["CAGR"]*100:5.2f} % | Vola {st_["Vola"]*100:5.2f} % | Sharpe {st_["Sharpe"]:.3f} ({sp["Sharpe"]:.3f}) | '
                f'Sortino {st_["Sortino"]:.3f} | MaxDD {st_["MaxDD"]*100:6.1f} %')
        if b != ref:
            d = BS[:, col[k]] - BS[:, col[(w, ref, vA)]]; d0 = s0[col[k]] - s0[col[(w, ref, vA)]]
            line += f' | gg. {ref[:12]}: {d0:+.3f} (z {d0/d.std():+.2f})'
        print(line)
    # Haelften
    h = len(nbM) // 2
    print('   Sharpe 1./2. Haelfte (Variante A): ' + ' | '.join(
        f'{b[:22]} {B.sh(nbM[(w, b, list(B.V)[0])].values[:h], rf.values[:h]):.2f}/{B.sh(nbM[(w, b, list(B.V)[0])].values[h:], rf.values[h:]):.2f}' for b in bks))
    # 2) Varianten je Korb gegen A
    for b in bks:
        print(f'-- Varianten, Korb {b} --')
        kA = (w, b, list(B.V)[0])
        for vn in B.V:
            k = (w, b, vn); st_ = B.stats(nbM[k], rf)
            line = f'   {vn:58s} CAGR {st_["CAGR"]*100:5.2f} % | Vola {st_["Vola"]*100:5.2f} % | Sharpe {st_["Sharpe"]:.3f} | MaxDD {st_["MaxDD"]*100:6.1f} %'
            if k != kA:
                d = BS[:, col[k]] - BS[:, col[kA]]; d0 = s0[col[k]] - s0[col[kA]]
                line += f' | {d0:+.3f} (z {d0/d.std():+.2f})'
            print(line)
