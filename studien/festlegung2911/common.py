"""Unabhaengige Nachrechnung: eigene Datenbasis, eigener Simulator, eigene Kennzahlen.
Nutzt nur Rohkurse aus lang/raw.pkl, keinen Bot-Code und keine frueheren Studien-Skripte."""
import os, numpy as np, pandas as pd

RAW = pd.read_pickle(os.environ.get('RAW_PKL', 'raw.pkl'))   # Rohkurse: lang1987/fetch.py + fetch2.py
CAL = RAW['^GSPC'].loc['1985-01-01':].index  # NYSE-Handelstage


def s(t):
    x = RAW[t].astype(float)
    x = x[~x.index.duplicated()].sort_index()
    return x


def onCal(x):
    return x.reindex(CAL.union(x.index)).ffill(limit=5).reindex(CAL)


def splice(*parts):
    """Renditen der ersten Reihe, ab Start der naechsten Reihe deren Renditen (Kette als Index)."""
    r = None
    for p in parts:
        pr = onCal(p).pct_change()
        r = pr if r is None else pr.where(pr.index >= p.dropna().index[0] + pd.Timedelta(days=3), r)
    first = r.first_valid_index()
    lvl = (1 + r.fillna(0)).cumprod()
    lvl[lvl.index < first] = np.nan
    return lvl


rf = onCal(s('^IRX')).ffill() / 100 / 252  # T-Bill pro Tag
rf = rf.fillna(0.04 / 252)

# 10j-Treasury aus Rendite (^TNX): Carry - Duration * dy, Duration 7,5
tnx = onCal(s('^TNX')) / 100
bond_tnx = (1 + (tnx.shift(1) / 252 - 7.5 * tnx.diff()).fillna(0)).cumprod()

P = {
    'NDX': onCal(s('^NDX')),
    'SPTR': splice(s('^GSPC'), s('^SP500TR')),
    'BTC': onCal(s('BTC-USD')),
    'GOLD': splice(s('GOLD_BOE'), s('GC=F')),
    'B710': splice(bond_tnx, s('IEF')),            # UST 7-10y (Invest, 3x IEF)
    'TLT': splice(s('VUSTX'), s('TLT')),            # Signal 20y+
    'TIPS': splice(s('VIPSX'), s('TIP')),
    'EM': splice(s('VEIEX'), s('EEM')),
    'EU': splice(s('VEURX'), s('EZU')),
    'COM': splice(s('^SPGSCI'), s('DBC')),
    'INDIA': onCal(s('^BSESN')),
}
P['CASH'] = (1 + rf).cumprod()


def lev3(name, fee=0.0085):
    r = P[name].pct_change()
    return 3 * r - 2 * rf - fee / 252


def metrics(r, start=None, end=None):
    r = r.loc[start:end].dropna()
    if len(r) < 250:
        return dict(CAGR=np.nan, MaxDD=np.nan, Sharpe=np.nan, MAR=np.nan)
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    dd = (eq / eq.cummax() - 1).min()
    ex = r - rf.reindex(r.index)
    sh = ex.mean() / ex.std() * np.sqrt(252)
    return dict(CAGR=cagr, MaxDD=dd, Sharpe=sh, MAR=cagr / abs(dd))


def simulate(R, targets, cost=0.001):
    """R: DataFrame Tagesrenditen (Spalten = Assets inkl. CASH), targets: dict Tag -> Array (configs x assets),
    gilt ab dem Tag NACH dem Signal-Handelstag (Handel zum Schluss des Folgetags).
    Rueckgabe: DataFrame Tagesrenditen je Konfiguration. Gewichte laufen zwischen Umschichtungen mit."""
    idx = R.index; A = R.values; nC = next(iter(targets.values())).shape[0]
    pos = {idx.get_loc(d): w for d, w in targets.items()}
    out = np.full((len(idx), nC), np.nan); w = None
    for i in range(len(idx)):
        if w is not None:
            g = w * (1 + np.nan_to_num(A[i]))
            tot = g.sum(1)
            out[i] = tot - 1
            w = g / tot[:, None]
        if i - 1 in pos:  # Signal am Schluss i-1, Handel zum Schluss i
            T = pos[i - 1]
            if w is None:
                w = T.copy(); out[i] = np.nan
            else:
                to = np.abs(T - w).sum(1)
                out[i] = (1 + out[i]) * (1 - cost * to) - 1
                w = T.copy()
    return pd.DataFrame(out, index=idx)


def month_ends(idx):
    s_ = pd.Series(idx, index=idx)
    return s_.groupby([idx.year, idx.month]).max().values
