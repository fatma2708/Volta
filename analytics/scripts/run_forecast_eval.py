"""Évaluation walk-forward des prévisionnistes de volatilité + backtests de VaR.

Protocole (docs/methodology_phase2.md) :
1. Période de développement (2022-04 -> 2024-12) : walk-forward, sert à choisir les hyperparamètres de LightGBM.
2. Période de test (2025-01 -> dernière date) : utilisée une seule fois, tous les choix étant figés. Fenêtre croissante,
   réestimation toutes les 21 séances, lignes d'entraînement purgées pour qu'aucune cible ne chevauche l'origine.
Lancement : PYTHONPATH=src python scripts/run_forecast_eval.py
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from volta import models as M  # noqa: E402
from volta.config import CFG, DATA_OUT, REPORTS  # noqa: E402
from volta.data import run_manifest, sha256, write_json  # noqa: E402
from volta.evaluation import diebold_mariano, forecast_metrics, qlike, var_backtest  # noqa: E402
from volta.splits import walk_forward  # noqa: E402

DEV_EVAL_START = pd.Timestamp("2022-04-01")
TEST_START = pd.Timestamp(CFG.test_start)
BLUE, ORANGE, AQUA, YELLOW, INK, INK2, GRID = "#257de0", "#f47230", "#00b894", "#f2a600", "#191919", "#666666", "#e6e6e6"


from volta.models import REGRESSIONS, oos_calibrate  # noqa: E402


def run_models(table, folds, h, garch, gjr, lgbm_params, calibrate=True):
    preds = {k: [] for k in ("naive_rv21", "ewma", "har", "ridge", "lightgbm", "garch_t", "gjr_garch_t")}
    for fo in folds:
        preds["naive_rv21"].append(M.naive(table, fo, h))
        preds["ewma"].append(M.ewma(table, fo, h))
        preds["har"].append(M.har(table, fo, h))
        preds["ridge"].append(M.ridge(table, fo, h))
        preds["lightgbm"].append(M.lightgbm(table, fo, h, lgbm_params))
        preds["garch_t"].append(garch.predict(table, fo, h))
        preds["gjr_garch_t"].append(gjr.predict(table, fo, h))
    calib = {}
    if calibrate:
        for k in REGRESSIONS:
            preds[k], calib[k] = oos_calibrate(preds[k], folds, table, h)
    return {k: pd.concat(v) for k, v in preds.items()}, calib


def main() -> None:
    t0 = time.time()
    np.random.seed(CFG.seed)
    table = pd.read_parquet(DATA_OUT / "features.parquet")
    dates = table.index
    r = table["ret_1d"]
    garch, gjr = M.GarchForecaster(r, asym=False), M.GarchForecaster(r, asym=True)
    rows, dm_rows, sel_rows, preds_out, calib_rows = [], [], [], [], []
    chosen = {}
    for h in CFG.horizons:
        known = table[f"y_known_at_{h}"]
        dev_end = dates[dates < TEST_START][-1]
        dev_folds = walk_forward(dates, known, DEV_EVAL_START, dev_end, CFG.refit_every, CFG.min_train_sessions)
        y_l, y_v = table[f"y_logvol_{h}"], table[f"y_var_{h}"]
        dev_scored = known < TEST_START  # lignes de développement dont la cible est entièrement dans la période de développement

        # 1. choix des hyperparamètres sur le développement uniquement
        for name, params in M.LGBM_GRID.items():
            blocks, _ = oos_calibrate([M.lightgbm(table, fo, h, params) for fo in dev_folds], dev_folds, table, h)
            f = pd.concat(blocks)
            f = f[dev_scored.reindex(f.index)]
            sel_rows.append({"h": h, "config": name, **params, **forecast_metrics(y_l, y_v, f)})
        best = min((s for s in sel_rows if s["h"] == h), key=lambda s: s["qlike"])["config"]
        chosen[h] = best

        # 2. tous les modèles : un seul walk-forward continu (2022-04 -> fin) pour que le calibrage se transmette ; score par période
        all_folds = walk_forward(dates, known, DEV_EVAL_START, None, CFG.refit_every, CFG.min_train_sessions)
        P_all, calib = run_models(table, all_folds, h, garch, gjr, M.LGBM_GRID[best])
        calib_rows.extend({"h": h, "model": k, **c} for k, v in calib.items() for c in v)
        for period in ("dev", "test"):
            P = {k: (v[dev_scored.reindex(v.index).to_numpy()] if period == "dev" else v[v.index >= TEST_START]) for k, v in P_all.items()}
            for name, f in P.items():
                rows.append({"h": h, "period": period, "subset": "all", "model": name, **forecast_metrics(y_l, y_v, f)})
                if period == "test":
                    hv = table["vol21_pctile"].reindex(f.index) >= 0.8
                    rows.append({"h": h, "period": period, "subset": "high_vol (pctile>=0.8)", "model": name, **forecast_metrics(y_l, y_v, f[hv])})
                    preds_out.append(f.assign(model=name, h=h))
            if period == "test":
                base = pd.Series(qlike(y_v.reindex(P["har"].index).to_numpy(), P["har"]["var"].to_numpy()), index=P["har"].index)
                for name, f in P.items():
                    if name == "har":
                        continue
                    loss = pd.Series(qlike(y_v.reindex(f.index).to_numpy(), f["var"].to_numpy()), index=f.index)
                    dm_rows.append({"h": h, "model": name, "vs": "har", **diebold_mariano(loss, base, h)})

    metrics = pd.DataFrame(rows)
    metrics.to_csv(REPORTS / "forecast_metrics.csv", index=False, float_format="%.6g")
    pd.DataFrame(dm_rows).to_csv(REPORTS / "diebold_mariano_test.csv", index=False, float_format="%.6g")
    pd.DataFrame(sel_rows).to_csv(REPORTS / "lightgbm_selection_dev.csv", index=False, float_format="%.6g")
    pd.DataFrame(calib_rows).to_csv(REPORTS / "variance_calibration_factors.csv", index=False, float_format="%.6g")
    preds = pd.concat(preds_out)
    preds.to_parquet(DATA_OUT / "test_predictions.parquet")

    # 3. backtests de VaR sur la période de test (horizon 1 jour)
    h_any = CFG.horizons[0]
    folds = walk_forward(dates, table[f"y_known_at_{h_any}"], TEST_START, None, CFG.refit_every, CFG.min_train_sessions)
    var_rows = []
    test_idx = dates >= TEST_START
    for lvl in CFG.var_levels:
        tag = int(round(lvl * 100))
        gjr_var = pd.concat([gjr.var_1d(table, fo, lvl) for fo in folds])
        candidates = {"historical_250": table.loc[test_idx, f"var_hist_{tag}"], "filtered_hs_ewma": table.loc[test_idx, f"var_fhs_{tag}"],
                      "gjr_garch_t": gjr_var}
        for name, v in candidates.items():
            var_rows.append({"level": lvl, "model": name, **var_backtest(table.loc[test_idx, "y_ret_next"], v.reindex(dates[test_idx]), lvl)})
    pd.DataFrame(var_rows).to_csv(REPORTS / "var_backtest_test.csv", index=False, float_format="%.6g")

    # 4. interprétabilité : importance (gain) de la dernière estimation LightGBM, par horizon
    imp = []
    for h in CFG.horizons:
        fo = walk_forward(dates, table[f"y_known_at_{h}"], TEST_START, None, CFG.refit_every, CFG.min_train_sessions)[-1]
        _, model = M.lightgbm(table, fo, h, M.LGBM_GRID[chosen[h]], return_model=True)
        g = model.booster_.feature_importance("gain")
        imp += [{"h": h, "feature": f, "gain_share": float(v / g.sum())} for f, v in zip(M.ML_FEATURES, g)]
    pd.DataFrame(imp).sort_values(["h", "gain_share"], ascending=[True, False]).to_csv(REPORTS / "feature_importance_lightgbm.csv", index=False, float_format="%.4f")

    figure(table, preds)
    summary = metrics[(metrics.period == "test") & (metrics.subset == "all")].pivot(index="model", columns="h", values="qlike")
    entry = {"run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seconds": round(time.time() - t0, 1),
             "features_sha256": sha256(DATA_OUT / "features.parquet"), "lightgbm_chosen": chosen,
             "test_qlike": {str(k): v for k, v in summary.to_dict().items()}}
    with open(REPORTS / "experiment_log.jsonl", "a") as fh:
        fh.write(json.dumps(entry) + "\n")
    write_json(run_manifest(json.load(open(DATA_OUT / "manifest_features.json"))["inputs"],
                            {p.name: sha256(p) for p in sorted(REPORTS.glob("*.csv"))}, {"lightgbm_chosen": chosen}),
               REPORTS / "manifest_eval.json")
    print(json.dumps(entry, indent=1))


def figure(table, preds):
    h = max(CFG.horizons)
    p = preds[preds.h == h]
    real = np.exp(table[f"y_logvol_{h}"]).reindex(p.index.unique()) * 100
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(real.index, real, color="#191919", lw=1.6, label=f"vol. réalisée, {h} séances suivantes")
    for name, colr in (("HAR", BLUE), ("GJR-GARCH-t", ORANGE), ("LightGBM", AQUA), ("Naïf (vol. 21 j)", YELLOW)):
        s = p[p.model == {"HAR": "har", "GJR-GARCH-t": "gjr_garch_t", "LightGBM": "lightgbm", "Naïf (vol. 21 j)": "naive_rv21"}[name]]
        ax.plot(s.index, np.sqrt(s["var"]) * 100, color=colr, lw=1.2, label=name)
    ax.set_title(f"Période de test : prévisions de volatilité à {h} séances face au réalisé (% annualisé)", loc="left", fontsize=11, color=INK, fontweight="bold")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.tick_params(colors=INK2, labelsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=8, ncol=3)
    fig.tight_layout()
    fig.savefig(REPORTS / "figures" / f"forecasts_test_h{h}.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
