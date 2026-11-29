# Fiche de données : `data/features.parquet`

**De quoi il s'agit :** une table quotidienne de variables point-in-time pour Siemens Energy (ENR.DE, Xetra, EUR), avec le DAX comme benchmark. Elle compte 1 570 séances (du 29/09/2020 au 25/11/2026), 60 variables, des cibles futures à 5 et 21 séances, et une étiquette de découpage.

| Élément | Valeur |
|---|---|
| Source | Fichiers validés de la phase 1 (`data-research/validated/*.parquet`, API chart de Yahoo Finance, récupération du 27/11/2026). Leur SHA-256 figure dans `manifest_features.json` |
| Unité d'observation | Une séance Xetra (date calendaire Europe/Berlin) |
| Prix | OHLC ajusté des dividendes = OHLC brut × (adj_close / close) du même jour. Les deux dates de détachement (25/02/2022, 27/02/2026) ne créent ni rendement ni écart d'ouverture artificiels |
| Benchmark | DAX P (`^GDAXI`, rendement total) pour les rendements, le bêta et la corrélation ; plus haut / plus bas du DAX K (`^GDAXIP`, prix) pour la vol. d'amplitude. Les 1 570 séances sont alignées, aucune ne manque |
| Découpage | `dev` 1 065 lignes (29/09/2020 → 26/11/2024), `purged` 21 lignes (27/11/2024 → 30/12/2024, cible chevauchant 2025), `test` 484 lignes (02/01/2025 → 25/11/2026) |
| Valeurs manquantes | Uniquement au début, le temps que les fenêtres se remplissent. Première ligne complète : 25/10/2021. `feature_dictionary.json` donne la première date disponible de chaque variable |
| Cibles | `y_var_h` / `y_logvol_h` = variance réalisée annualisée / log de la vol. sur t+1…t+h (moyenne nulle) ; `y_known_at_h` = date à laquelle elle devient observable ; `y_ret_next` = rendement simple de la séance suivante. **Ne jamais les utiliser comme variables explicatives** |
| Familles de variables | Rendements et momentum ; estimateurs de vol. (clôture à clôture, Parkinson, Garman-Klass, Yang-Zhang sur 5 à 252 séances, EWMA) ; composantes HAR ; régime (percentile en fenêtre croissante, z-score, ratio de structure 21/126, part des sauts, part de la nuit) ; relatif au benchmark (vol. du DAX, vol. relative, bêta, corrélation, vol. spécifique) ; baisses depuis le plus haut ; VaR/ES à 1 jour (historique et simulation filtrée, 95/99 %) ; liquidité (log du volume, z-score glissant du volume) ; indicateur de date de détachement |
| Garanties (testées) | Aucune variable ne change quand les données postérieures à sa date sont modifiées ; les estimateurs de vol. retrouvent une vol. connue de 30 % sur données simulées ; contrôles de schéma sur les plages et les valeurs infinies |
| Limites connues | 6,2 ans d'historique (depuis la cotation) : « inhabituel » signifie inhabituel depuis 2020. Les estimateurs d'amplitude (Parkinson, Garman-Klass) ignorent les écarts de nuit et se situent environ 8 points de vol. sous la clôture à clôture sur ce titre. Les données Yahoo sont non officielles ; les 2 ou 3 dernières séances peuvent être révisées. Les colonnes de signalement de la phase 1 ont été retirées car elles utilisent de l'information future |
| Reconstruction | `PYTHONPATH=src python scripts/build_features.py` |
