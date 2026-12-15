"""levTipsRegime: Cooldown beidseitig (Bot) vs. nur beim Aufstieg (Abstieg jederzeit, Vorschlag Yoshika) vs. nur beim Abstieg
(Aufstieg jederzeit) vs. ohne Cooldown. Risikoleiter: Cash < 3x IEF < Markt (3x S&P 500). Sonst alles wie der Bot:
S&P > SMA265 und TIP > SMA165 -> Markt; TIP < SMA165 und TLT > SMA200 -> 3x IEF; sonst Cash; Signal Schluss d, Handel d+1."""
import os, sys
os.environ['RAW_PKL'] = 'raw_1412.pkl'
sys.path.insert(0, '/home/user/levtipsregime-signalbot')
from common import *
from strategies import levspybits as B
import kz

exec(open('tips_cmp.py').read().split('(Studien-Motor) ----------------\n')[1].split('res, sts = {}, {}')[0])   # TIPS_LONG, R, targets, rets
RANK = np.array([0, 2, 1])                      # Code 0 Cash, 1 Markt, 2 IEF -> Rang auf der Risikoleiter

def machine_asym(tg, cool=10, lock_up=True, lock_down=True, reset_on_free=True):
    """Wie Bot-machine: nach einem Wechsel an Tag i sind i+1..i+cool gesperrt. lock_up/lock_down: ob die Sperre fuer
    Wechsel nach oben/unten gilt. reset_on_free: auch ein (erlaubter) Wechsel waehrend der Sperre startet die Sperre neu."""
    cur, frozen, o = 0, -1, np.zeros(len(tg), int)
    for i, t in enumerate(tg):
        t = int(t)
        if t != cur:
            up = RANK[t] > RANK[cur]
            free = i > frozen
            if free or (up and not lock_up) or (not up and not lock_down):
                cur = t
                if free or reset_on_free:
                    frozen = i + cool
        o[i] = cur
    return o

tg = targets(SPX, TIPS_LONG, P['TLT'])
# Pruefung 1: beidseitig == Bot-Code (levspybits.machine) auf denselben Zielen; ohne Sperre == Ziel selbst
assert (machine_asym(tg, 10) == B.machine(tg, 10)[0]).all() and (machine_asym(tg, 10) == machine(tg, 10)).all()
assert (machine_asym(tg, 10, False, False) == tg).all()
print('Pruefung: beidseitig = Bot-Code (identisch an allen', len(tg), 'Tagen); ohne Sperre = Zielsignal')

V = {'beidseitig (Bot)': (True, True), 'nur Aufstieg gesperrt (Yoshika)': (True, False),
     'nur Abstieg gesperrt': (False, True), 'ohne Cooldown': (False, False)}
res, sts = {}, {}
for k, (u, d) in V.items():
    res[k], sts[k] = rets(machine_asym(tg, 10, u, d))
# Variante: Abstieg waehrend der Sperre startet die Sperre nicht neu
res['nur Aufstieg gesperrt, ohne Neustart'], sts['nur Aufstieg gesperrt, ohne Neustart'] = rets(machine_asym(tg, 10, True, False, False))
pd.to_pickle((res, sts), 'cool_res.pkl')

FMT = {'CAGR': '{:.2%}', 'Vola': '{:.1%}', 'Sharpe': '{:.3f}', 'Sortino': '{:.3f}', 'MaxDD': '{:.1%}', 'Calmar': '{:.3f}',
       'Ulcer': '{:.1%}', 'UPI': '{:.2f}', 'LongestDD_J': '{:.1f}', 'WorstYear': '{:.1%}', 'BestYear': '{:.1%}',
       'PosYears': '{:.0%}', 'WorstMonth': '{:.1%}', 'PosMonths': '{:.1%}', 'Skew': '{:.2f}', 'VaR95_d': '{:.2%}',
       'Multiple': '{:,.0f}', 'AnteilAnleihe': '{:.1%}', 'WechselProJahr': '{:.2f}'}
pd.set_option('display.width', 250)
def tab(start, end=None, keys=None):
    return pd.DataFrame({k: kz.full(res[k].loc[start:end], rf, sts[k].loc[start:end], 2) for k in (keys or res)})
def show(t, title):
    print('\n### ' + title); print(t.apply(lambda c: [FMT[i].format(v) for i, v in c.items()]).to_string())
