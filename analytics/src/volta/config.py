"""Source unique de vérité pour tous les paramètres de la phase 2 (consignés dans le manifeste de chaque exécution)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

ANALYTICS = Path(__file__).resolve().parents[2]
REPO = ANALYTICS.parent
VALIDATED = REPO / "data-research" / "validated"
DATA_OUT = ANALYTICS / "data"
REPORTS = ANALYTICS / "reports"


@dataclass(frozen=True)
class Config:
    seed: int = 42
    trading_days: int = 252
    # fenêtres des variables explicatives (en séances)
    vol_windows: tuple[int, ...] = (5, 10, 21, 63, 126, 252)
    beta_windows: tuple[int, ...] = (63, 126, 252)
    ewma_lambda: float = 0.94
    percentile_min_history: int = 252
    var_levels: tuple[float, ...] = (0.95, 0.99)
    var_window: int = 250
    volume_window: int = 60
    # cibles de prévision : volatilité réalisée sur les h séances suivantes
    horizons: tuple[int, ...] = (5, 21)
    # découpage chronologique : tout ce qui suit test_start n'est utilisé qu'une fois, à la fin
    test_start: str = "2025-01-01"
    refit_every: int = 21            # fréquence de réestimation du walk-forward (en séances)
    cv_folds: int = 4                # plis walk-forward dans la période de développement
    min_train_sessions: int = 252    # la première estimation nécessite un an de variables
    instruments: dict = field(default_factory=lambda: {
        "asset": "siemens_energy", "bench_tr": "dax", "bench_pr": "dax_price"})

    def as_dict(self) -> dict:
        return asdict(self)


CFG = Config()
