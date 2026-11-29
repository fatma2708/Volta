"""Prévisionnistes de volatilité, tous avec le même contrat :

    predict(table, fold, h) -> DataFrame(index = dates prédites, colonnes = ["logvol", "var"])

`logvol` = prévision du log de la volatilité réalisée annualisée sur t+1..t+h ; `var` = prévision de la variance
annualisée (utilisée par QLIKE). Chaque modèle ne voit que les lignes `fold.train_idx` (cibles déjà observées à
l'origine) et les variables des dates prédites (connues à leur propre clôture).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from arch import arch_model
from lightgbm import LGBMRegressor
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .config import CFG

# jeu de variables choisi, non redondant (fenêtre max. 126 pour exister assez tôt) ; les colonnes de vol. entrent en log
ML_FEATURES = ["har_d", "har_w", "har_m", "vol_cc_5", "vol_cc_21", "vol_cc_63", "vol_yz_21", "vol_ewma",
               "term_21_126", "jump_ratio_21", "overnight_share_21", "bench_vol_cc_21", "bench_vol_park_21",
               "rel_vol_21", "corr_63", "beta_63", "idio_vol_63", "ret_5d", "ret_21d", "abs_ret_1d",
               "drawdown_tr", "volume_z", "log_volume", "is_exdate"]
LOG_COLS = [c for c in ML_FEATURES if c.startswith(("vol_", "bench_vol", "idio_vol", "rel_vol"))]
HAR_FEATURES = ["har_d", "har_w", "har_m"]

LGBM_GRID = {
    "shallow": dict(num_leaves=7, min_child_samples=40, n_estimators=200, learning_rate=0.03),
    "medium": dict(num_leaves=15, min_child_samples=20, n_estimators=300, learning_rate=0.03),
    "conservative": dict(num_leaves=7, min_child_samples=80, n_estimators=400, learning_rate=0.02),
    "stumps": dict(num_leaves=3, min_child_samples=40, n_estimators=300, learning_rate=0.03),
}


def design(table: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Transformation sans état (rien d'estimé, donc aucune fuite possible) : log des colonnes de type volatilité."""
    X = table[cols].astype(float).copy()
    for c in set(cols) & set(LOG_COLS):
        X[c] = np.log(X[c])
    return X


def _smeared(pred: np.ndarray, resid: np.ndarray) -> np.ndarray:
    """Smearing de Duan : variance sans biais à partir d'une régression du log de la vol., E[exp(2e)] estimé sur les résidus d'entraînement."""
    return np.exp(2 * pred) * np.mean(np.exp(2 * resid))


def _regression(model, table, fold, h, cols, dropna=True):
    y = table[f"y_logvol_{h}"]
    X = design(table, cols)
    tr = fold.train_idx
    ok = y.iloc[tr].notna() & (X.iloc[tr].notna().all(axis=1) if dropna else True)
    Xtr, ytr = X.iloc[tr][ok.to_numpy()], y.iloc[tr][ok.to_numpy()]
    model.fit(Xtr, ytr)
    resid = ytr.to_numpy() - model.predict(Xtr)
    Xp = X.iloc[fold.pred_idx]
    pred = pd.Series(np.nan, index=Xp.index)
    usable = Xp.notna().all(axis=1) if dropna else pd.Series(True, index=Xp.index)
    if usable.any():
        pred[usable] = model.predict(Xp[usable])
    return pd.DataFrame({"logvol": pred, "var": _smeared(pred.to_numpy(), resid)}, index=Xp.index), model


# Références sans paramètres
def naive(table, fold, h):
    v = table["vol_cc_21"].iloc[fold.pred_idx]
    return pd.DataFrame({"logvol": np.log(v), "var": v**2})


def ewma(table, fold, h):
    v = table["vol_ewma"].iloc[fold.pred_idx]
    return pd.DataFrame({"logvol": np.log(v), "var": v**2})


# Modèles économétriques
def har(table, fold, h):
    return _regression(LinearRegression(), table, fold, h, HAR_FEATURES)[0]


