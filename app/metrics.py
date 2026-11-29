"""Calculs du dashboard : fonctions pures (testées) + un « contexte » qui regroupe tout
ce dont les onglets ont besoin pour les réglages choisis."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

import formatting as F
import settings as S


def benchmark_returns(daily: pd.DataFrame, benchmark: str) -> pd.Series:
    """Rendements logarithmiques quotidiens de l'indice choisi."""
    return np.log(daily[S.BENCHMARKS[benchmark]]).diff()


def last_n(obj, period: str):
    """Garde les N dernières séances de la période choisie (tout l'historique pour « Tout »)."""
    n = S.PERIODS[period]
    return obj if n is None else obj.iloc[-n:]


def rolling_vol(returns: pd.Series, window: int) -> pd.Series:
    """Volatilité annualisée glissante (écart-type des rendements × √252)."""
    return returns.rolling(window).std() * np.sqrt(S.TRADING_DAYS)


def rolling_beta_corr(r: pd.Series, rb: pd.Series, window: int) -> tuple[pd.Series, pd.Series]:
    """Bêta (cov/var) et corrélation glissants du titre face à l'indice."""
    beta = r.rolling(window).cov(rb) / rb.rolling(window).var()
    return beta, r.rolling(window).corr(rb)


def percentile_of_last(x: pd.Series) -> float:
    """Part des valeurs de la série inférieures ou égales à la dernière valeur."""
    x = x.dropna()
    return float((x <= x.iloc[-1]).mean())


def regime(percentile: float) -> tuple[str, str]:
    """Qualificatif et ton visuel du verdict à partir du percentile du jour."""
    if percentile >= S.EXTREME_PCT:
        return "extrême", "bad"
    if percentile >= S.HIGH_PCT:
        return "élevée", "warn"
    if percentile <= S.LOW_PCT:
        return "basse", "ok"
    return "normale", "neutral"


def trend_text(vol_short: float, vol_long: float) -> str:
    """Compare la volatilité courte à la volatilité sur 6 mois (126 séances)."""
    ratio = vol_short / vol_long
    ref = f"son niveau à 6 mois ({F.pct(vol_long, 0)})"
    if ratio > S.TREND_UP:
        return f"en hausse par rapport à {ref}"
    if ratio < S.TREND_DOWN:
        return f"en baisse par rapport à {ref}"
    return f"proche de {ref}"


def last_time_at_least(x: pd.Series) -> pd.Timestamp | None:
    """Dernière date, avant l'épisode en cours, où la série était au moins au niveau du jour."""
    x = x.dropna()
    today = x.iloc[-1]
    below = x[x < today]
    if below.empty:
        return None
    before_current_run = x.loc[:below.index[-1]]
    hits = before_current_run[before_current_run >= today]
    return hits.index[-1] if len(hits) else None


def volatility_cone(daily: pd.DataFrame, period: str) -> pd.DataFrame:
    """Cône de volatilité : min, quartiles et max de la volatilité de chaque fenêtre sur la période, plus la valeur du jour.

    Une ligne par fenêtre (en séances), colonnes min, q25, median, q75, max, today.
    """
    rows = {}
    for w in S.CONE_WINDOWS:
        v = last_n(daily[f"vol_cc_{w}"], period).dropna()
        rows[w] = {"min": v.min(), "q25": v.quantile(0.25), "median": v.median(), "q75": v.quantile(0.75),
                   "max": v.max(), "today": v.iloc[-1]}
    return pd.DataFrame.from_dict(rows, orient="index")


def shock_days(daily: pd.DataFrame, k: float = S.SHOCK_K) -> pd.Series:
    """Jours de choc : |rendement du jour| > k fois la volatilité EWMA quotidienne connue à la clôture de la veille.

    La volatilité EWMA est stockée annualisée et inclut le rendement du jour : on la décale d'une séance
    pour ne comparer chaque rendement qu'à l'information disponible avant lui.
    """
    sigma_prev = daily["vol_ewma"].shift(1) / np.sqrt(S.TRADING_DAYS)
    return daily["ret_1d"].abs() > k * sigma_prev


def backtest_passed(row: dict) -> bool:
    """Un modèle de VaR est validé si le test de Kupiec ET le test conjoint ont p > 0,05."""
    return row["p_pof"] > 0.05 and row["p_cc"] > 0.05


@dataclass
class Context:
    """Tout ce dont les onglets ont besoin pour un jeu de réglages (calculé une fois, puis mis en cache)."""
    daily: pd.DataFrame
    snap: dict
    benchmark: str
    period: str
    window: int
    r: pd.Series
    rb: pd.Series
    vol: pd.Series
    bench_vol: pd.Series
    vol_period: pd.Series
    today: float
    percentile: float
    zscore: float
    median: float
    relative: float
    beta: pd.Series
    corr: pd.Series
    regime_label: str
    tone: str
    period_text: str
    verdict: str

    @property
    def key(self) -> tuple:
        """Identifiant des réglages, utilisé comme clé de cache des graphiques."""
        return (self.benchmark, self.period, self.window)

    @property
    def daily_period(self) -> pd.DataFrame:
        return last_n(self.daily, self.period)


def build_context(daily: pd.DataFrame, snap: dict, benchmark: str, period: str, window: int) -> Context:
    """Calcule la volatilité, le percentile, le z-score, le bêta et le verdict pour les réglages choisis."""
    r = daily["ret_1d"]
    rb = benchmark_returns(daily, benchmark)
    vol = daily[f"vol_cc_{window}"]
    bench_vol = rolling_vol(rb, window)
    vol_period = last_n(vol, period).dropna()
    today = float(vol.iloc[-1])
    percentile = percentile_of_last(vol_period)
    beta, corr = rolling_beta_corr(r, rb, S.BETA_WINDOW)
    label, tone = regime(percentile)
    period_text = "depuis la cotation" if S.PERIODS[period] is None else f"sur {period}"
    verdict = (f"Volatilité {label} : {F.pct(today)} annualisée ({window} séances), "
               f"{F.ordinal(round(percentile * 100))} percentile {period_text}, "
               f"{trend_text(today, float(daily['vol_cc_126'].iloc[-1]))}.")
    return Context(daily=daily, snap=snap, benchmark=benchmark, period=period, window=window, r=r, rb=rb, vol=vol,
                   bench_vol=bench_vol, vol_period=vol_period, today=today, percentile=percentile,
                   zscore=float((today - vol_period.mean()) / vol_period.std()), median=float(vol_period.median()),
                   relative=today / float(bench_vol.iloc[-1]), beta=beta, corr=corr, regime_label=label, tone=tone,
                   period_text=period_text, verdict=verdict)
