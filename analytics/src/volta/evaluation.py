"""Pertes de prévision, Diebold-Mariano avec erreurs HAC, et backtests de VaR (Kupiec, Christoffersen)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def qlike(realised_var: np.ndarray, forecast_var: np.ndarray) -> np.ndarray:
    """QLIKE de Patton (2011), robuste au bruit de la mesure réalisée ; vaut 0 pour une prévision parfaite."""
    ratio = realised_var / forecast_var
    return ratio - np.log(ratio) - 1


def forecast_metrics(y_logvol: pd.Series, y_var: pd.Series, f: pd.DataFrame) -> dict:
    ok = y_var.notna() & f["var"].notna() & f["logvol"].notna()
    yl, yv, fl, fv = y_logvol[ok], y_var[ok], f["logvol"][ok], f["var"][ok]
    mz = sm.OLS(yl.to_numpy(), sm.add_constant(fl.to_numpy())).fit()
    return {"n": int(ok.sum()), "qlike": float(qlike(yv.to_numpy(), fv.to_numpy()).mean()),
            "rmse_logvol": float(np.sqrt(((yl - fl) ** 2).mean())),
            "mae_vol_pp": float((np.exp(yl) - np.sqrt(fv)).abs().mean() * 100),
            "bias_logvol": float((fl - yl).mean()),
            "mz_intercept": float(mz.params[0]), "mz_slope": float(mz.params[1]), "mz_r2": float(mz.rsquared)}


def diebold_mariano(loss_a: pd.Series, loss_b: pd.Series, h: int) -> dict:
    """H0 : pertes espérées égales. Erreurs de Newey-West avec h-1 retards (les cibles se chevauchent sur h séances).
    Statistique négative => le modèle A a une perte plus faible que B."""
    d = (loss_a - loss_b).dropna()
    res = sm.OLS(d.to_numpy(), np.ones(len(d))).fit(cov_type="HAC", cov_kwds={"maxlags": max(h - 1, 1)})
    return {"mean_diff": float(d.mean()), "dm_stat": float(res.tvalues[0]), "p_value": float(res.pvalues[0]), "n": int(len(d))}


def kupiec(hits: np.ndarray, level: float) -> dict:
    n, x = len(hits), int(hits.sum())
    p = 1 - level
    phat = x / n
    ll0 = (n - x) * np.log(1 - p) + x * np.log(p)
    ll1 = (n - x) * np.log(1 - phat) + (x * np.log(phat) if x > 0 else 0.0) if phat < 1 else 0.0
    lr = -2 * (ll0 - ll1)
    return {"n": n, "exceptions": x, "expected": n * p, "rate": phat, "lr_pof": float(lr), "p_pof": float(stats.chi2.sf(lr, 1))}


def christoffersen(hits: np.ndarray) -> dict:
    """Test d'indépendance des dépassements (chaîne de Markov d'ordre 1)."""
    h = hits.astype(int)
    a, b = h[:-1], h[1:]
    n00, n01 = int(((a == 0) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    n10, n11 = int(((a == 1) & (b == 0)).sum()), int(((a == 1) & (b == 1)).sum())
    pi0 = n01 / max(n00 + n01, 1)
    pi1 = n11 / max(n10 + n11, 1)
    pi = (n01 + n11) / max(n00 + n01 + n10 + n11, 1)
    def ll(p, k0, k1):  # noqa: E306
        return (k0 * np.log(1 - p) if p < 1 else 0) + (k1 * np.log(p) if p > 0 else 0)
    lr = -2 * (ll(pi, n00 + n10, n01 + n11) - ll(pi0, n00, n01) - ll(pi1, n10, n11))
    return {"lr_ind": float(lr), "p_ind": float(stats.chi2.sf(lr, 1)), "consecutive_exceptions": n11}


def var_backtest(next_ret: pd.Series, var: pd.Series, level: float) -> dict:
    ok = next_ret.notna() & var.notna()
    hits = (next_ret[ok] < -var[ok]).to_numpy()
    k, c = kupiec(hits, level), christoffersen(hits)
    lr_cc = k["lr_pof"] + c["lr_ind"]
    return {**k, **c, "lr_cc": lr_cc, "p_cc": float(stats.chi2.sf(lr_cc, 2)), "avg_var": float(var[ok].mean())}
