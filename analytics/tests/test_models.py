"""Tests des modèles et de l'évaluation : pertes, backtests, aucun regard vers le futur à l'estimation ni au calibrage."""
import numpy as np
import pandas as pd
import pytest

from volta import models as M
from volta.evaluation import christoffersen, diebold_mariano, kupiec, qlike
from volta.splits import Fold, walk_forward


@pytest.fixture(scope="module")
def table():
    from volta.config import DATA_OUT
    return pd.read_parquet(DATA_OUT / "features.parquet")


def test_qlike_is_minimised_by_the_true_variance():
    rng = np.random.default_rng(0)
    true = rng.uniform(0.1, 0.5, 5000)
    realised = true * rng.chisquare(5, 5000) / 5          # mesure bruitée sans biais
    losses = {k: qlike(realised, true * k).mean() for k in (0.7, 0.9, 1.0, 1.1, 1.4)}
    assert min(losses, key=losses.get) == 1.0
    assert qlike(np.array([0.2]), np.array([0.2]))[0] == 0


def test_kupiec_and_christoffersen_reference_values():
    hits = np.zeros(500, bool); hits[[10, 100, 200, 300, 400]] = True   # exactement 1 % de 500
    k = kupiec(hits, 0.99)
    assert k["exceptions"] == 5 and k["lr_pof"] == pytest.approx(0, abs=1e-9) and k["p_pof"] == pytest.approx(1)
    clustered = np.zeros(500, bool); clustered[100:110] = True
    assert christoffersen(clustered)["p_ind"] < 0.001
    assert kupiec(clustered, 0.99)["p_pof"] < 0.05


def test_diebold_mariano_sign():
    rng = np.random.default_rng(1)
    a = pd.Series(rng.normal(1.0, 0.2, 400)); b = a + 0.1 + rng.normal(0, 0.05, 400)
    res = diebold_mariano(a, b, 5)
    assert res["dm_stat"] < 0 and res["p_value"] < 0.01


def test_garch_parameters_ignore_data_after_origin(table):
    r = table["ret_1d"]
    origin = table.index[800]
    fo = Fold(np.arange(300, 780), np.arange(801, 822), origin)
    g1 = M.GarchForecaster(r, asym=True)
    shaken = r.copy(); shaken.iloc[830:] = shaken.iloc[830:] * 5          # modifier les données après le bloc prédit
    g2 = M.GarchForecaster(shaken, asym=True)
    p1, p2 = g1.predict(table, fo, 21), g2.predict(table, fo, 21)
    pd.testing.assert_series_equal(g1._fit(origin)[0].params, g2._fit(origin)[0].params)
    pd.testing.assert_frame_equal(p1, p2)


def test_regressions_only_train_on_observed_targets(table):
    h = 21
    folds = walk_forward(table.index, table[f"y_known_at_{h}"], pd.Timestamp("2025-01-01"), None, 21, 252)
    fo = folds[0]
    poisoned = table.copy()
    future = poisoned[f"y_known_at_{h}"] > fo.origin                      # cibles inconnues à l'origine
    poisoned.loc[future, f"y_logvol_{h}"] = 99.0
    for fn in (M.har, M.ridge, M.lightgbm):
        pd.testing.assert_frame_equal(fn(table, fo, h), fn(poisoned, fo, h))


def test_oos_calibration_uses_only_known_errors(table):
    h = 5
    folds = walk_forward(table.index, table[f"y_known_at_{h}"], pd.Timestamp("2022-04-01"), pd.Timestamp("2023-12-29"), 21, 252)
    blocks = [M.har(table, fo, h) for fo in folds]
    _, f1 = M.oos_calibrate(blocks, folds, table, h)
    poisoned = table.copy()
    last_origin = folds[-1].origin
    poisoned.loc[poisoned[f"y_known_at_{h}"] > last_origin, f"y_logvol_{h}"] = 50.0
    _, f2 = M.oos_calibrate(blocks, folds, poisoned, h)
    assert [x["factor"] for x in f1] == pytest.approx([x["factor"] for x in f2], nan_ok=True)
    assert f1[0]["source"] == "in_sample" and f1[-1]["source"] == "oos"