def ridge(table, fold, h):
    model = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-3, 3, 13), cv=TimeSeriesSplit(5, gap=h)))
    return _regression(model, table, fold, h, ML_FEATURES)[0]


def lightgbm(table, fold, h, params: dict | None = None, return_model=False):
    p = dict(subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, random_state=CFG.seed,
             deterministic=True, force_row_wise=True, n_jobs=1, verbose=-1, **(params or LGBM_GRID["shallow"]))
    out, model = _regression(LGBMRegressor(**p), table, fold, h, ML_FEATURES, dropna=False)
    return (out, model) if return_model else out


class GarchForecaster:
    """GARCH(1,1) ou GJR-GARCH(1,1,1), innovations de Student, moyenne nulle (la cible est une vol. réalisée à moyenne nulle).

    Estimé une fois par pli sur les rendements jusqu'à l'origine ; les prévisions depuis chaque date prédite utilisent
    les données jusqu'à cette date avec des paramètres figés (prévision multi-origines d'arch).
    """

    def __init__(self, returns: pd.Series, asym: bool):
        self.r = returns.dropna() * 100
        self.asym = asym
        self.cache: dict = {}

    def _fit(self, origin):
        if origin not in self.cache:
            am = arch_model(self.r, mean="Zero", vol="GARCH", p=1, o=int(self.asym), q=1, dist="t", rescale=False)
            last = int(self.r.index.get_loc(origin)) + 1
            res = am.fit(last_obs=last, disp="off", options={"maxiter": 500})
            fc = res.forecast(start=self.r.index[last - 1], horizon=max(CFG.horizons), method="analytic", reindex=False)
            self.cache[origin] = (res, fc.variance)
        return self.cache[origin]

    def predict(self, table, fold, h):
        res, var = self._fit(fold.origin)
        dates = table.index[fold.pred_idx]
        v = var.reindex(dates).iloc[:, :h].sum(axis=1) * CFG.trading_days / h / 1e4
        return pd.DataFrame({"logvol": 0.5 * np.log(v), "var": v}, index=dates)

    def var_1d(self, table, fold, level):
        """VaR à 1 jour (perte positive, en fraction) pour la séance suivant chaque date prédite."""
        res, var = self._fit(fold.origin)
        dates = table.index[fold.pred_idx]
        nu = res.params["nu"]
        q = res.model.distribution.ppf(1 - level, [nu])
        sigma = np.sqrt(var.reindex(dates).iloc[:, 0]) / 100
        return -np.expm1(sigma * q)


# Calibrage de la variance
REGRESSIONS = ("har", "ridge", "lightgbm")
MIN_OOS_FOR_CALIBRATION = 63


def oos_calibrate(blocks, folds, table, h):
    """Remplace le facteur de smearing in-sample d'une régression du log de la vol. par E[exp(2e)] estimé sur les erreurs
    hors échantillon passées du modèle dont les cibles sont connues à l'origine (aucun regard vers le futur). Revient au
    facteur in-sample tant que 63 erreurs de ce type n'existent pas. Renvoie les blocs calibrés et les facteurs utilisés."""
    y = table[f"y_logvol_{h}"]
    known = table[f"y_known_at_{h}"]
    hist = []
    out, factors = [], []
    for fo, b in zip(folds, blocks):
        past = pd.concat(hist) if hist else pd.Series(dtype=float)
        past = past[known.reindex(past.index) <= fo.origin] if len(past) else past
        b = b.copy()
        if len(past) >= MIN_OOS_FOR_CALIBRATION:
            fac = float(np.mean(np.exp(2 * past.dropna())))
            b["var"] = np.exp(2 * b["logvol"]) * fac
            factors.append({"origin": fo.origin, "factor": fac, "source": "oos", "n": int(past.notna().sum())})
        else:
            factors.append({"origin": fo.origin, "factor": np.nan, "source": "in_sample", "n": int(len(past))})
        out.append(b)
        hist.append((y.reindex(b.index) - b["logvol"]))
    return out, factors
