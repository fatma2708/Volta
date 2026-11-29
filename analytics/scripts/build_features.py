"""Construit la table des variables point-in-time (préparation des données, phase 2).

Sorties : data/features.parquet (+ .csv), data/feature_dictionary.json, data/manifest_features.json
Lancement : PYTHONPATH=src python scripts/build_features.py
"""
import sys
from pathlib import Path

import numpy as np
import pandera.pandas as pa

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from volta.config import CFG, DATA_OUT  # noqa: E402
from volta.data import build_panel, run_manifest, sha256, write_json  # noqa: E402
from volta.features import build_features, build_targets  # noqa: E402
from volta.splits import dev_test_masks  # noqa: E402

FEATURE_SCHEMA = pa.DataFrameSchema(
    {r"^vol_.*": pa.Column(float, pa.Check.ge(0), nullable=True, regex=True),
     r"^(var|es)_.*": pa.Column(float, pa.Check.in_range(0, 1), nullable=True, regex=True),
     "vol21_pctile": pa.Column(float, pa.Check.in_range(0, 1), nullable=True),
     r"^corr_.*": pa.Column(float, pa.Check.in_range(-1, 1), nullable=True, regex=True),
     r"^drawdown_.*": pa.Column(float, pa.Check.in_range(-1, 0), nullable=True, regex=True)},
    checks=[pa.Check(lambda d: ~np.isinf(d.select_dtypes("number")).any().any(), error="infinite values")],
)


def main() -> None:
    panel, inputs = build_panel()
    feats, doc = build_features(panel)
    FEATURE_SCHEMA.validate(feats, lazy=True)
    targets = build_targets(panel)
    table = feats.join(targets)
    dev, test = dev_test_masks(table.index, targets[f"y_known_at_{max(CFG.horizons)}"], CFG.test_start)
    table["split"] = np.where(test, "test", np.where(dev, "dev", "purged"))
    table.index.name = "date"
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    table.to_parquet(DATA_OUT / "features.parquet")
    table.to_csv(DATA_OUT / "features.csv", float_format="%.10g")
    nan_start = {c: (str(feats[c].first_valid_index().date()) if feats[c].first_valid_index() is not None else None) for c in feats}
    dictionary = {c: {"description": doc[c], "first_available": nan_start[c], "missing": int(feats[c].isna().sum())} for c in feats}
    dictionary.update({c: {"description": "target (forward-looking, never a feature)", "missing": int(targets[c].isna().sum())} for c in targets})
    write_json(dictionary, DATA_OUT / "feature_dictionary.json")
    counts = table["split"].value_counts().to_dict()
    write_json(run_manifest(inputs, {"features.parquet": sha256(DATA_OUT / "features.parquet")},
                            {"rows": len(table), "n_features": feats.shape[1], "split_counts": counts,
                             "first_complete_row": str(feats.dropna().index.min().date())}),
               DATA_OUT / "manifest_features.json")
    print(f"{len(table)} lignes, {feats.shape[1]} variables, découpage {counts}")


if __name__ == "__main__":
    main()
