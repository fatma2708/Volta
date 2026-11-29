"""Variables point-in-time et cibles futures.

Convention : une variable datée t utilise l'information disponible à la clôture de la séance t, jamais après.
Une cible datée t décrit les séances t+1 ... t+h. Les tests (tests/test_features.py) perturbent chaque
observation postérieure à une date de coupure et vérifient qu'aucune variable jusqu'à cette date ne change.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import CFG

LN2 = np.log(2.0)


# Briques quotidiennes
def daily_components(p: pd.DataFrame) -> pd.DataFrame:
    """Grandeurs logarithmiques par séance à partir de l'OHLC ajusté (l'ajustement s'annule à l'intérieur d'une séance)."""
    o, h, lo, c = (np.log(p[k]) for k in ("open", "high", "low", "close_adj"))
    d = pd.DataFrame(index=p.index)
    d["r"] = c.diff()                                   # rendement logarithmique clôture à clôture
    d["r_simple"] = np.expm1(d["r"])
    d["overnight"] = o - c.shift(1)                     # clôture(t-1) -> ouverture(t)
    d["intraday"] = c - o                               # ouverture(t) -> clôture(t)
    hl, co = h - lo, c - o
    d["park"] = hl**2 / (4 * LN2)                       # Parkinson (1980)
    d["gk"] = 0.5 * hl**2 - (2 * LN2 - 1) * co**2       # Garman-Klass (1980), >= 0 par construction
    d["rs"] = (h - c) * (h - o) + (lo - c) * (lo - o)     # Rogers-Satchell (1991), robuste à la tendance
    d["rb"] = np.log(p["bench_tr"]).diff()              # rendement logarithmique du DAX rendement total
    d["rb_pr"] = np.log(p["bench_pr"]).diff()           # rendement logarithmique du DAX prix
    d["park_bench"] = (np.log(p["bench_high"]) - np.log(p["bench_low"])) ** 2 / (4 * LN2)
    return d


def ewma_variance(r: pd.Series, lam: float = CFG.ewma_lambda, init: int = 21) -> pd.Series:
    """Récursion RiskMetrics incluant r_t : var_t est la prévision pour t+1 faite à la clôture de t."""
    x = r.to_numpy(dtype=float)
    out = np.full(len(x), np.nan)
    valid = np.flatnonzero(~np.isnan(x))
    if len(valid) <= init:
        return pd.Series(out, index=r.index)
    first = valid[0]
    var = np.nanvar(x[first:first + init], ddof=1)
    for t in range(first + init, len(x)):
        var = lam * var + (1 - lam) * x[t] ** 2
        out[t] = var
    return pd.Series(out, index=r.index)


def yang_zhang(d: pd.DataFrame, w: int) -> pd.Series:
    """Variance de Yang-Zhang (2000) : nuit + k * ouverture-clôture + (1-k) * Rogers-Satchell."""
    k = 0.34 / (1.34 + (w + 1) / (w - 1))
    return d["overnight"].rolling(w).var() + k * d["intraday"].rolling(w).var() + (1 - k) * d["rs"].rolling(w).mean()


def expanding_percentile(x: pd.Series, min_periods: int) -> pd.Series:
    """Part des valeurs jusqu'à t inclus qui sont <= x_t. N'utilise que le passé."""
    vals = x.to_numpy(dtype=float)
    out = np.full(len(vals), np.nan)
    hist: list[float] = []
    for i, v in enumerate(vals):
        if np.isnan(v):
            continue
        hist.append(v)
        if len(hist) >= min_periods:
            arr = np.asarray(hist)
            out[i] = (arr <= v).mean()
    return pd.Series(out, index=x.index)


