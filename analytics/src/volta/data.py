"""Charge les jeux validés de la phase 1, applique les contrats de données et construit le panel aligné.

Règles de préparation (voir docs/methodology_phase2.md) :
- entrée = fichiers validés de la phase 1 uniquement (jamais le brut) ; leur SHA-256 est consigné dans le manifeste ;
- les contrats sont vérifiés avec pandera avant tout calcul (échec immédiat, aucune conversion silencieuse) ;
- l'actif et les benchmarks sont joints sur leurs séances communes, puis les rendements sont calculés
  (même intervalle sur les deux jambes) ;
- aucun forward-fill, aucune imputation de prix, aucune suppression des rendements extrêmes ;
- les colonnes de signalement de la phase 1 calculées sur tout l'échantillon (ret_flag, gap_flag, volume_spike)
  sont SUPPRIMÉES : elles utilisent de l'information future et provoqueraient une fuite dans tout modèle.
"""
from __future__ import annotations

import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pandera.pandas as pa

from .config import CFG, VALIDATED

LEAKY_PHASE1_COLUMNS = ["ret_flag", "gap_flag", "volume_spike"]  # calculé avec la médiane / MAD de tout l'échantillon

VALIDATED_SCHEMA = pa.DataFrameSchema(
    {
        "symbol": pa.Column(str, nullable=False),
        "date": pa.Column("datetime64[ms]", unique=True, nullable=False),
        "open": pa.Column(float, pa.Check.gt(0)),
        "high": pa.Column(float, pa.Check.gt(0)),
        "low": pa.Column(float, pa.Check.gt(0)),
        "close": pa.Column(float, pa.Check.gt(0)),
        "adj_close": pa.Column(float, pa.Check.gt(0)),
        "volume": pa.Column("Int64", pa.Check.ge(0)),
        "ohlc_violation": pa.Column(bool, pa.Check.isin([False])),
    },
    checks=[
        pa.Check(lambda d: d["date"].is_monotonic_increasing, error="dates not sorted"),
        pa.Check(lambda d: (d["high"] >= d[["open", "close", "low"]].max(axis=1)).all(), error="high below open/close/low"),
        pa.Check(lambda d: (d["low"] <= d[["open", "close"]].min(axis=1)).all(), error="low above open/close"),
        pa.Check(lambda d: (d["adj_close"] / d["close"]).between(0.5, 1.0 + 1e-6).all(), error="implausible adjustment factor"),
    ],
    strict=False,
    coerce=False,
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_validated(slug: str, folder: Path = VALIDATED) -> pd.DataFrame:
    df = pd.read_parquet(folder / f"{slug}_validated.parquet")
    df["symbol"] = df["symbol"].astype(str)
    VALIDATED_SCHEMA.validate(df, lazy=True)
    return df.drop(columns=[c for c in LEAKY_PHASE1_COLUMNS if c in df.columns])


def build_panel(folder: Path = VALIDATED) -> tuple[pd.DataFrame, dict]:
    """Panel quotidien aligné, indexé par date de séance, limité à la période de cotation de l'actif.

    OHLC ajusté = OHLC brut x (adj_close / close) du même jour : les ratios intrajournaliers sont inchangés
    et l'écart d'ouverture ne contient pas la baisse liée au détachement du dividende.
    """
    names = CFG.instruments
    a = load_validated(names["asset"], folder)
    tr = load_validated(names["bench_tr"], folder)
    pr = load_validated(names["bench_pr"], folder)
    f = a["adj_close"] / a["close"]
    panel = pd.DataFrame({
        "date": a["date"], "open": a["open"] * f, "high": a["high"] * f, "low": a["low"] * f,
        "close_adj": a["adj_close"], "close_raw": a["close"], "volume": a["volume"].astype("float64"),
        "is_exdate": a["corporate_action_exdate"].astype(bool),
    }).set_index("date")
    bench = pd.concat({"bench_tr": tr.set_index("date")["close"], "bench_pr": pr.set_index("date")["close"],
                       "bench_high": pr.set_index("date")["high"], "bench_low": pr.set_index("date")["low"]}, axis=1)
    before = len(panel)
    panel = panel.join(bench, how="inner")
    lost = before - len(panel)
    if lost:
        raise ValueError(f"{lost} séances de l'actif sans valeur de benchmark : l'alignement doit être examiné, pas comblé")
    if panel.isna().any().any():
        raise ValueError(f"NaN dans le panel aligné : {panel.isna().sum()[panel.isna().sum() > 0].to_dict()}")
    inputs = {s: {"path": str((folder / f"{s}_validated.parquet").relative_to(folder.parents[1])),
                  "sha256": sha256(folder / f"{s}_validated.parquet")} for s in names.values()}
    return panel, inputs


def run_manifest(inputs: dict, outputs: dict, extra: dict | None = None) -> dict:
    import arch, lightgbm, pandera, sklearn, statsmodels  # noqa: E401

    return {
        "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": CFG.as_dict(), "inputs": inputs, "outputs": outputs,
        "environment": {"python": platform.python_version(), "pandas": pd.__version__, "numpy": np.__version__,
                        "pandera": pandera.__version__, "statsmodels": statsmodels.__version__, "arch": arch.__version__,
                        "scikit-learn": sklearn.__version__, "lightgbm": lightgbm.__version__},
        **(extra or {}),
    }


def write_json(obj: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str))
