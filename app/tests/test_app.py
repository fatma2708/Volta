"""Tests du dashboard : fonctions de calcul, mise en forme française, et exécution complète
de l'application pour chaque combinaison de réglages de la barre latérale."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
import formatting as F  # noqa: E402
import metrics as M  # noqa: E402
import settings as S  # noqa: E402

TABS = ["Historique", "Est-ce anormal ?", "Comparaison DAX", "Risque extrême", "Prévisions",
        "Méthodologie et données"]


def test_french_number_and_date_formatting():
    assert F.pct(0.786) == "78,6 %"
    assert F.pct(-0.373, signed=True) == "−37,3 %" and F.pct(0.189, signed=True) == "+18,9 %"
    assert F.num(1234.5) == "1 234,5" and F.signed(1.28) == "+1,3" and F.signed(-0.4) == "−0,4"
    assert F.date("2026-11-25") == "25 nov. 2026" and F.ordinal(95) == "95ᵉ" and F.ordinal(1) == "1ᵉʳ"


def test_percentile_and_regime():
    assert M.percentile_of_last(pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])) == 1.0
    assert M.regime(0.96) == ("extrême", "bad") and M.regime(0.85)[0] == "élevée"
    assert M.regime(0.5)[0] == "normale" and M.regime(0.1)[0] == "basse"


def test_last_time_at_least_as_high():
    idx = pd.bdate_range("2024-01-01", periods=8)
    s = pd.Series([1, 5, 2, 1, 1, 3, 4, 5.0], index=idx)          # aujourd'hui 5 ; dernier 5 le 2e jour
    assert M.last_time_at_least(s) == idx[1]
    assert M.last_time_at_least(pd.Series([1, 2, 3.0], index=idx[:3])) is None


def test_rolling_beta_recovers_known_beta():
    rng = np.random.default_rng(0)
    rb = pd.Series(rng.normal(0, 0.01, 2000))
    r = 1.5 * rb + pd.Series(rng.normal(0, 0.01, 2000))
    beta, corr = M.rolling_beta_corr(r, rb, 252)
    assert beta.iloc[-1] == pytest.approx(1.5, abs=0.15) and 0 < corr.iloc[-1] < 1


def test_backtest_verdict_requires_kupiec_and_joint_test():
    assert M.backtest_passed({"p_pof": 0.19, "p_cc": 0.36})
    assert not M.backtest_passed({"p_pof": 0.02, "p_cc": 0.07})   # cas de la VaR historique à 95 %


def test_volatility_cone_is_ordered_and_ends_today():
    idx = pd.bdate_range("2020-01-01", periods=400)
    rng = np.random.default_rng(1)
    daily = pd.DataFrame({f"vol_cc_{w}": 0.3 + 0.05 * rng.standard_normal(400) for w in S.CONE_WINDOWS}, index=idx)
    cone = M.volatility_cone(daily, "Tout")
    assert list(cone.index) == list(S.CONE_WINDOWS)
    assert (cone["min"] <= cone["q25"]).all() and (cone["q25"] <= cone["median"]).all()
    assert (cone["median"] <= cone["q75"]).all() and (cone["q75"] <= cone["max"]).all()
    assert cone.loc[21, "today"] == daily["vol_cc_21"].iloc[-1]


def test_shock_uses_previous_day_volatility_only():
    idx = pd.bdate_range("2024-01-01", periods=5)
    sigma_annual = 0.01 * np.sqrt(S.TRADING_DAYS)                      # 1 % par jour
    daily = pd.DataFrame({"ret_1d": [0.0, 0.02, 0.05, -0.04, 0.0],
                          "vol_ewma": [sigma_annual, sigma_annual, 10.0, sigma_annual, sigma_annual]}, index=idx)
    shocks = M.shock_days(daily, k=3)
    # le 3e jour (+5 %) est comparé à la vol de la veille (1 %) : choc, même si sa propre vol a explosé
    assert shocks.tolist() == [False, False, True, False, False]


@pytest.mark.parametrize("benchmark", list(S.BENCHMARKS))
@pytest.mark.parametrize("period", list(S.PERIODS))
@pytest.mark.parametrize("window", list(S.WINDOWS))
def test_every_tab_renders_for_every_sidebar_setting(benchmark, period, window):
    at = AppTest.from_file(str(APP / "streamlit_app.py"), default_timeout=60).run()
    controls = at.get("button_group")
    controls[0].set_value(benchmark)
    controls[1].set_value(period)
    controls[2].set_value(window)
    at.run()
    assert not at.exception
    for tab in TABS:                                     # les onglets sont calculés à la demande : on les ouvre un par un
        at.session_state["onglet"] = tab
        at.run()
        assert not at.exception, tab


def test_rank_text_never_claims_more_than_all_sessions():
    idx = pd.bdate_range("2024-01-01", periods=5)
    assert M.rank_text(pd.Series([1, 2, 3, 4, 5.0], index=idx)) == "au plus haut de la période"
    assert M.rank_text(pd.Series([1, 2, 5, 4, 3.0], index=idx)) == "plus haute que 50 % des séances"
    assert "100 %" not in M.rank_text(pd.Series(np.r_[np.arange(999.0), 998.5], index=pd.bdate_range("2020-01-01", periods=1000)))


def test_short_rank_label_fits_and_stays_below_100():
    idx = pd.bdate_range("2024-01-01", periods=5)
    assert M.rank_short(pd.Series([1, 2, 3, 4, 5.0], index=idx)) == "record de la période"
    assert M.rank_short(pd.Series([1, 2, 5, 4, 3.0], index=idx)) == "> 50 % des séances"


def test_trend_reference_never_compares_a_window_with_itself():
    assert M.trend_reference(21) == ("vol_cc_126", "son niveau à 6 mois")
    assert M.trend_reference(126)[0] == "vol_cc_252"


def test_backtest_wording_is_a_statistical_verdict():
    assert M.backtest_label({"p_pof": 0.19, "p_cc": 0.36}) == "non rejeté"
    assert M.backtest_label({"p_pof": 0.03, "p_cc": 0.08}) == "rejeté"
