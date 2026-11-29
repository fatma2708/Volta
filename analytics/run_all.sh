#!/usr/bin/env bash
# Reconstruit la phase 2 de bout en bout : variables -> diagnostics -> évaluation walk-forward -> tests.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=src
python scripts/build_features.py
python -W ignore scripts/run_diagnostics.py > /dev/null
python -W ignore scripts/run_forecast_eval.py
python -W ignore scripts/export_dashboard_data.py
python -m pytest -q -W ignore
