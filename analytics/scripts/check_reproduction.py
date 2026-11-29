"""Vérifie que les sorties reconstruites correspondent à celles enregistrées dans le dépôt.

Sur la même machine, la reconstruction est identique à l'octet. D'une machine à l'autre, les calculs
en virgule flottante (optimiseurs GARCH, LightGBM, algèbre linéaire) peuvent différer dans les
derniers chiffres : on compare donc les valeurs avec une tolérance relative de 1e-6.

Usage (depuis la racine du dépôt, après `bash analytics/run_all.sh`) :
    python analytics/scripts/check_reproduction.py
Code de sortie 1 et liste des écarts si une valeur diffère au-delà de la tolérance.
"""
from __future__ import annotations

import io
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
FILES = ["app/data/daily.parquet", "app/data/snapshot.json", "analytics/data/features.parquet",
         "analytics/data/test_predictions.parquet"]
RTOL, ATOL = 1e-6, 1e-9


def committed(path: str) -> bytes:
    """Contenu du fichier tel qu'enregistré dans le dernier commit."""
    return subprocess.run(["git", "show", f"HEAD:{path}"], cwd=ROOT, capture_output=True, check=True).stdout


def compare_frames(a: pd.DataFrame, b: pd.DataFrame) -> list[str]:
    if list(a.columns) != list(b.columns) or not a.index.equals(b.index):
        return ["colonnes ou index différents"]
    issues = []
    for col in a.columns:
        x, y = a[col], b[col]
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            ok = np.isclose(x.to_numpy(float), y.to_numpy(float), rtol=RTOL, atol=ATOL, equal_nan=True)
            if not ok.all():
                issues.append(f"{col} : {int((~ok).sum())} valeurs hors tolérance")
        elif not x.equals(y):
            issues.append(f"{col} : valeurs différentes")
    return issues


def compare_json(a, b, where: str = "") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            return [f"{where} : clés différentes"]
        return [i for k in a for i in compare_json(a[k], b[k], f"{where}.{k}")]
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{where} : longueurs différentes"]
        return [i for k, (x, y) in enumerate(zip(a, b, strict=True)) for i in compare_json(x, y, f"{where}[{k}]")]
    if isinstance(a, float) or isinstance(b, float):
        if a is None or b is None or not math.isclose(a, b, rel_tol=RTOL, abs_tol=ATOL):
            return [f"{where} : {a} contre {b}"]
        return []
    return [] if a == b else [f"{where} : {a!r} contre {b!r}"]


def main() -> int:
    failures = 0
    for path in FILES:
        old = committed(path)
        if path.endswith(".parquet"):
            issues = compare_frames(pd.read_parquet(ROOT / path), pd.read_parquet(io.BytesIO(old)))
        else:
            fresh, saved = json.loads((ROOT / path).read_text()), json.loads(old)
            for d in (fresh, saved):                # l'empreinte des variables dépend des derniers chiffres
                d.get("provenance", {}).pop("features_sha256", None)
            issues = compare_json(fresh, saved)
        print(f"{'OK    ' if not issues else 'ÉCART '} {path}")
        for issue in issues[:10]:
            print(f"       {issue}")
        failures += bool(issues)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
