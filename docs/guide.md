# Guide détaillé

Ce document complète le README : utilisation du dashboard, architecture, choix, résultats, tests, et correspondance avec le cahier de structure rédigé avant le développement.

1. [Utiliser le dashboard](#1-utiliser-le-dashboard)
2. [Architecture](#2-architecture)
3. [Choix et justifications](#3-choix-et-justifications)
4. [Résultats](#4-résultats)
5. [Tests et reproductibilité](#5-tests-et-reproductibilité)
6. [Performances](#6-performances)
7. [Conformité au cahier de structure](#7-conformité-au-cahier-de-structure)
8. [Déploiement](#8-déploiement)
9. [Conventions](#9-conventions)
10. [Glossaire](#10-glossaire)

## 1. Utiliser le dashboard

### Barre latérale

| Réglage | Choix | Effet |
|---|---|---|
| Benchmark | DAX rendement total, DAX prix | Indice utilisé pour le bêta, la corrélation et la volatilité relative |
| Période | 1 an, 3 ans, 5 ans, Tout | Historique de référence pour le percentile, le z-score, la médiane et les graphiques |
| Fenêtre de volatilité | 21 j, 63 j, 126 j | Nombre de séances de la volatilité glissante (un, trois et six mois de bourse) |

Tout est recalculé à chaque changement.

### Bandeau et indicateurs

Le bandeau résume la situation en une phrase. Sa couleur dépend du percentile de la volatilité du jour sur la période choisie : rouge à partir du 95e (extrême), orange à partir du 80e (élevée), vert en dessous du 20e (basse), neutre entre les deux.

Sous le titre, la date de la dernière séance validée et une note sur les séances provisoires exclues.

Les six indicateurs : volatilité réalisée, percentile, z-score, volatilité relative au DAX, bêta sur un an, VaR à un jour à 99 % avec le verdict de son backtest (« non rejeté » plutôt que « validé » : un test qui ne détecte pas de défaut ne prouve pas que le modèle est parfait). Chaque carte porte une mini-courbe des 60 dernières séances.

### Onglets

| Onglet | Question | Contenu |
|---|---|---|
| Historique | Comment la volatilité a-t-elle évolué ? | Volatilité clôture à clôture, Yang-Zhang et EWMA face au DAX, zone du 10e au 90e percentile, médiane, événements annotés ; cours et baisse depuis le plus haut ; jours de choc ; plus fortes variations avec leur cause vérifiée |
| Est-ce anormal ? | Où se situe aujourd'hui ? | Distribution historique avec la valeur du jour ; cône de volatilité ; percentile au jour le jour ; repères et grille de lecture |
| Comparaison DAX | Risque propre au titre ou risque de marché ? | Bêta et corrélation glissants, sur deux graphiques séparés (échelles différentes), volatilité relative, nuage des rendements quotidiens |
| Risque extrême | Quelle perte possible demain, et le modèle est-il fiable ? | Rendements face à la VaR de la veille ; verdict des backtests à 99 % et 95 % avec le nombre de dépassements, le taux observé et les p-values de Kupiec et de couverture conditionnelle ; mesures de risque du jour |
| Prévisions | Que prévoient les modèles, et lequel croire ? | Trajectoire GJR-GARCH avec sa marge d'erreur, EWMA, tableau par horizon, comparaison hors échantillon des sept modèles |
| Méthodologie et données | D'où viennent les chiffres ? | Source, audit, méthodes, limites, export CSV (séparateur point-virgule, virgule décimale) |

Chaque titre de graphique énonce ce qu'il montre. Les graphiques temporels ont des boutons 1A, 3A, 5A et Max ; le survol donne les valeurs exactes.

### Captures de chaque onglet

Réglages par défaut : DAX rendement total, tout l'historique, fenêtre de 21 séances.

**Historique**

![Onglet Historique](captures/1_historique.png)

**Est-ce anormal ?**

![Onglet Est-ce anormal ?](captures/2_est_ce_anormal.png)

**Comparaison DAX**

![Onglet Comparaison DAX](captures/3_comparaison_dax.png)

**Risque extrême**

![Onglet Risque extrême](captures/4_risque_extreme.png)

**Prévisions**

![Onglet Prévisions](captures/5_previsions.png)

**Méthodologie et données**

![Onglet Méthodologie et données](captures/6_methodologie.png)

**Avec d'autres réglages** (DAX prix, 1 an, fenêtre de 63 séances) : sur un an seulement, la volatilité du jour est la plus haute de la période, et le verdict passe à « extrême ».

![Autres réglages](captures/7_reglages_1an_63j.png)

## 2. Architecture

![Pipeline de bout en bout](schemas/1_pipeline.png)

![Modules de l'application](schemas/2_app_modules.png)

| Module de `app/` | Rôle |
|---|---|
| `streamlit_app.py` | Point d'entrée : configuration, barre latérale, en-tête, indicateurs, onglets |
| `settings.py` | Réglages, seuils, couleurs et libellés, à un seul endroit |
| `metrics.py` | Calculs purs : volatilité glissante, bêta, percentile, régime, cône, jours de choc, verdict. `build_context()` réunit tout dans un `Context` |
| `formatting.py` | Nombres, pourcentages et dates à la française |
| `components.py` | Feuille de style, cartes, bandeau, tableaux, affichage des graphiques |
| `charts.py` | Figures Plotly, construites une fois par jeu de réglages |
| `sections/*.py` | Un module par onglet, avec une fonction `render(ctx)` |

![Séquence d'une interaction](schemas/4_interaction.png)

## 3. Choix et justifications

| Sujet | Choix | Raison |
|---|---|---|
| Titre | Siemens Energy (`ENR.DE`, Xetra) | Très volatil, avec des chocs documentés en 2023 et une forte hausse en 2025-2026 : un bon cas pour un outil qui doit dire si la situation sort de l'ordinaire |
| Benchmark | DAX, en deux versions | `^GDAXI` réinvestit les dividendes, on le compare aux prix ajustés ; `^GDAXIP` est l'indice prix, comparé aux prix bruts. Mélanger les deux fausserait le bêta |
| Période | Depuis la cotation, le 29 septembre 2020 | Tout l'historique disponible, qui couvre la crise de l'énergie de 2022, les chocs de 2023 et la hausse récente |
| Prix | Ajustés des dividendes | Un détachement n'est pas un mouvement de marché ; sans ajustement il créerait de faux rendements |
| Volatilité | Clôture à clôture et Yang-Zhang | Yang-Zhang intègre les écarts d'ouverture (23 écarts extrêmes signalés par l'audit) |
| Caractère inhabituel | Percentile et z-score | Avec des queues aussi épaisses (loi de Student à 3,8 degrés de liberté), des seuils gaussiens sous-estimeraient les extrêmes |
| Valeurs extrêmes | Conservées | Les huit plus fortes variations sont réelles ; les retirer cacherait le risque que l'outil doit montrer |
| Prévision | EWMA et GJR-GARCH-t | À égalité avec HAR (Diebold-Mariano, p > 0,8) et plus simples ; le machine learning fait significativement moins bien (p ≤ 0,001) |
| VaR | Simulation historique filtrée à 99 % | Passe les tests de Kupiec et de Christoffersen sur 2025-2026 ; la VaR historique simple échoue |
| Interface | Streamlit et Plotly, données précalculées | Une commande pour lancer, une application qui ne fait que lire des fichiers |

## 4. Résultats

### Situation au 25 novembre 2026

| Indicateur | Valeur |
|---|---|
| Volatilité réalisée sur 21 séances | 78,6 % (médiane depuis la cotation : 41 %) |
| Percentile depuis la cotation | 95e (z-score +1,3) |
| Volatilité relative au DAX | 3,6 fois |
| Bêta sur un an | 1,86 (R² de 0,35) |
| Jours de choc depuis la cotation | 21 |
| VaR à un jour à 99 % | 11,6 %, backtest non rejeté (8 dépassements pour 4,8 attendus) |
| Baisse depuis le plus haut | 40 % (au pire 79,6 % en octobre 2023) |

### Modèles de prévision, période de test 2025-2026

Perte QLIKE, plus basse est meilleure.

| Modèle | 5 séances | 21 séances | Conclusion |
|---|---|---|---|
| EWMA | **0,404** | **0,224** | Retenu |
| GJR-GARCH-t | 0,420 | **0,224** | Retenu en second regard |
| HAR | 0,411 | 0,227 | Équivalent |
| GARCH-t | 0,422 | 0,227 | Équivalent |
| Ridge | 0,429 | 0,265 | Moins bon à 21 séances |
| Naïf (dernière vol. 21 j) | 0,449 | 0,270 | Référence |
| LightGBM | 0,501 | 0,341 | Moins bon |

### Backtest de la VaR à un jour, 483 jours de test

| Modèle | Dépassements à 99 % (4,8 attendus) | 99 % | 95 % |
|---|---|---|---|
| Simulation historique filtrée | 8 | non rejeté | rejeté |
| GJR-GARCH-t | 7 | non rejeté | rejeté |
| Historique sur 250 jours | 12 | rejeté | rejeté |

À 95 %, tous les modèles sont dépassés trop souvent (7 à 8,5 % des séances au lieu de 5 %). L'application met donc en avant le chiffre à 99 % et le dit.

![Protocole d'évaluation](schemas/3_walk_forward.png)

## 5. Tests et reproductibilité

61 tests automatisés.

| Phase | Tests | Ce qu'ils vérifient |
|---|---|---|
| Données | 12 | Parsing sans altération, précision des flottants, jours fériés Xetra, règles OHLC, EWMA sans regard vers le futur, ajustement des dividendes, relances réseau, non-écrasement, parité entre les versions Python et JavaScript de l'audit |
| Modélisation | 14 | Contrats de données, absence de fuite (on brouille le futur, rien ne doit changer dans le passé), purge, estimateurs qui retrouvent une volatilité simulée de 30 %, modèles insensibles aux données postérieures à leur estimation, valeurs de référence de QLIKE, Kupiec et Christoffersen |
| Dashboard | 35 | Mise en forme, percentile (jamais « plus de 100 % »), régime, bêta, cône, jours de choc calculés avec la seule volatilité de la veille, verdict de backtest formulé statistiquement, et chacun des six onglets pour chacune des 24 combinaisons de réglages |

Les versions des bibliothèques sont figées et les empreintes SHA-256 des entrées et sorties sont consignées à chaque étape. Sur une même machine, une reconstruction complète redonne des données, rapports et figures identiques à l'octet (seul l'horodatage des manifestes change). D'une machine à l'autre, les optimiseurs numériques peuvent différer dans les derniers chiffres : le workflow `.github/workflows/tests.yml` relance donc tout à chaque push, puis `analytics/scripts/check_reproduction.py` vérifie que chaque valeur reconstruite correspond à celle du dépôt à 0,1 % près. Sur le serveur de GitHub, l'écart observé est de l'ordre de 10⁻⁵, dû à l'optimiseur du GARCH.

## 6. Performances

Mesures avec `streamlit.testing` sur la machine de développement.

| Étape | Avant optimisation | Après |
|---|---|---|
| Premier affichage | 2,4 s | 0,8 s |
| Changement de réglage, première fois | 0,40 s | 0,15 à 0,20 s |
| Retour à un réglage déjà vu | 0,40 s | 0,02 à 0,03 s |

Trois changements expliquent l'écart. Seul l'onglet ouvert est calculé (`st.tabs` avec `on_change="rerun"`). Les données et le contexte de chaque jeu de réglages sont gardés en mémoire sans copie (`st.cache_resource`), et chaque figure Plotly n'est construite qu'une fois par jeu de réglages, sa construction coûtant plus cher que son affichage. La police est celle du système : aucune ressource externe n'est chargée, l'application fonctionne hors ligne.

## 7. Conformité au cahier de structure

Le cahier de structure a été écrit avant le développement. Voici ce qui a été fait, et ce qui a changé en route, avec la raison.

| Point du cahier | Réalisé | Écart et raison |
|---|---|---|
| Lancer et tester l'app, même sans réseau | Oui, données incluses, plus un Dockerfile | Le lien Streamlit Cloud reste à créer au moment du dépôt (voir section 8) |
| Code consultable, modules séparés | Oui : données, calculs, graphiques, interface | |
| Démarche compréhensible | README, ce guide, onglet Méthodologie | |
| Source Yahoo Finance avec copie locale | Oui | Appel direct de l'API chart plutôt que `yfinance`, pour garder la réponse brute et obtenir à la fois les clôtures brutes et ajustées |
| SMA Solar comme titre principal, Siemens Energy en second | Siemens Energy seul | J'ai préféré auditer un titre à fond (calendrier, dividendes, recoupements, presse) plutôt que deux superficiellement. Le téléchargement et l'audit acceptent n'importe quel titre Xetra |
| Historique depuis 2015 | Depuis 2015 pour le DAX, depuis la cotation (2020) pour Siemens Energy | Le titre n'existe pas avant septembre 2020 |
| Euro Stoxx 50, VSTOXX | Non | Bonus du cahier ; le VSTOXX n'est pas fourni de façon fiable par Yahoo |
| Vol. réalisée, EWMA, Parkinson, Garman-Klass | Oui, plus Yang-Zhang et Rogers-Satchell | Fenêtres de 21, 63 et 126 séances (un, trois, six mois de bourse) au lieu de 20, 60 et 120 |
| GARCH (bonus) | Oui, GARCH et GJR-GARCH à loi de Student | Évalués avec cinq autres modèles en walk-forward |
| Percentile, z-score, ratio de terme | Oui | |
| Cône de volatilité | Oui, onglet « Est-ce anormal ? » | |
| Vol. relative, bêta et corrélation glissants | Oui | |
| Jours de choc (rendement > 3 fois l'EWMA de la veille) | Oui, onglet Historique | |
| Baisse depuis le plus haut | Oui | |
| Percentile en fenêtre croissante, sans regard vers le futur | Oui, et un test le vérifie | |
| Bandeau, KPI colorés au 80e et au 95e percentile | Oui, six indicateurs au lieu de cinq | La VaR a rejoint les indicateurs |
| Cinq onglets | Six | « Chocs » est intégré à l'historique ; « Risque extrême » et « Prévisions » sont ajoutés |
| Sélecteur 1A, 3A, 5A, Max sur les graphiques temporels | Oui | |
| `@st.cache_data` | Remplacé par `st.cache_resource` et des onglets calculés à la demande | Plus rapide, voir section 6 |
| Tests sur données simulées, CSV mal formés, application | Oui, 61 tests | |
| Comparaison à une source publique | Oui, Stooq sur 33 séances | |
| Date des données dans le README et l'app | Oui | |

## 8. Déploiement

- **Dépôt GitHub public**, consultable sans invitation. Les données Yahoo qu'il contient servent uniquement à reproduire ce test.
- **Streamlit Community Cloud** : relier le dépôt, choisir `app/streamlit_app.py` comme fichier principal ; `app/requirements.txt` est détecté automatiquement.
- **Docker** : `docker build -t volta .` puis `docker run -p 8501:8501 volta`. L'image ne contient que l'application et ses données.

## 9. Conventions

- Documentation, commentaires, interface et figures en français. Les identifiants (variables, fonctions, colonnes, clés JSON) restent en anglais, comme il est d'usage en Python ; ils sont partagés par les trois phases.
- Aucun prix comblé, aucune valeur extrême supprimée en silence, chaque transformation consignée.
- Calculs sans dépendance à Streamlit, affichage dans des modules dédiés.
- Paramètres centralisés dans `analytics/src/volta/config.py` et `app/settings.py`.

## 10. Glossaire

| Terme | Définition |
|---|---|
| Volatilité réalisée | Écart-type des rendements quotidiens sur une fenêtre glissante, annualisé (multiplié par √252) |
| Yang-Zhang | Estimateur qui combine l'écart de nuit, le mouvement de l'ouverture à la clôture et l'amplitude de la séance |
| EWMA | Moyenne exponentielle des rendements au carré (λ = 0,94) : les jours récents pèsent plus |
| GARCH, GJR-GARCH | Modèles où la variance de demain dépend des chocs et de la variance d'aujourd'hui ; GJR donne plus de poids aux baisses |
| HAR | Modèle qui prévoit la volatilité à partir de ses moyennes sur un jour, une semaine et un mois |
| Percentile | Part des séances passées dont la volatilité était plus basse qu'aujourd'hui |
| Cône de volatilité | Pour chaque fenêtre, étendue et quartiles historiques de la volatilité, avec la valeur du jour |
| Jour de choc | Rendement supérieur, en valeur absolue, à trois fois la volatilité quotidienne EWMA de la veille |
| Bêta | Sensibilité du titre au DAX : avec un bêta de 1,86, une variation de 1 % du DAX s'accompagne en moyenne d'une variation de 1,86 % du titre |
| VaR à 99 % | Perte qui ne devrait être dépassée qu'un jour sur cent |
| Expected Shortfall | Perte moyenne les jours où la VaR est dépassée |
| Simulation historique filtrée | VaR obtenue en remettant les rendements passés à l'échelle de la volatilité du jour |
| Kupiec, Christoffersen | Tests qui vérifient que la VaR est dépassée aussi souvent que prévu, et que les dépassements ne se regroupent pas |
| Walk-forward | Évaluation qui avance dans le temps : estimation sur le passé, prévision de la suite, et ainsi de suite |
| QLIKE | Mesure d'erreur adaptée aux prévisions de variance |
| Diebold-Mariano | Test qui dit si l'écart de performance entre deux modèles est significatif |