def trailing_robust_z(x: pd.Series, w: int) -> pd.Series:
    """(x_t - médiane de x_{t-w..t-1}) / (1,4826 * MAD de la même fenêtre)."""
    prev = x.shift(1)
    med = prev.rolling(w, min_periods=w // 2).median()
    mad = prev.rolling(w, min_periods=w // 2).apply(lambda a: np.nanmedian(np.abs(a - np.nanmedian(a))), raw=True)
    return (x - med) / (1.4826 * mad)


def historical_var_es(r_simple: pd.Series, level: float, w: int) -> tuple[pd.Series, pd.Series]:
    """VaR / ES historiques à 1 jour (pertes positives, en fraction) sur les w derniers rendements, pour la séance t+1."""
    q = r_simple.rolling(w, min_periods=w).quantile(1 - level, interpolation="linear")
    es = r_simple.rolling(w, min_periods=w).apply(lambda a: -a[a <= np.quantile(a, 1 - level)].mean(), raw=True)
    return -q, es


def filtered_hs_var(r: pd.Series, var_ewma: pd.Series, level: float, w: int) -> pd.Series:
    """Simulation historique filtrée : sigma_{t+1|t} x quantile empirique des résidus standardisés r_s / sigma_{s|s-1}."""
    z = r / np.sqrt(var_ewma.shift(1))
    qz = z.rolling(w, min_periods=w).quantile(1 - level, interpolation="linear")
    return -np.expm1(np.sqrt(var_ewma) * qz)


# Table des variables
def build_features(p: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    T = CFG.trading_days
    d = daily_components(p)
    f = pd.DataFrame(index=p.index)
    doc: dict[str, str] = {}

    def add(name, series, desc):
        f[name] = series
        doc[name] = desc

    add("ret_1d", d["r"], "log return of adj_close, session t")
    add("abs_ret_1d", d["r"].abs(), "|log return| session t")
    add("ret_5d", d["r"].rolling(5).sum(), "sum of log returns t-4..t (momentum)")
    add("ret_21d", d["r"].rolling(21).sum(), "sum of log returns t-20..t (momentum)")
    add("overnight_ret", d["overnight"], "log(open_t / close_t-1), adjusted")

    for w in CFG.vol_windows:
        add(f"vol_cc_{w}", d["r"].rolling(w).std() * np.sqrt(T), f"close-to-close vol, {w} sessions, annualised")
        add(f"vol_park_{w}", np.sqrt(T * d["park"].rolling(w).mean()), f"Parkinson range vol, {w} sessions (misses overnight gaps)")
        add(f"vol_gk_{w}", np.sqrt(T * d["gk"].rolling(w).mean()), f"Garman-Klass vol, {w} sessions (misses overnight gaps)")
        if w >= 5:
            add(f"vol_yz_{w}", np.sqrt(T * yang_zhang(d, w)), f"Yang-Zhang vol, {w} sessions (includes overnight)")
    var_e = ewma_variance(d["r"])
    add("vol_ewma", np.sqrt(T * var_e), f"EWMA vol (lambda={CFG.ewma_lambda}), forecast for t+1")

    # composantes HAR-RV sur la variance quotidienne de Garman-Klass (log, en unités de vol. annualisée)
    gk = d["gk"].clip(lower=1e-10)
    add("har_d", 0.5 * np.log(T * gk), "HAR daily: log GK vol of session t")
    add("har_w", 0.5 * np.log(T * gk.rolling(5).mean()), "HAR weekly: log GK vol over t-4..t")
    add("har_m", 0.5 * np.log(T * gk.rolling(21).mean()), "HAR monthly: log GK vol over t-20..t")

    # régime / caractère inhabituel (fenêtre croissante = point-in-time)
    add("vol21_pctile", expanding_percentile(f["vol_cc_21"], CFG.percentile_min_history),
        "percentile of vol_cc_21 among all values up to t (min 252)")
    m, s = f["vol_cc_21"].expanding(CFG.percentile_min_history).mean(), f["vol_cc_21"].expanding(CFG.percentile_min_history).std()
    add("vol21_z", (f["vol_cc_21"] - m) / s, "z-score of vol_cc_21 vs expanding mean/std")
    add("term_21_126", np.log(f["vol_cc_21"] / f["vol_cc_126"]), "log(vol21/vol126): >0 = short-term stress")
    add("jump_ratio_21", d["r"].abs().rolling(21).max() / np.sqrt(var_e.shift(1)).rolling(21).median(),
        "max |r| over 21 sessions / median EWMA daily sigma (jump intensity)")
    add("overnight_share_21", d["overnight"].pow(2).rolling(21).sum() / d["r"].pow(2).rolling(21).sum(),
        "share of squared return coming from overnight gaps, 21 sessions")

    # relatif au benchmark
    for w in (21, 63):
        add(f"bench_vol_cc_{w}", d["rb"].rolling(w).std() * np.sqrt(T), f"DAX (TR) close-to-close vol, {w} sessions")
    add("bench_vol_park_21", np.sqrt(T * d["park_bench"].rolling(21).mean()), "DAX K Parkinson vol, 21 sessions")
    add("rel_vol_21", f["vol_cc_21"] / f["bench_vol_cc_21"], "vol_cc_21 / DAX vol_cc_21")
    for w in CFG.beta_windows:
        cov = d["r"].rolling(w).cov(d["rb"])
        add(f"beta_{w}", cov / d["rb"].rolling(w).var(), f"OLS beta vs DAX TR, {w} sessions")
        add(f"corr_{w}", d["r"].rolling(w).corr(d["rb"]), f"correlation vs DAX TR, {w} sessions")
    add("idio_vol_63", (d["r"] - f["beta_63"] * d["rb"]).rolling(63).std() * np.sqrt(T), "residual vol after beta_63, 63 sessions")

    # baisses depuis le plus haut (depuis la cotation)
    add("drawdown_tr", p["close_adj"] / p["close_adj"].cummax() - 1, "total-return drawdown from running peak")
    add("drawdown_price", p["close_raw"] / p["close_raw"].cummax() - 1, "price drawdown from running peak")

    # risque extrême (pour la séance t+1)
    for lvl in CFG.var_levels:
        tag = int(round(lvl * 100))
        v, es = historical_var_es(d["r_simple"], lvl, CFG.var_window)
        add(f"var_hist_{tag}", v, f"historical {tag}% 1-day VaR, last {CFG.var_window} returns")
        add(f"es_hist_{tag}", es, f"historical {tag}% 1-day ES, last {CFG.var_window} returns")
        add(f"var_fhs_{tag}", filtered_hs_var(d["r"], var_e, lvl, CFG.var_window), f"filtered-HS (EWMA) {tag}% 1-day VaR")

    # liquidité
    lv = np.log(p["volume"].where(p["volume"] > 0))
    add("log_volume", lv, "log shares traded")
    add("volume_z", trailing_robust_z(lv, CFG.volume_window), "log volume vs trailing 60-session median/MAD (past only)")
    add("is_exdate", p["is_exdate"].astype(int), "dividend ex-date (known in advance)")
    return f, doc


def build_targets(p: pd.DataFrame) -> pd.DataFrame:
    """Volatilité réalisée sur les séances t+1..t+h (annualisée, moyenne nulle), et date à laquelle la cible devient connue."""
    r = np.log(p["close_adj"]).diff()
    out = pd.DataFrame(index=p.index)
    dates = pd.Series(p.index, index=p.index)
    for h in CFG.horizons:
        fwd_sq = r.pow(2)[::-1].rolling(h).sum()[::-1].shift(-1)  # somme_{i=1..h} r_{t+i}^2
        out[f"y_var_{h}"] = CFG.trading_days / h * fwd_sq
        out[f"y_logvol_{h}"] = 0.5 * np.log(out[f"y_var_{h}"])
        out[f"y_known_at_{h}"] = dates.shift(-h)                  # cible observable à la clôture de t+h
    out["y_ret_next"] = np.expm1(r.shift(-1))                     # rendement simple de la séance suivante (backtests de VaR)
    return out
