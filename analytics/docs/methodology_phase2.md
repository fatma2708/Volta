# Phase 2 : méthodologie de préparation des données et de modélisation

En résumé :
- Les données sont préparées point-in-time et chaque étape est testée contre les fuites d'information.
- Sur une période de test de 23 mois, aucun modèle ne bat la simple volatilité EWMA de façon statistiquement significative. EWMA, GARCH et HAR sont statistiquement indiscernables ; LightGBM et Ridge font significativement moins bien.
- Pour la VaR à 1 jour à 99 %, la simulation historique filtrée (EWMA) et GJR-GARCH ne sont pas rejetées par les backtests (ce qui ne prouve pas une calibration parfaite) ; la VaR historique simple est rejetée.
- La volatilité de Siemens Energy est dominée par des sauts, ce qui limite ce que peut faire n'importe quel prévisionniste. Le dashboard doit donc mettre en avant des mesures de risque descriptives et présenter les prévisions avec leur incertitude.

## 1. Bonnes pratiques de ML appliquées

| Pratique | Mise en œuvre | Où |
|---|---|---|
| Source unique de vérité pour les paramètres | Dataclass `Config` figée, consignée dans chaque manifeste | `src/volta/config.py` |
| Contrats de données | Schémas pandera sur les entrées (prix > 0, cohérence OHLC, dates triées et uniques, facteur d'ajustement plausible) et sur les variables (plages, aucune valeur infinie). Le pipeline échoue au lieu de convertir silencieusement | `data.py`, `scripts/build_features.py` |
| Traçabilité des données | SHA-256 de chaque entrée et sortie, et versions des bibliothèques, dans `manifest_*.json` | `data/`, `reports/` |
| Ni imputation ni suppression des valeurs extrêmes | Aucun forward-fill ; les journées à −37 % et −35 % sont conservées. La winsorisation n'est utilisée qu'à l'intérieur d'un test de diagnostic | `data.py`, `diagnostics.py` |
| Retrait des entrées qui fuient | Les signalements de la phase 1 `ret_flag`, `gap_flag` et `volume_spike` utilisent la médiane / MAD de tout l'échantillon : ils sont supprimés avant la modélisation | `data.py` |
| Variables point-in-time | Une variable datée t utilise les données jusqu'à la clôture de t. Percentiles et z-scores en fenêtre croissante | `features.py` |
| Test de fuite | Toutes les données postérieures à une date de coupure sont brouillées ; aucune variable jusqu'à cette date ne doit changer | `tests/test_features.py` |
| Cibles explicites | Volatilité réalisée sur t+1…t+h, et date à laquelle la cible devient observable (`y_known_at_h`) | `features.py` |
| Découpage chronologique avec purge | Développement avant le 01/01/2025, test ensuite. Les 21 lignes dont la cible chevauche la période de test sont purgées | `splits.py` |
| Évaluation walk-forward | Fenêtre croissante, réestimation toutes les 21 séances. Une ligne n'est utilisable pour l'entraînement que si sa cible est connue à l'origine | `splits.py`, `run_forecast_eval.py` |
| Normalisation dans le pipeline | StandardScaler + Ridge dans un même Pipeline sklearn, estimé à chaque pli. La validation croisée interne de Ridge utilise TimeSeriesSplit avec un écart de h | `models.py` |
| Choix des hyperparamètres sans le jeu de test | La grille LightGBM (4 configurations) et la méthode de calibrage sont choisies uniquement sur le walk-forward de développement | `run_forecast_eval.py` |
| Références solides d'abord | Naïf (dernière vol. 21 jours), EWMA, HAR, GARCH-t et GJR-GARCH-t avant tout ML | `models.py` |
| Fonction de perte adaptée | QLIKE sur la variance (robuste au bruit de la mesure réalisée, Patton 2011), plus RMSE sur le log de la vol., MAE en points de vol., Mincer-Zarnowitz | `evaluation.py` |
| Significativité, pas seulement classement | Tests de Diebold-Mariano avec erreurs de Newey-West (h − 1 retards, car les cibles se chevauchent) | `evaluation.py` |
| Évaluation conditionnelle au régime | Métriques de test aussi sur les jours de forte volatilité (percentile ≥ 0,8) | `forecast_metrics.csv` |
| Backtests de risque | Kupiec (couverture), Christoffersen (indépendance), test conjoint, à 95 % et 99 % | `evaluation.py` |
| Interprétabilité | Importance (gain) de LightGBM ; contrôle de redondance (14 paires de variables avec \|ρ\| > 0,95, d'où un jeu ML réduit à 24 variables) | `reports/` |
| Reproductibilité | Graine fixe, LightGBM déterministe, mono-thread ; une reconstruction complète donne des rapports identiques à l'octet (vérifié) | `experiment_log.jsonl` |
| Suivi des expériences | Chaque exécution est ajoutée à un journal JSONL, y compris les variantes abandonnées et la raison de leur abandon | `reports/experiment_log.jsonl` |
| Tests | 14 tests : fuite, purge, retrouver un sigma connu, invariance de GARCH aux données futures, calibrage n'utilisant que des erreurs connues, optimum de QLIKE, valeurs de référence des backtests | `tests/` |

Je n'ai utilisé ni MLflow, ni feature store, ni SHAP. Avec un seul actif, 1 570 lignes, un journal JSONL et des manifestes, ils ajouteraient de l'infrastructure sans changer aucune décision. Ils deviendraient utiles avec plusieurs actifs ou des réentraînements planifiés côté serveur.

## 2. Ce que montrent les diagnostics (période de développement du 30/09/2020 au 30/12/2024, 1 085 rendements)

| Test | Résultat | Conséquence pour la modélisation |
|---|---|---|
| ADF / KPSS | log du prix non stationnaire ; rendements stationnaires (ADF p < 0,001) ; log de la vol. ambigu (ADF rejette la racine unitaire, KPSS rejette la stationnarité) | Modéliser les rendements et le log de la vol., jamais le niveau des prix. L'ambiguïté du log de la vol. est typique d'une mémoire longue, ce qui justifie HAR |
| Ljung-Box sur les rendements | p = 0,23 / 0,12 / 0,33 aux retards 5 / 10 / 21 | Aucune dynamique de moyenne exploitable ; modèles de variance à moyenne nulle |
| ARCH-LM sur les rendements au carré | p = 0,96 : aucun regroupement détecté | **Trompeur** : deux journées de saut dominent les carrés |
| Même test, winsorisé à 1 % / 99 % | p = 5·10⁻⁷ ; Ljung-Box sur \|r\| p = 0,001 | Un fort regroupement de la volatilité est bien présent. Les tests sur rendements au carré ne sont pas robustes aux sauts |
| Distribution | asymétrie −4,8, excès de kurtosis 68, loi de Student ajustée ν = 3,8, indice de queue de Hill 2,3 (gauche) et 3,1 (droite) | Les hypothèses gaussiennes sont invalides ; utiliser la loi de Student, QLIKE et la simulation historique filtrée |
| Persistance du log de la vol. (ACF) | 0,29 au retard 21, 0,12 au retard 63 | Persistance modérée : les prévisions reviennent à la moyenne en quelques semaines |
| Effet de levier | corr(r_t, \|r_t+1\|) = −0,06 | Asymétrie faible ; le γ de GJR apporte peu |
| Corrélation avec le DAX | 0,39 | Risque surtout spécifique au titre |

La période de test (2025 → 2026) est un autre régime : le cours triple, sans crise du type 2023. Un modèle figé subirait ce changement de distribution ; le walk-forward en fenêtre croissante avec réestimation mensuelle en est la parade.

## 3. Résultats (période de test du 02/01/2025 au 27/10 ou 18/11/2026 selon l'horizon, 463 à 479 prévisions)

QLIKE (plus bas = mieux). DM = p-value de Diebold-Mariano contre HAR.

| Modèle | h = 5 | p DM | h = 21 | p DM | Jours de forte vol., h = 5 | Jours de forte vol., h = 21 |
|---|---|---|---|---|---|---|
| EWMA (λ = 0,94) | **0,404** | 0,87 | 0,224 | 0,97 | 0,458 | **0,168** |
| GJR-GARCH-t | 0,420 | 0,89 | **0,224** | 0,97 | 0,545 | 0,232 |
| HAR (Garman-Klass) | 0,411 | réf. | 0,227 | réf. | **0,388** | 0,188 |
| GARCH-t | 0,422 | 0,87 | 0,227 | 1,00 | 0,544 | 0,234 |
| Ridge (24 variables) | 0,429 | 0,09 | 0,265 | **0,001** | 0,401 | 0,206 |
| Naïf (dernière vol. 21 jours) | 0,449 | 0,49 | 0,270 | 0,59 | 0,515 | 0,195 |
| LightGBM (24 variables) | 0,501 | **< 0,001** | 0,341 | **< 0,001** | 0,488 | 0,280 |

RMSE la plus basse sur le log de la vol. : GJR-GARCH-t (0,427 à h = 5, 0,288 à h = 21). Le R² de Mincer-Zarnowitz ne dépasse 0,12 pour aucun modèle : la volatilité réalisée future de ce titre est en grande partie imprévisible à partir de son passé.

**Backtest de la VaR à 1 jour (483 jours de test) :**

| Modèle | 99 % : dépassements (4,8 attendus) | p Kupiec | p conjoint | 95 % : dépassements (24,2 attendus) | p Kupiec |
|---|---|---|---|---|---|
| Simulation historique filtrée (EWMA) | 8 | 0,19 | 0,36 | 35 | 0,03 |
| GJR-GARCH-t | 7 | 0,35 | 0,59 | 41 | 0,001 |
| Historique, 250 jours | 12 | **0,006** | 0,013 | 36 | 0,02 |

## 4. Pourquoi les modèles se comportent ainsi

- **GJR-GARCH-t :** persistance 0,70, demi-vie d'environ 2 jours (estimation au 27/10/2026). Avec ν ≈ 4, la loi de Student absorbe les sauts comme des événements de queue : les prévisions à plusieurs jours reviennent presque immédiatement au niveau de long terme (environ 45 à 48 %).
- **HAR :** son facteur de calibrage de la variance hors échantillon vaut environ 2,07. Gonflé par les erreurs des sauts de 2023, il place la prévision haut et à plat (≈ 63 %).
- **LightGBM :**
  - Sa RMSE sur le log de la vol. est proche de celle des autres, mais ses prévisions sont bruitées et mal calibrées.
  - Ses variables les plus importantes sont la baisse depuis le plus haut et le ratio de structure 21/126, qui servent de marqueurs du régime de crise de 2023 et ne se transposent pas à 2025-2026.
  - Avec environ 1 000 cibles quotidiennes qui se chevauchent, il n'y a pas assez d'information indépendante pour 24 variables.

## 5. Décisions testées et consignées

1. **Calibrage de la variance des régressions sur le log de la vol.** Le smearing de Duan in-sample a été remplacé par un facteur estimé sur les erreurs hors échantillon passées du modèle lui-même.
   - La nouvelle méthode est meilleure sur la période de *développement* : LightGBM 1,20 → 0,96 (h = 5), HAR 0,863 → 0,828 (h = 21).
   - Sur la période de test, l'ancienne méthode aurait semblé meilleure pour HAR (0,358 contre 0,411). Nous ne sommes pas revenus en arrière : choisir d'après les résultats de test, c'est espionner le jeu de test. Les deux exécutions figurent dans `experiment_log.jsonl`.
2. **Configuration de LightGBM** choisie sur le développement : « conservative » pour h = 5, « medium » pour h = 21 (`lightgbm_selection_dev.csv`).

## 6. Recommandations pour le dashboard (phase 3)

- **Chiffres de risque principaux :**
  - volatilité réalisée (clôture à clôture et Yang-Zhang, 21 et 63 séances) ;
  - percentile en fenêtre croissante et z-score ;
  - le ratio de structure 21/126 ;
  - volatilité relative et bêta face au DAX ;
  - baisse depuis le plus haut.
- **Prévision :** EWMA comme estimation principale, GJR-GARCH-t comme second regard. Afficher les deux, les présenter comme des estimations de modèles, et ajouter la marge d'erreur historique (RMSE de test ≈ 0,29 en log à h = 21, soit environ ±33 %).
- **VaR :** simulation historique filtrée à 99 %, avec son backtest affiché à côté, et un avertissement indiquant que la VaR à 95 % a été dépassée trop souvent.
- **ML :** aucun modèle de ML dans le produit pour l'instant. À reconsidérer seulement avec davantage d'information :
  - données intrajournalières, pour des mesures réalisées robustes aux sauts ;
  - volatilité implicite ;
  - un panel de titres comparables.
  Tout changement devra être choisi sur la période de développement uniquement.
