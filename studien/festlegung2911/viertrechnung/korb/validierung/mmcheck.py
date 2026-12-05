"""Geldmarkt im 1xGTAA-Korb: Signal der Huerde, gehaltenes Produkt fuer Baustein und leere Plaetze."""
import numpy as np, pandas as pd, validate as V
B = V.B
def build(bk, st, v):
    em, eu = B.BASKETS[bk]; names = ['NDX', em, eu, 'BOND', 'GOLD', 'COM']
    usd = pd.DataFrame({k: B.A[k] for k in names}).loc[st:]
    fx = B.fx.loc[st:]; hr = usd.div(fx, axis=0).pct_change()
    usdmm_e = (B.usdmm / B.fx).pct_change().loc[st:]; xeon = B.eur_r.loc[st:]
    sigcur, hurdle, slot, empty = v
    sig = usd.copy() if sigcur == 'USD' else usd.div(fx, axis=0)
    if hurdle == 'BIL':
        sig['H'] = B.usdmm.loc[st:] if sigcur == 'USD' else (B.usdmm / B.fx).loc[st:]
    elif hurdle == 'EURMM':
        sig['H'] = (B.eurmm * B.fx).loc[st:] if sigcur == 'USD' else B.eurmm.loc[st:]
    if hurdle:
        hr['H'] = {'XEON': xeon, 'USDMM': usdmm_e}[slot]
    hr['CASH'] = {'XEON': xeon, 'USDMM': usdmm_e}[empty]
    ok = sig.notna().all(axis=1)
    return sig[ok], hr[ok]
VAR = {'A  final: Signal USD, Huerde BIL, Baustein+Cash in XEON': ('USD', 'BIL', 'XEON', 'XEON', False),
       "A' wie A, Baustein = Cash (keine Scheinwechsel)": ('USD', 'BIL', 'XEON', 'XEON', True),
       'B  wie A, aber gehalten USD-Geldmarkt (bis 11/2026)': ('USD', 'BIL', 'USDMM', 'USDMM', False),
       'C  Baustein USD-Geldmarkt, leere Plaetze XEON': ('USD', 'BIL', 'USDMM', 'XEON', False),
       'D  ohne Geldmarkt-Baustein (6 Bausteine), Cash XEON': ('USD', None, None, 'XEON', False),
       'E  Huerde = Euro-Zins (in USD gerechnet), XEON': ('USD', 'EURMM', 'XEON', 'XEON', False),
       'F  alle Signale in EUR, Huerde Euro-Zins, XEON': ('EUR', 'EURMM', 'XEON', 'XEON', False)}
WIN = [('1997-2026, Proxy-Korb', 'EM breit + EMU Value', '1996-01-02', '1997-01-02'),
       ('11/2008-2026, Bot-Korb', 'Bot: EM Small + EMU Value', '2007-11-05', '2008-11-03'),
       ('12/2014-2026, Bot-Korb (Zeitraum echte Produkte)', 'Bot: EM Small + EMU Value', '2007-11-05', '2014-12-18')]
for w, bk, st, ev in WIN:
    print(f'\n===== {w} =====')
    res = {}
    for n, v in VAR.items():
        sig, hr = build(bk, st, v[:4]); hc = list(hr.columns).index('H') if 'H' in hr else None
        pt = V.engine(sig, hr, merge_mm=v[4], hcol=hc)
        nb = pd.concat([V.engine(sig, hr, S, L, merge_mm=v[4], hcol=hc)[0] for S, L in B.NB], axis=1).mean(axis=1)
        res[n] = (pt, nb.loc[ev:V.END])
    rf = B.eur_r.reindex(res[list(VAR)[0]][1].index).fillna(0)
    a_nb = res[list(VAR)[0]][1]
    for n, (pt, nb) in res.items():
        s = V.stats(nb, rf); sp = V.stats(pt[0].loc[ev:V.END], rf)
        line = f'{n:56s} Sharpe {s["Sharpe"]:.3f} (Punkt {sp["Sharpe"]:.3f}) | CAGR {s["CAGR"]*100:5.2f} % | Vola {s["Vola"]*100:4.1f} % | MaxDD {s["MaxDD"]*100:5.1f} % | {pt[2]:4.1f} Wechsel/J'
        if n != list(VAR)[0]:
            d0, z, p = V.boot_pair(nb.values, a_nb.reindex(nb.index).values, rf.values)
            line += f' | gg. A {d0:+.3f} (z {z:+.2f})'
        print(line)
    T = res[list(VAR)[0]][0][1].loc[ev:V.END]
    print(f'   Final A: Geldmarkt-Baustein belegt einen Platz an {(T["H"] > 0).mean()*100:.0f} % der Tage; '
          f'leere Plaetze (Cash) an {(T["CASH"] > 1e-9).mean()*100:.0f} %; Ø in XEON gesamt {(T["H"] + T["CASH"]).mean()*100:.0f} %; '
          f'100 % XEON an {((T["H"] + T["CASH"]) > 0.999).mean()*100:.0f} % der Tage')
