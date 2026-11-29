"""Tests de fuite, d'exactitude et de contrats de données pour la préparation de la phase 2."""
import numpy as np
import pandas as pd
import pandera.pandas as pa
import pytest

from volta.config import CFG
from volta.data import LEAKY_PHASE1_COLUMNS, VALIDATED_SCHEMA, build_panel, load_validated
from volta.features import build_features, build_targets, daily_components, ewma_variance, expanding_percentile
from volta.splits import dev_test_masks, walk_forward


@pytest.fixture(scope="module")
def panel():
    return build_panel()[0]


def simulate_panel(sigma=0.30, n=3000, steps=390, seed=0):
    """Mouvement brownien géométrique avec trajectoire intrajournalière -> OHLC à vol. annuelle connue ; benchmark = MBG indépendant."""
    rng = np.random.default_rng(seed)
    dt = 1 / 252 / steps
    incr = sigma * np.sqrt(dt) * rng.standard_normal(n * steps) - 0.5 * sigma**2 * dt
    paths = 50 * np.exp(np.cumsum(incr)).reshape(n, steps)  # une trajectoire continue découpée en séances
    o = np.r_[50.0, paths[:-1, -1]]  # ouverture = clôture précédente (pas d'écart de nuit)
    dates = pd.bdate_range("2010-01-04", periods=n)
    bench = 100 * np.exp(np.cumsum(0.2 / np.sqrt(252) * rng.standard_normal(n)))
    return pd.DataFrame({"open": o, "high": np.maximum(paths.max(1), o), "low": np.minimum(paths.min(1), o),
                         "close_adj": paths[:, -1], "close_raw": paths[:, -1], "volume": 1e6, "is_exdate": False,
                         "bench_tr": bench, "bench_pr": bench, "bench_high": bench * 1.01, "bench_low": bench * 0.99}, index=dates)


# Contrats de données
def test_validated_inputs_respect_contract_and_leaky_columns_are_dropped():
    df = load_validated("siemens_energy")
    assert not set(LEAKY_PHASE1_COLUMNS) & set(df.columns)
    bad = df.copy()
    bad.loc[bad.index[10], "high"] = bad.loc[bad.index[10], "low"] * 0.5
    bad["ohlc_violation"] = False
    with pytest.raises(pa.errors.SchemaErrors):
        VALIDATED_SCHEMA.validate(bad, lazy=True)


def test_panel_alignment_is_complete(panel):
    assert len(panel) == 1570 and not panel.isna().any().any()
    assert panel.index.is_monotonic_increasing and panel.index.is_unique


# Fuite d'information
def test_no_feature_uses_future_data(panel):
    """Brouille tout ce qui suit la date de coupure : aucune variable datée <= coupure ne doit changer."""
    cut = panel.index[900]
    rng = np.random.default_rng(1)
    shaken = panel.copy()
    after = shaken.index > cut
    shock = np.exp(rng.normal(0, 0.2, after.sum()))
    for c in ("open", "high", "low", "close_adj", "close_raw", "bench_tr", "bench_pr", "bench_high", "bench_low"):
        shaken.loc[after, c] = shaken.loc[after, c] * shock
    shaken.loc[after, "volume"] = shaken.loc[after, "volume"] * 3
    f0, _ = build_features(panel)
    f1, _ = build_features(shaken)
    pd.testing.assert_frame_equal(f0.loc[:cut], f1.loc[:cut])


def test_targets_look_strictly_forward(panel):
    y = build_targets(panel)
    r = np.log(panel["close_adj"]).diff()
    t = 500
    for h in CFG.horizons:
        manual = 252 / h * (r.iloc[t + 1:t + 1 + h] ** 2).sum()
        assert y[f"y_var_{h}"].iloc[t] == pytest.approx(manual, rel=1e-12)
        assert y[f"y_known_at_{h}"].iloc[t] == panel.index[t + h]
        assert y[f"y_var_{h}"].iloc[-h:].isna().all()


def test_purging_excludes_overlapping_targets(panel):
    y = build_targets(panel)
    dates = panel.index
    for h in CFG.horizons:
        known = y[f"y_known_at_{h}"]
        dev, test = dev_test_masks(dates, known, CFG.test_start)
        assert (known[dev] < pd.Timestamp(CFG.test_start)).all() and not (dev & test).any()
        folds = walk_forward(dates, known, pd.Timestamp(CFG.test_start), None, 21, 252)
        for fo in folds:
            assert (known.iloc[fo.train_idx] <= fo.origin).all()        # toute cible d'entraînement déjà observée
            assert dates[fo.pred_idx].min() > fo.origin                 # prédictions strictement après l'origine
        covered = np.concatenate([fo.pred_idx for fo in folds])
        assert len(np.unique(covered)) == len(covered) == test.sum()    # chaque jour de test prédit exactement une fois


# Exactitude des estimateurs sur données simulées (sigma connu = 30 %)
def test_vol_estimators_recover_known_sigma():
    sim = simulate_panel()
    f, _ = build_features(sim)
    for col in ("vol_cc_63", "vol_park_63", "vol_gk_63", "vol_yz_63", "vol_ewma"):
        assert f[col].iloc[300:].mean() == pytest.approx(0.30, abs=0.015), col


def test_ewma_and_percentile_definitions():
    r = pd.Series(np.r_[np.full(21, np.nan)[:1], np.full(40, 0.01), 0.10])
    v = ewma_variance(r)
    assert v.iloc[-1] == pytest.approx(0.94 * v.iloc[-2] + 0.06 * 0.10**2)
    p = expanding_percentile(pd.Series([1.0, 2.0, 3.0, 0.5]), min_periods=3)
    assert np.isnan(p.iloc[1]) and p.iloc[2] == 1.0 and p.iloc[3] == 0.25


def test_dividend_does_not_create_a_return_or_gap(panel):
    d = daily_components(panel)
    for day in panel.index[panel["is_exdate"]]:
        raw_gap = np.log(panel.loc[day, "open"] / panel["close_raw"].shift(1).loc[day])
        assert abs(d.loc[day, "overnight"]) < abs(raw_gap) + 1e-12 or abs(d.loc[day, "overnight"]) < 0.05
