"""Découpages chronologiques avec purge (aucune ligne d'entraînement dont la cible chevauche la période évaluée)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Fold:
    train_idx: np.ndarray   # positions utilisables pour l'estimation
    pred_idx: np.ndarray    # positions prédites avec cette estimation
    origin: pd.Timestamp    # origine de la prévision (dernière clôture connue lors de l'estimation)


def usable_for_training(known_at: pd.Series, origin: pd.Timestamp) -> np.ndarray:
    """Lignes dont la cible est entièrement observée à la clôture de `origin` (règle de purge)."""
    return np.flatnonzero((known_at.notna() & (known_at <= origin)).to_numpy())


def walk_forward(dates: pd.DatetimeIndex, known_at: pd.Series, start: pd.Timestamp, end: pd.Timestamp | None,
                 refit_every: int, min_train: int) -> list[Fold]:
    """Walk-forward en fenêtre croissante.

    À chaque origine (la séance précédant la première séance prédite), le modèle est estimé sur les lignes dont la
    cible est déjà connue, puis prédit les `refit_every` séances suivantes avec des paramètres figés.
    """
    pos = np.flatnonzero((dates >= start) & ((dates <= end) if end is not None else True))
    folds = []
    for k in range(0, len(pos), refit_every):
        block = pos[k:k + refit_every]
        origin = dates[block[0] - 1]
        train = usable_for_training(known_at, origin)
        if len(train) >= min_train:
            folds.append(Fold(train, block, origin))
    return folds


def dev_test_masks(dates: pd.DatetimeIndex, known_at: pd.Series, test_start: str) -> tuple[np.ndarray, np.ndarray]:
    """Lignes de développement = cibles entièrement connues avant le début de la période de test (purgées) ; lignes de test = à partir de test_start."""
    ts = pd.Timestamp(test_start)
    dev = (dates < ts) & (known_at < ts).to_numpy()
    test = dates >= ts
    return dev, test
