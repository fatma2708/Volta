"""Précalcule tout ce qu'affiche le dashboard : l'app ne fait que lire des fichiers (démarrage rapide, aucune estimation).

Sorties (app/data/) :
    daily.parquet   une ligne par séance : prix, benchmarks, variables point-in-time
    snapshot.json   prévisions du jour, paramètres GJR, backtests, comparaison des modèles, événements, provenance
Lancement : PYTHONPATH=src python scripts/export_dashboard_data.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from volta import models as M  # noqa: E402
from volta.config import CFG, DATA_OUT, REPORTS, REPO  # noqa: E402
from volta.data import build_panel, sha256  # noqa: E402

APP_DATA = REPO / "app" / "data"

# Causes vérifiées dans la presse (voir data-research/research/data_quality_audit.md)
EVENTS = {
    "2023-06-23": "Prévisions de bénéfice retirées : défauts de qualité des éoliennes Siemens Gamesa",
    "2023-10-26": "Négociations avec l'État allemand sur des garanties publiques",
    "2025-01-27": "Choc DeepSeek : chute des valeurs liées à la demande d'électricité de l'IA",
    "2024-11-13": "Résultats annuels 2024, objectifs 2028 relevés",
}


def main() -> None:
    APP_DATA.mkdir(parents=True, exist_ok=True)
    panel, inputs = build_panel()
    feats = pd.read_parquet(DATA_OUT / "features.parquet")
    keep = [c for c in feats.columns if not c.startswith("y_") and c not in ("split", "is_exdate")]
    daily = panel.join(feats[keep])
    daily.index.name = "date"
    daily.to_parquet(APP_DATA / "daily.parquet")

    # prévisions du jour depuis la dernière clôture (estimées sur toutes les données disponibles aujourd'hui)
    last = daily.index[-1]
    r = daily["ret_1d"]
    gjr = M.GarchForecaster(r, asym=True)
    am_res, _ = gjr._fit(last)
    fc = am_res.forecast(horizon=63, reindex=False).variance.iloc[-1]          # variances quotidiennes en %, t+1..t+63
    path = np.sqrt(fc.to_numpy() * CFG.trading_days) / 100                      # trajectoire de la vol. annualisée instantanée
    cum = {h: float(np.sqrt(fc.iloc[:h].sum() * CFG.trading_days / h) / 100) for h in (1, 5, 21, 63)}
    p = am_res.params
    pers = float(p["alpha[1]"] + p["beta[1]"] + 0.5 * p["gamma[1]"])

    metrics = pd.read_csv(REPORTS / "forecast_metrics.csv")
    test = metrics[(metrics.period == "test") & (metrics.subset == "all")]
    dm = pd.read_csv(REPORTS / "diebold_mariano_test.csv")
    var_bt = pd.read_csv(REPORTS / "var_backtest_test.csv")
    diag = json.load(open(REPORTS / "diagnostics.json"))["development_period"]

    bench = np.log(daily["bench_tr"]).diff()
    top = r.abs().sort_values(ascending=False).head(8).index
    moves = [{"date": str(d.date()), "ret": float(np.expm1(r[d])), "dax": float(np.expm1(bench[d])),
              "cause": EVENTS.get(str(d.date()), "")} for d in sorted(top, key=lambda d: -abs(r[d]))]

    snapshot = {
        "as_of": str(last.date()), "first_date": str(daily.index[0].date()), "sessions": int(len(daily)),
        "forecast": {
            "ewma_vol": float(daily["vol_ewma"].iloc[-1]),
            "gjr": {"h1": cum[1], "h5": cum[5], "h21": cum[21], "h63": cum[63],
                    "path": [float(x) for x in path], "params": {k: float(v) for k, v in p.items()},
                    "persistence": pers, "half_life_days": float(np.log(0.5) / np.log(pers)),
                    "long_run_vol": float(np.sqrt(p["omega"] / (1 - pers) * CFG.trading_days) / 100)},
            "test_rmse_logvol": {str(int(h)): float(test[(test.h == h) & (test.model == "ewma")]["rmse_logvol"].iloc[0]) for h in CFG.horizons},
        },
        "model_comparison": test[["h", "model", "n", "qlike", "rmse_logvol", "mae_vol_pp", "mz_r2"]].to_dict("records"),
        "dm_vs_har": dm.to_dict("records"),
        "var_backtest": var_bt.to_dict("records"),
        "largest_moves": moves,
        "diagnostics": {"skew": diag["distribution"]["skew"], "excess_kurtosis": diag["distribution"]["excess_kurtosis"],
                        "t_dof": diag["distribution"]["student_t_dof_fitted"], "hill_left": diag["distribution"]["hill_alpha_left"],
                        "arch_lm_p_raw": diag["arch_lm_5"]["p"], "arch_lm_p_winsorised": diag["robust_clustering_checks"]["arch_lm_5_winsorised"]["p"]},
        "provenance": {"source": "Yahoo Finance chart API (unofficial), retrieved 2026-11-27, audited in data-research/",
                       "inputs": inputs, "features_sha256": sha256(DATA_OUT / "features.parquet"),
                       "test_period": [CFG.test_start, str(last.date())]},
    }
    (APP_DATA / "snapshot.json").write_text(json.dumps(snapshot, indent=2))
    print(f"daily {daily.shape}, au {last.date()} ; GJR h21 {cum[21]:.3f}, EWMA {snapshot['forecast']['ewma_vol']:.3f}, persistance {pers:.3f}")


if __name__ == "__main__":
    main()
