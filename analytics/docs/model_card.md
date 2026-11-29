# Fiche modèle : prévision de la volatilité (phase 2)

**Usage prévu :** fournir à un gérant de portefeuille une estimation, issue de modèles, de la volatilité annualisée de Siemens Energy sur les 5 et 21 prochaines séances, ainsi qu'une VaR à 1 jour, comme contexte à côté des mesures de risque descriptives. Ce n'est **pas** un signal de trading.

**Recommandé en production :**
- **Prévision de volatilité :** EWMA (λ = 0,94), avec GJR-GARCH(1,1,1) à loi de Student comme second regard. Sur la période de test 2025-2026, aucun modèle ne fait significativement mieux que l'EWMA. HAR, GARCH-t et GJR-GARCH-t lui sont statistiquement équivalents ; Ridge et LightGBM font significativement moins bien.
- **VaR à 1 jour :** simulation historique filtrée (résidus standardisés par l'EWMA, 250 jours) à 99 %. Elle passe les tests de Kupiec et de Christoffersen sur la période de test (8 dépassements pour 4,8 attendus, p conjoint = 0,36).

| | |
|---|---|
| Entrées | Variables point-in-time à la clôture du jour t (`docs/data_card.md`) |
| Sortie | Vol. et variance annualisées sur t+1…t+h, h ∈ {5, 21} ; VaR à 1 jour à 95/99 % |
| Entraînement | Fenêtre croissante, réestimation toutes les 21 séances. Seules les lignes dont la cible est observée à l'origine sont utilisées |
| Sélection | Grille LightGBM et calibrage de la variance choisis sur le walk-forward de développement (2022-04 → 2024-12) |
| Évaluation | Test du 02/01/2025 à la dernière date, utilisé une seule fois. Métriques : QLIKE, RMSE du log de la vol., MAE en points de vol., Mincer-Zarnowitz ; Diebold-Mariano avec erreurs HAC ; sous-ensemble par régime (percentile de vol. ≥ 0,8) |
| Chiffres clés (test, QLIKE, h = 21) | GJR-t 0,224, EWMA 0,224, HAR 0,227, GARCH-t 0,227, Ridge 0,265, naïf 0,270, LightGBM 0,341 |
| Incertitude | RMSE du log de la vol. ≈ 0,29 à h = 21 (marge de prévision d'environ ×/÷ 1,33). R² de Mincer-Zarnowitz ≤ 0,12 pour tous les modèles |

**Limites et risques**
- **Les sauts dominent :** la persistance estimée de GJR-t est de 0,70 (demi-vie de 2 jours) et le ν de Student ≈ 4. Les prévisions à plusieurs jours reviennent vite vers 45 à 48 % et ne peuvent pas anticiper des événements comme le retrait des prévisions de juin 2023 ou le choc DeepSeek de janvier 2025.
- **Changement de régime :** la période de développement contient deux journées à −35 % ; la période de test est une forte hausse. Le facteur de calibrage de la variance (environ 2) transporte les sauts de 2023 vers l'avant : HAR prévoit trop haut.
- **VaR à 95 % :** trop de dépassements pour tous les modèles (7 à 8,5 % au lieu de 5 %). Afficher le backtest à côté du chiffre.
- **Données :** source non officielle, un seul actif, 6 ans. Relancer tout le pipeline et ses tests après chaque mise à jour des données.

**Surveillance à mettre en place dans VOLTA**
- Nombre glissant de dépassements de VaR avec la p-value de Kupiec.
- QLIKE glissant de l'EWMA face à GJR.
- Alerte quand la vol. réalisée sort de la marge de prévision plus de 5 séances.
- Comparaison des manifestes de données à chaque mise à jour.

**Reproduire :** `bash run_all.sh` (reconstruit variables, diagnostics, évaluation et export du dashboard, puis lance les tests). Les résultats sont identiques à l'octet d'une exécution à l'autre.
