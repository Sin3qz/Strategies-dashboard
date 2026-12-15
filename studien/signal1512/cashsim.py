"""levTips: wikifolio-Gebuehren aus dem Cash. Wie weit reicht ein Puffer b, wie oft muss der Cash-Waechter eingreifen,
wie oft wird Cash negativ? Strategie-Tagesrenditen (TLT-Signal, 3x Produkte, kalibrierte Kosten) aus tips_cmp."""
import numpy as np, pandas as pd, math
res, sts = pd.read_pickle('tips_res.pkl')
FC, FP = 0.0095, 0.05
Q95_1M, Q2 = 0.17046, 0.04911          # perf_stats levtips: hoechster Stand in 21 Tagen (q95), in 2 Tagen (q95)
def rule(gap):                          # Rechner/cashwatch: reserve()
    need = 1/(1+gap)-1 if gap < 0 else 0
    return min(0.01, max(0, math.ceil((FC/12 + FP*max(0, Q95_1M-need))*2000)/2000 + 0.0005))
def need2(gap):
    need = 1/(1+gap)-1 if gap < 0 else 0
    return 4*FC/365 + FP*max(0, Q2-need)
def sim(r, st, target, watcher=True, start='2004-10-01'):
    r = r.loc[start:]; st = st.reindex(r.index)
    trade = (st != st.shift()).shift(1, fill_value=False).values      # Handelstag = Tag nach Signalwechsel
    units = 1000.0; V = 100000.0; hwm = 100.0
    b0 = target(0); C = b0*V; R = V-C
    neg_days = 0; neg_ep = 0; was_neg = False; wtops = 0; refills = 0; csum = 0; minc = 1; pending = False; years = len(r)/252
    for i, x in enumerate(r.values):
        I = (R+C)/units; gap = min(0, I/hwm-1)
        if trade[i] or pending:                                        # auffuellen zum Kurs des Handelstags
            Vt = R+C; tc = target(gap)*Vt; R -= tc-C; C = tc; refills += 1; pending = False
        R *= 1+x
        C -= FC/252*(R+C)
        I = (R+C)/units
        if I > hwm:
            fee = FP*(I-hwm)*units; C -= fee; hwm = (R+C)/units
        c = C/(R+C); csum += c; minc = min(minc, c)
        if c < 0: neg_days += 1; neg_ep += (not was_neg); was_neg = True
        else: was_neg = False
        if watcher and c < need2(min(0, (R+C)/units/hwm-1)) and not trade[min(i+1, len(trade)-1)]:
            pending = True; wtops += 1
    return dict(avg_cash=csum/len(r), min_cash=minc, neg_episodes=neg_ep, neg_days=neg_days,
                waechter_auffuellen_pa=wtops/years, auffuellen_pa=refills/years)
rows = {}
for start in ('1988-01-01', '2004-10-01'):
    r, st = res['TLT (heute)'], sts['TLT (heute)']
    for name, tg in [('Regel (an HWM 1 %)', rule), ('fest 0,5 %', lambda g: 0.005), ('fest 0,75 %', lambda g: 0.0075),
                     ('fest 1 %', lambda g: 0.01), ('fest 1,5 %', lambda g: 0.015)]:
        for w in (False, True):
            rows[(start[:4], name, 'mit Waechter' if w else 'nur bei Signalwechsel')] = sim(r, st, tg, w, start)
t = pd.DataFrame(rows).T
pd.set_option('display.width', 200)
print(t.to_string(float_format=lambda v: f'{v:.4f}'))
# Ab heute: 0,77 % Cash an der HWM, nur Waechter bis zum naechsten Wechsel: Tage bis zur ersten Waechter-Warnung
r, st = res['TLT (heute)'].loc['1988':], sts['TLT (heute)'].loc['1988':]
sw = (st != st.shift()).values; idx = r.index
out = []
for i0 in range(0, len(r)-300, 5):
    if st.iloc[i0] != 'IEF': continue
    C, R, units, hwm = 770.0, 99230.0, 1000.0, 100.0
    d = None
    for j in range(i0+1, min(len(r), i0+260)):
        if sw[j]: d = ('Wechsel', j-i0); break
        R *= 1+r.values[j]; C -= FC/252*(R+C); I = (R+C)/units
        if I > hwm: C -= FP*(I-hwm)*units; hwm = (R+C)/units
        if C/(R+C) < need2(min(0, (R+C)/units/hwm-1)): d = ('Waechter', j-i0); break
    out.append(d or ('>1 Jahr', 260))
o = pd.DataFrame(out, columns=['was', 'tage'])
print('\nStart im Zustand 3x IEF an der HWM mit 0,77 % Cash (1988+, alle 5 Tage ein Start):')
print(o.groupby('was').tage.describe())
