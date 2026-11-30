"""Overfitting- und Robustheits-Werkzeuge: Glaettungsmatrix, Plateau-Mitte, Minimax-Regret, CSCV/PBO, Walk-Forward,
Deflated Sharpe Ratio. Alle Funktionen arbeiten auf einer Renditematrix M (Tage x Konfigurationen) und rf (Tage)."""
import itertools, math, numpy as np, pandas as pd
from statistics import NormalDist
_N = NormalDist()
class norm:
    ppf = staticmethod(_N.inv_cdf); cdf = staticmethod(_N.cdf)

def sharpe_cols(R, rfv):
    ex = R - rfv[:, None]; sd = ex.std(0, ddof=1)
    return np.where(sd > 0, ex.mean(0) / sd * np.sqrt(252), np.nan)

def nb_matrix(keys, scale):
    """Gleitender Mittelwert: Nachbarn, deren Abstand je Dimension <= scale[d] (in Parametereinheiten)."""
    K = np.array(keys, float); A = np.ones((len(K), len(K)), bool)
    for d, s in enumerate(scale):
        A &= np.abs(K[:, None, d] - K[None, :, d]) <= s + 1e-9
    return A / A.sum(1, keepdims=True)

def plateau_center(sm, keys, tol=0.01, cand=None):
    K = np.array(keys, float); ok = np.ones(len(K), bool) if cand is None else np.array([cand(k) for k in keys])
    best = np.nanmax(np.where(ok, sm, -np.inf)); pl = ok & (sm >= best - tol)
    c = K[pl].mean(0)
    span = K[:, :].std(0) + 1e-9
    j = int(np.argmin(np.where(ok, (((K - c) / span) ** 2).sum(1), np.inf)))
    return j, c, pl

def sel_best(sh, keys, A, cand=None):
    ok = np.ones(len(keys), bool) if cand is None else np.array([cand(k) for k in keys])
    return int(np.nanargmax(np.where(ok, sh, -np.inf)))

def sel_plateau(sh, keys, A, cand=None):
    return plateau_center(A @ sh, keys, cand=cand)[0]

def sel_minimax(sh_periods, keys, A, cand=None):
    """sh_periods: Liste von Sharpe-Vektoren je Teilperiode; Regret = Bester (geglaettet) - eigener (geglaettet)."""
    reg = np.max([np.nanmax(A @ s) - A @ s for s in sh_periods], 0)
    ok = np.ones(len(keys), bool) if cand is None else np.array([cand(k) for k in keys])
    return int(np.nanargmin(np.where(ok, reg, np.inf))), reg

def cscv(M, rfv, keys, A, n_blocks=16, n_splits=400, seed=0, cand=None, n_periods=4):
    """Combinatorially Symmetric Cross-Validation. Fuer jede Aufteilung: Auswahl im IS-Teil, Rang im OOS-Teil.
    PBO = Anteil der Aufteilungen, in denen die IS-Wahl OOS unter dem Median liegt."""
    T = len(rfv); edges = np.linspace(0, T, n_blocks + 1).astype(int)
    blocks = [np.arange(edges[i], edges[i + 1]) for i in range(n_blocks)]
    combos = list(itertools.combinations(range(n_blocks), n_blocks // 2))
    rng = np.random.default_rng(seed)
    if len(combos) > n_splits:
        combos = [combos[i] for i in rng.choice(len(combos), n_splits, replace=False)]
    res = {'Einzelbester': [], 'Plateau-Mitte': [], 'Minimax-Regret': []}; oos_sh = {k: [] for k in res}
    for c in combos:
        isb = sorted(c); oob = [b for b in range(n_blocks) if b not in c]
        ii = np.concatenate([blocks[b] for b in isb]); oo = np.concatenate([blocks[b] for b in oob])
        sh_is = sharpe_cols(M[ii], rfv[ii]); sh_oo = sharpe_cols(M[oo], rfv[oo])
        parts = np.array_split(np.array(isb), n_periods)
        sh_parts = [sharpe_cols(M[np.concatenate([blocks[b] for b in p])], rfv[np.concatenate([blocks[b] for b in p])]) for p in parts]
        picks = {'Einzelbester': sel_best(sh_is, keys, A, cand), 'Plateau-Mitte': sel_plateau(sh_is, keys, A, cand),
                 'Minimax-Regret': sel_minimax(sh_parts, keys, A, cand)[0]}
        ok = np.ones(len(keys), bool) if cand is None else np.array([cand(k) for k in keys])
        ref = sh_oo[ok]
        for k, j in picks.items():
            w = (ref < sh_oo[j]).mean()                       # relativer OOS-Rang (0..1)
            res[k].append(w); oos_sh[k].append(sh_oo[j] - np.median(ref))
    return {k: dict(PBO=float(np.mean(np.array(v) < 0.5)), Rang=float(np.mean(v)), Vorsprung=float(np.mean(oos_sh[k]))) for k, v in res.items()}

def walk_forward(M, rfv, idx, keys, A, first_year, selector='plateau', cand=None, min_years=8):
    """Jedes Jahr mit allen Daten bis Jahresende davor waehlen, das Jahr damit handeln."""
    years = sorted(set(idx.year)); out = np.full(len(idx), np.nan); picks = {}
    for y in years:
        if y < first_year:
            continue
        past = idx.year < y
        if (idx[past].year.nunique() if past.any() else 0) < min_years:
            continue
        sh = sharpe_cols(M[past], rfv[past])
        j = sel_plateau(sh, keys, A, cand) if selector == 'plateau' else sel_best(sh, keys, A, cand)
        cur = idx.year == y; out[cur] = M[cur, j]; picks[y] = keys[j]
    return pd.Series(out, index=idx), picks

def deflated_sharpe(r, rfv, sr_trials_daily, n_trials=None):
    """Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014): P(wahrer SR > 0 | Auswahl aus n Versuchen)."""
    ex = r - rfv; T = len(ex); sr = ex.mean() / ex.std(ddof=1)
    g3 = pd.Series(ex).skew(); g4 = pd.Series(ex).kurt() + 3
    N = len(sr_trials_daily) if n_trials is None else n_trials
    v = np.var(sr_trials_daily, ddof=1); em = 0.5772156649
    sr0 = math.sqrt(v) * ((1 - em) * norm.ppf(1 - 1 / N) + em * norm.ppf(1 - 1 / (N * math.e)))
    z = (sr - sr0) * math.sqrt(T - 1) / math.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)
    return float(norm.cdf(z)), float(sr * math.sqrt(252)), float(sr0 * math.sqrt(252))

def eff_trials(M):
    """Effektive Zahl unabhaengiger Versuche ueber die mittlere Korrelation der Konfigurationen."""
    C = np.corrcoef(M.T); rho = (C.sum() - len(C)) / (len(C) * (len(C) - 1))
    return max(1.0, rho + (1 - rho) * len(C))

def perf(r, rfv):
    ex = r - rfv; e = np.cumprod(1 + r); dd = (e / np.maximum.accumulate(e) - 1).min()
    yrs = len(r) / 252; cagr = e[-1] ** (1 / yrs) - 1; down = ex[ex < 0]
    return dict(CAGR=cagr, Sharpe=ex.mean() / ex.std() * np.sqrt(252), Sortino=ex.mean() / np.sqrt((down ** 2).sum() / len(ex)) * np.sqrt(252),
                MaxDD=dd, Calmar=cagr / abs(dd))
