import os; os.environ['RAW_PKL'] = 'raw_1412.pkl'
src = open('coolasym.py').read().split("\nres, sts = {}, {}\n")[0]
exec(src)
import kz
def m(tgx, c, u, d, start, cost=0.001):
    r_, s_ = rets(machine_asym(tgx, c, u, d))
    if cost != 0.001:   # Kosten neu: rets rechnet 0,1 % je Seite -> Differenz nachbelasten
        st = s_; sw = st.diff().fillna(0).values != 0
        sides = np.where(sw, np.where((st.shift(1).values == 0) | (st.values == 0), 1, 2), 0)
        r_ = r_ - sides * (cost - 0.001)
    return kz.full(r_.loc[start:], rf, s_.loc[start:], 2)
VV = [(k, u, d) for k, (u, d) in V.items() if k != 'ohne Cooldown']
print('Cooldown-Laenge ab 2004-10 (echte Daten): CAGR / Sharpe / MaxDD')
for c in (3, 5, 10, 15, 20):
    print(f"  {c:2d}: " + ' | '.join(f"{k[:22]}: {x['CAGR']:.1%} / {x['Sharpe']:.3f} / {x['MaxDD']:.1%}" for k, u, d in VV for x in [m(tg, c, u, d, '2004-10-01')]))
for cost in (0.002, 0.003):
    for st_ in ('1987-04-01', '2004-10-01'):
        print(f"Kosten {cost:.1%} je Seite ab {st_[:7]}: " + ' | '.join(f"{k[:22]}: {x['CAGR']:.1%} / {x['Sharpe']:.3f} / {x['MaxDD']:.1%}" for k, u, d in VV for x in [m(tg, 10, u, d, st_, cost)]))
tg_old = targets(SPX, TIPS_LONG, P['TLT'], S=280, T=220)
for st_ in ('1987-04-01', '2004-10-01'):
    print(f"alte Linien 280/220 ab {st_[:7]}: " + ' | '.join(f"{k[:22]}: {x['CAGR']:.1%} / {x['Sharpe']:.3f} / {x['MaxDD']:.1%}" for k, u, d in VV for x in [m(tg_old, 10, u, d, st_)]))
