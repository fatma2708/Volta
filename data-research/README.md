# Phase 1 : recherche, acquisition et audit des données

**Résultat :** Siemens Energy (`ENR.DE`, Xetra, EUR) et le DAX sont disponibles en données quotidiennes propres issues de Yahoo Finance. Les données ont été récupérées et auditées le 27 nov. 2026 :
- 1 570 séances valides pour ENR.DE, aucune séance Xetra manquante ;
- aucune incohérence OHLC ni doublon ;
- ajustements de dividendes conformes à la règle CRSP ;
- 8 rendements extrêmes, tous cohérents avec de vrais mouvements de marché (4 confirmés par la presse).

Yahoo est une source non officielle réservée à un usage personnel : suffisante pour la recherche et le prototype, à remplacer par une source sous licence avant toute mise en production.

## À lire d'abord
| Livrable | Fichier |
|---|---|
| A. Comparaison des sources | `research/source_comparison.md`, `inspected/provider_comparison.csv` |
| B et C. Rapport sur les jeux et audit de qualité | `research/data_quality_audit.md`, `inspected/data_quality_report.json`, `inspected/anomaly_report.csv`, `inspected/stooq_vs_yahoo_sample.csv` |
| D. Méthodologie (série de prix retenue, alignement avec le benchmark, données manquantes) | `research/data_methodology.md` |
| E. Scripts | `scripts/` (ci-dessous) |
| F. Jeux de données | Brut : `raw/yahoo/20261127T073600Z/` (réponses exactes de l'API + métadonnées avec SHA-256). Validé : `validated/*.csv` et `*.parquet` + `validated/transformation_log.json` |
| G. Dictionnaire des données | `research/data_methodology.md`, section G |
| H. Recommandation pour la phase 2 | `research/data_methodology.md`, section H |

## Constats clés
1. `^GDAXI` est l'indice DAX de **performance (rendement total)**. L'indice prix est `^GDAXIP` (DAX K). Les rendements de prix de Siemens Energy doivent être comparés au DAX K, les rendements ajustés des dividendes au DAX P.
2. La dernière barre ENR.DE de Yahoo (26/11/2026) n'avait pas de clôture. Télécharger après 18 h (heure de Berlin) et rejeter les barres sans clôture.
3. Yahoo et Stooq omettent tous deux le jour de cotation (28/09/2020).
4. Les séries du DAX contiennent des lignes fantômes entièrement vides. Le DAX K omet deux vraies séances en 2017.
5. Xetra fermait le lundi de Pentecôte et le 3 octobre jusqu'en 2021, et cote ces jours-là depuis 2022. Sans cette règle, ces jours ressembleraient à des données manquantes.
6. Stooq reproduit Yahoo sur 33 séances échantillonnées (121 prix sur 132 à moins d'un point de base, le reste étant des arrondis au centime côté Stooq). Ses volumes bruts sont identiques : il partage probablement le flux de Yahoo. Il corrobore donc les données sans les vérifier de façon indépendante.
7. Les barres récentes sont révisées : le volume du 26 nov. 2026 a changé entre un téléchargement du matin et un du soir. Il faut figer et comparer chaque exécution.

## Scripts
| Script | Rôle |
|---|---|
| `scripts/data_download.py` | Télécharge depuis l'API chart de Yahoo. Paramètres explicites, relances avec attente progressive, journalisation, sans clé d'API. Écrit le JSON brut + métadonnées (URL, paramètres, horodatage, SHA-256) + CSV + Parquet dans un nouveau dossier `raw/yahoo/<run_id>/` à chaque exécution. `--engine yfinance` pour un recoupement |
| `scripts/data_audit.py` | Lance tous les contrôles (schéma, intégrité, calendrier Xetra, OHLC, rendements, écarts d'ouverture, volume, facteurs de dividende, dernière barre, alignement avec le benchmark). Écrit `inspected/` et `validated/` ainsi qu'un journal des transformations. Ne comble jamais de prix ; ne supprime jamais de valeur extrême |
| `scripts/yahoo_chart.py` | Convertit la réponse chart sans modifier les valeurs |
| `scripts/xetra_calendar.py` | Calendrier de cotation Xetra, y compris les fermetures d'avant 2022 |
| `scripts/browser_audit.js` | Mêmes règles en JavaScript pur. Sert à auditer les données complètes dans le navigateur qui les a téléchargées |
| `scripts/unpack_transfer_bundle.py` | Restaure les réponses exactes auditées depuis le gist, en vérifiant chaque empreinte |

## Reproduire
```bash
pip install -r requirements.txt
pytest -q                                                          # 12 tests, dont la parité Python / JS sur données réelles
python scripts/data_audit.py raw/yahoo/20261127T073600Z
# ou un nouveau téléchargement :
python scripts/data_download.py && python scripts/data_audit.py raw/yahoo/<nouveau_run_id>
```

## Comment ces données ont été produites (et leurs limites)
- L'environnement d'analyse n'avait accès à aucun site de données de marché. Les données ont été récupérées dans la session Chrome de l'utilisatrice, puis transférées vers l'environnement via un gist secret, avec vérification des empreintes aux deux extrémités.
- Charger Python dans le navigateur (Pyodide depuis un CDN) a été refusé par un contrôle de sécurité. L'audit des données complètes a donc été fait avec `browser_audit.js`, dont les résultats concordent avec `data_audit.py` sur les fixtures réelles (`tests/test_pipeline.py`).
- Les réponses brutes ont ensuite été restaurées dans l'environnement depuis le gist (empreintes vérifiées) et `data_audit.py` a été lancé dessus : il reproduit exactement les résultats du navigateur (lignes, séances manquantes, signalements, volatilité, kurtosis, bêta, corrélation, facteurs de dividende). `inspected/` et `validated/` proviennent de cette exécution Python.
- Vérification indépendante : comparaison de 33 séances avec Stooq (même flux), articles de presse pour 4 événements, données officielles de cotation de Xetra. Aucune seconde source sous licence n'était disponible.
- Le code a été écrit avec l'aide de l'IA et vérifié par des tests sur des extraits de données réelles : parsing, précision des flottants, jours fériés, règles OHLC, absence de regard vers le futur dans l'EWMA, facteurs de dividende, relances et non-écrasement, parité entre les versions Python et JavaScript. Un bug trouvé ainsi a été corrigé : l'initialisation de l'EWMA incluait un faux rendement nul.

Les sorties lisibles par machine (noms de colonnes, clés JSON, étiquettes d'anomalie) restent en anglais : ce sont des identifiants utilisés par le code.
