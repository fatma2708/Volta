"""Diagnostics statistiques justifiant les choix de modélisation (calculés sur la période de développement uniquement)."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch
from statsmodels.tsa.stattools import acf, adfuller, kpss


def stationarity(x: pd.Series) -> dict:
    x = x.dropna()
    adf = adfuller(x, autolag="AIC", result_object=False)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # KPSS avertit quand la p-value sort de sa table
        kp = kpss(x, regression="c", nlags="auto")
    verdict = "stationary" if adf[1] < 0.05 and kp[1] > 0.05 else ("non-stationary" if adf[1] >= 0.05 and kp[1] <= 0.05 else "ambiguous")
    return {"adf_stat": adf[0], "adf_p": adf[1], "kpss_stat": kp[0], "kpss_p": kp[1], "verdict": verdict}


def hill_tail_index(x: pd.Series, share: float = 0.05) -> float:
    """Estimateur de Hill de l'indice de queue alpha sur la plus grande fraction `share` de x (x > 0). alpha < 4 => kurtosis infinie."""
    s = np.sort(x.dropna().to_numpy())[::-1]
    k = max(int(len(s) * share), 10)
    return float(1 / np.mean(np.log(s[:k] / s[k])))


def run(r: pd.Series, log_vol: pd.Series, log_price: pd.Series, rb: pd.Series) -> dict:
    r = r.dropna()
    lb = lambda s: {f"lag_{k}_p": float(acorr_ljungbox(s, lags=[k])["lb_pvalue"].iloc[0]) for k in (5, 10, 21)}  # noqa: E731
    arch_lm = het_arch(r, nlags=5)
    lo, hi = r.quantile([0.01, 0.99])
    rw = r.clip(lo, hi)                      # winsorisé aux 1er/99e percentiles (diagnostic uniquement, données intactes)
    arch_lm_w = het_arch(rw, nlags=5)
    jb = stats.jarque_bera(r)
    z = (r - r.mean()) / r.std()
    t_params = stats.t.fit(z)
    nxt_absr = r.abs().shift(-1)
    return {
        "n_returns": int(len(r)), "period": [str(r.index.min().date()), str(r.index.max().date())],
        "stationarity": {"log_price": stationarity(log_price), "log_return": stationarity(r), "log_vol_gk_21": stationarity(log_vol)},
        "ljung_box": {"returns": lb(r), "squared_returns": lb(r**2), "abs_returns": lb(r.abs())},
        "arch_lm_5": {"lm_stat": float(arch_lm[0]), "p": float(arch_lm[1])},
        "robust_clustering_checks": {
            "note": "squared-return tests are dominated by two jump days (-37 %, -35 %); robust versions below",
            "ljung_box_abs_returns": lb(r.abs()), "ljung_box_winsorised_squared": lb(rw**2),
            "arch_lm_5_winsorised": {"lm_stat": float(arch_lm_w[0]), "p": float(arch_lm_w[1])},
            "ljung_box_log_squared": lb(np.log(r**2 + 1e-8))},
        "distribution": {"skew": float(stats.skew(r)), "excess_kurtosis": float(stats.kurtosis(r)), "jarque_bera_p": float(jb.pvalue),
                         "student_t_dof_fitted": float(t_params[0]),
                         "hill_alpha_left": hill_tail_index(-r[r < 0]), "hill_alpha_right": hill_tail_index(r[r > 0])},
        "vol_persistence_acf_log_vol": {f"lag_{k}": float(acf(log_vol.dropna(), nlags=63)[k]) for k in (1, 5, 21, 63)},
        "leverage_effect_corr_r_t_vs_abs_r_t+1": float(r.corr(nxt_absr)),
        "corr_with_dax": float(r.corr(rb.reindex(r.index))),
    }