def extra(start, end=None):
    rows = {}
    for k in res:
        st = sts[k].loc[start:end]; ch = st[st.diff().fillna(0) != 0]
        pos = [st.index.get_loc(x) for x in ch.index]
        back = sum(1 for a, b in zip(pos, pos[1:]) if b - a <= 10 and ch.iloc[pos.index(b)] == st.iloc[a - 1])   # nach <=10 Tagen zurueck
        e = (1 + res[k].loc[start:end]).cumprod(); dd = e / e.cummax() - 1; t = dd.idxmin(); pk = e.loc[:t].idxmax()
        rows[k] = {'Wechsel': len(ch), 'davon binnen 10 Tagen zurueck': back, 'Anteil Markt': (st == 1).mean(), 'Anteil Cash': (st == 0).mean(),
                   'MaxDD von': pk.date(), 'MaxDD bis': t.date()}
    return pd.DataFrame(rows)

START = '1987-04-01'    # erster Tag mit allen drei Signalen (TLT-Ersatz VUSTX ab 05/1986 + 200 Tage); Crash 10/1987 inklusive
show(tab(START), f'levTipsRegime {START[:7]} bis 2026-12-14 (S&P vor 1988 Kursindex, TIPS/TLT vor 2001/2002 Ersatzreihen)')
print(extra(START).to_string())
show(tab('2004-10-01'), 'levTipsRegime 2004-10 bis 2026-12-14 (echte Reihen TIP/TLT)')
print(extra('2004-10-01').to_string())
print('\nTeilzeitraeume (CAGR / Sharpe / MaxDD):')
for a_, b_ in (('1987-04', '1999'), ('2000', '2009'), ('2010', '2019'), ('2020', '2026')):
    t = tab(a_, b_)
    print(f"{a_}-{b_}: " + ' | '.join(f"{k}: {t[k]['CAGR']:.1%} / {t[k]['Sharpe']:.2f} / {t[k]['MaxDD']:.0%}" for k in t))
print('\nKrisen (Rendite im Zeitraum):')
for nm, a_, b_ in (('Crash 1987', '1987-08-25', '1987-12-04'), ('Golfkrieg 1990', '1990-07-16', '1990-10-11'), ('Asien/LTCM 1998', '1998-07-17', '1998-10-08'),
                   ('Dotcom 2000-02', '2000-03-24', '2002-10-09'), ('Finanzkrise', '2007-10-09', '2009-03-09'), ('2011', '2011-04-29', '2011-10-03'),
                   ('Q4 2018', '2018-09-20', '2018-12-24'), ('Corona', '2020-02-19', '2020-03-23'), ('2022', '2022-01-03', '2022-10-12'), ('2025 Zoll', '2025-02-19', '2025-04-08')):
    print(f"  {nm:16s} " + ' | '.join(f"{k[:22]}: {(1 + res[k].loc[a_:b_]).prod() - 1:+.1%}" for k in res))
y = pd.DataFrame({k: (1 + v.loc[START:]).groupby(v.loc[START:].index.year).prod() - 1 for k, v in res.items()})
base = 'beidseitig (Bot)'
for k in res:
    if k == base: continue
    d = y[k] - y[base]
    print(f"\n{k} minus Bot je Jahr: besser in {(d > 0.001).sum()}, schlechter in {(d < -0.001).sum()}, gleich {(d.abs() <= 0.001).sum()}; "
          f"groesste: " + ', '.join(f"{i} {v:+.1%}" for i, v in d.reindex(d.abs().sort_values(ascending=False).index[:6]).items()))
for st_ in (START, '2004-10-01'):
    print(f"\nBootstrap ab {st_[:7]} (2000 Ziehungen, Bloecke ~63 Tage), Variante minus Bot:")
    for k in res:
        if k == base: continue
        bb = kz.boot(res[base].loc[st_:], res[k].loc[st_:], rf)
        print(f"  {k}: " + '; '.join(f"{m} {v['mittel']:+.3f} [{v['lo']:+.3f}, {v['hi']:+.3f}] P(besser) {v['P_B_besser']:.0%}" for m, v in bb.items()))
print('\nCooldown-Laenge (ab 1987-04): CAGR / Sharpe / MaxDD / Wechsel p. a.')
for c in (0, 3, 5, 10, 15, 20):
    line = []
    for k, (u, d) in V.items():
        if k == 'ohne Cooldown': continue
        r_, s_ = rets(machine_asym(tg, c, u, d)); m = kz.full(r_.loc[START:], rf, s_.loc[START:], 2)
        line.append(f"{k[:22]}: {m['CAGR']:.1%} / {m['Sharpe']:.3f} / {m['MaxDD']:.1%} / {m['WechselProJahr']:.1f}")
    print(f"  {c:2d} Tage: " + ' | '.join(line))
print('\nKosten 0,2 % je Seite statt 0,1 % (ab 1987-04):')
