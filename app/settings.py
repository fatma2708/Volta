"""Réglages et libellés du dashboard : un seul endroit pour les modifier."""
from __future__ import annotations

from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
TRADING_DAYS = 252

# Choix proposés dans la barre latérale -> paramètre technique
BENCHMARKS = {"DAX rendement total": "bench_tr", "DAX prix": "bench_pr"}
PERIODS = {"1 an": 252, "3 ans": 756, "5 ans": 1260, "Tout": None}   # en séances ; None = depuis la cotation
WINDOWS = {"21 j": 21, "63 j": 63, "126 j": 126}
BETA_WINDOW = 252                                                     # bêta « 1 an »

# Fraîcheur des données (affichée sous le titre)
FRESHNESS_NOTE = ("Données Yahoo Finance auditées. Les séances provisoires, que le fournisseur peut encore réviser, sont "
                  "exclues : celle du 26 nov. 2026, incomplète lors de la récupération du 27 nov., n'est pas utilisée.")

# Seuils du verdict (percentile de la volatilité du jour dans la période choisie)
EXTREME_PCT, HIGH_PCT, LOW_PCT = 0.95, 0.80, 0.20
TREND_UP, TREND_DOWN = 1.10, 0.90                                     # vol. courte / vol. 126 j

# Palette validée (daltonisme et contraste) : ordre fixe des séries
BLUE, ORANGE, TEAL, AMBER = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK_SOFT, LINE, PAGE, CARD, MUTED = "#191919", "#666666", "#e4e2e2", "#f9f9f9", "#ffffff", "#f2f0f0"
GOOD, BAD = "#006b55", "#ba1a1a"

# Noms affichés des modèles
MODEL_NAMES = {"ewma": "EWMA", "gjr_garch_t": "GJR-GARCH-t", "garch_t": "GARCH-t", "har": "HAR", "ridge": "Ridge (ML)",
               "naive_rv21": "Naïf (vol. 21 j)", "lightgbm": "LightGBM (ML)"}
VAR_MODEL_NAMES = {"filtered_hs_ewma": "Simulation historique filtrée", "gjr_garch_t": "GJR-GARCH-t",
                   "historical_250": "Historique 250 jours"}

# Étiquettes courtes des événements annotés sur les graphiques (causes vérifiées dans la presse)
EVENT_LABELS = {"2023-06-23": "juin 2023 : prévisions retirées (Siemens Gamesa)",
                "2023-10-26": "oct. 2023 : demande de garanties publiques",
                "2025-01-27": "janv. 2025 : choc DeepSeek",
                "2024-11-13": "nov. 2024 : résultats, objectifs relevés"}

# Jour de choc : |rendement| > SHOCK_K fois la volatilité EWMA quotidienne connue la veille
SHOCK_K = 3

# Fenêtres du cône de volatilité (en séances)
CONE_WINDOWS = (5, 10, 21, 63, 126, 252)
