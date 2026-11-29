# Phase 2 : préparation des données et modélisation de la volatilité

Variables point-in-time, diagnostics statistiques et évaluation walk-forward de modèles de prévision de volatilité et de VaR pour Siemens Energy face au DAX. Chaque étape est testée contre les fuites d'information et reproductible à l'octet.

En bref : sur 2025-2026, la simple volatilité EWMA fait aussi bien que n'importe quel modèle (EWMA, GARCH et HAR sont statistiquement à égalité). Le machine learning (Ridge, LightGBM) fait significativement moins bien. Pour la VaR, la simulation historique filtrée passe les backtests à 99 %. Détails : `docs/methodology_phase2.md`.

```bash
pip install -r requirements.txt
bash run_all.sh          # variables -> diagnostics -> évaluation -> export dashboard -> 14 tests (environ 2 min)
```

| Dossier | Contenu |
|---|---|
| `src/volta/` | `config` (tous les paramètres), `data` (contrats, alignement, manifestes), `features` (variables point-in-time et cibles), `splits` (walk-forward purgé), `diagnostics`, `models` (EWMA, HAR, GARCH-t, GJR-GARCH-t, Ridge, LightGBM, calibrage), `evaluation` (QLIKE, Diebold-Mariano, Kupiec, Christoffersen) |
| `scripts/` | `build_features.py`, `run_diagnostics.py`, `run_forecast_eval.py`, `export_dashboard_data.py` (écrit `../app/data/`), `check_reproduction.py` (compare les sorties reconstruites à celles du dépôt) |
| `data/` | `features.parquet/.csv`, `feature_dictionary.json`, `test_predictions.parquet`, `manifest_features.json` |
| `reports/` | `diagnostics.json`, `forecast_metrics.csv`, `diebold_mariano_test.csv`, `var_backtest_test.csv`, `lightgbm_selection_dev.csv`, `variance_calibration_factors.csv`, `feature_importance_lightgbm.csv`, `experiment_log.jsonl`, `manifest_eval.json`, `figures/` |
| `docs/` | `methodology_phase2.md` (pratiques, diagnostics, résultats, décisions), `data_card.md`, `model_card.md` |
| `tests/` | Fuite d'information, purge, exactitude des estimateurs sur données simulées, invariance des modèles aux données futures, valeurs de référence des pertes et des backtests |

Entrée : `../data-research/validated/` (phase 1). Leurs empreintes sont consignées dans chaque manifeste.

Les fichiers de sortie (colonnes, clés JSON, noms de modèles) restent en anglais : ce sont des identifiants lus par le code et par l'app.
