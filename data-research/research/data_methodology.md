# Livrables D, G et H : méthodologie, dictionnaire des données et recommandation pour la phase 2

## D. Méthodologie : source et série de prix

**Décision :** utiliser les données quotidiennes de Yahoo Finance pour `ENR.DE`, `^GDAXI` (DAX P, rendement total) et `^GDAXIP` (DAX K, indice prix), à partir du 29/09/2020. Les récupérer avec notre propre client (`scripts/data_download.py`, paramètres explicites, JSON brut conservé). Valider chaque téléchargement avec `scripts/data_audit.py` avant usage.

Pourquoi Yahoo :
- C'est la seule source gratuite qui a fourni un historique complet, les clôtures brutes et ajustées, et les opérations sur titres nécessaires pour vérifier l'ajustement.
- Les données ont passé tous les contrôles d'intégrité, et leur ajustement des dividendes respecte la règle CRSP (`data_quality_audit.md`).

Ses limites, et la réponse de VOLTA :
- **Point d'accès non officiel, usage personnel.** Isoler le fournisseur derrière une interface (`fetch_chart` renvoie le texte brut et les métadonnées). Avant la production ou toute redistribution, passer à une source sous licence (Deutsche Börse/STOXX, ou un distributeur comme EODHD ou Finnhub) et lui appliquer le même audit.
- **L'historique peut changer.** Chaque nouveau dividende remet à l'échelle toutes les clôtures ajustées antérieures. Retélécharger l'historique complet à chaque exécution, stocker chaque exécution comme un instantané immuable avec son SHA-256, et le comparer au précédent. Attendu : seul adj_close avant une nouvelle date de détachement change. Tout autre changement est une alerte.
- **Dernière barre incomplète ou révisée.** La barre du 26 nov. 2026 n'avait pas de clôture le matin, et son volume a encore changé le soir. Lancer après 18 h (heure de Berlin), rejeter les lignes sans clôture et considérer les 2 ou 3 dernières séances comme provisoires jusqu'à confirmation par l'instantané suivant.

### Quelle série de prix pour quelle analyse

| Usage | Série | Pourquoi | Contrepartie |
|---|---|---|---|
| Volatilité réalisée (clôture à clôture) | Rendements log de **adj_close** | Un dividende n'est pas un choc de prix. Avec la clôture brute, les deux dates de détachement afficheraient des baisses de −0,5 % et −0,4 % qui n'ont pas eu lieu économiquement | Identique aux rendements sur clôture brute tous les autres jours (1 567 sur 1 569), à l'arrondi près |
| Estimateurs d'amplitude (Parkinson, Garman-Klass) | **OHLC brut du même jour** | Ils utilisent des ratios internes à une séance (H/L, C/O), qu'aucun ajustement ne modifie | Yahoo n'ajuste que la clôture. Mélanger adj_close avec O/H/L bruts casserait les barres |
| Analyse en rendement total | **adj_close** face à **^GDAXI** | Les deux réinvestissent les dividendes | adj_close est une série ajustée rétroactivement : ses niveaux avant un détachement ne sont pas des prix réellement échangés |
| Baisse depuis le plus haut (cours) | **Clôture brute** (`close`) | C'est le prix vu par l'investisseur | Ignore les dividendes. Afficher à côté une baisse en rendement total sur adj_close, étiquetée comme telle |
| Graphiques de performance | **adj_close face à ^GDAXI** normalisés, *ou* **close face à ^GDAXIP** | Comparer ce qui est comparable | Ne jamais mélanger un indice de rendement total et une série de prix : le DAX P gagne 2,0 à 3,3 % par an sur le DAX K du seul fait des dividendes |
| Graphiques OHLC / chandeliers | **OHLC brut** | Barres cohérentes | Sur longue période, les chandeliers ne sont pas ajustés des dividendes (pour ENR, un décalage de 0,5 % à deux dates) |
| VaR / Expected Shortfall | **Rendements log de adj_close** (convertis en rendements simples pour le P&L) | Même série que la volatilité | Aucune |

## Alignement avec le benchmark

Mesuré sur la période du 29/09/2020 au 25/11/2026, après nettoyage :
- Siemens Energy et le DAX ont exactement les mêmes dates de séance : aucune date n'existe d'un seul côté.
- 1 569 rendements quotidiens alignés ; corrélation sur l'échantillon complet 0,450, bêta MCO 1,41, volatilité annualisée 53,0 % contre 16,9 %.
- Paire en rendement total (adj_close face au DAX P) : bêta 1,411, corrélation 0,450. Paire en prix (close face au DAX K) : bêta 1,411, corrélation 0,450. Le choix compte peu pour le risque quotidien, mais l'appariement doit rester cohérent.

Méthode :
1. Écarter les lignes invalides de chaque côté (clôture nulle, lignes fantômes). Jamais de forward-fill.
2. Jointure interne sur les dates où *les deux* séries ont une clôture valide.
3. Calculer les rendements **après** la jointure, pour que chaque paire de rendements couvre le même intervalle. Si une série manque une séance, les deux rendements couvrent alors deux séances ; on les signale (`multi_session_return`) au lieu de mélanger un rendement sur un jour et un rendement sur deux jours.
4. **Bêta et corrélation glissants :** régression MCO des rendements log de l'actif sur ceux du benchmark, en fenêtre glissante (60, 120 ou 252 séances). Exiger une fenêtre complète ; afficher un trou plutôt qu'une estimation sur fenêtre courte. Paire en rendement total (adj_close face à ^GDAXI) par défaut.
5. **Volatilité relative :** ratio des volatilités glissantes sur la même fenêtre, à partir des rendements alignés.
6. **Performance normalisée :** rebaser les deux séries à 100 à la première date commune, même règle d'appariement.

Les deux séries utilisent le calendrier Xetra et l'euro : aucune conversion de devise ni décalage horaire à gérer.

## Données manquantes et indicateurs glissants

- Définir les fenêtres glissantes en **séances valides**, pas en jours calendaires : 20 rendements = 20 séances valides.
- Ne jamais propager un prix (forward-fill) : un jour comblé à l'identique ajoute un faux rendement nul et biaise la volatilité à la baisse.
- Siemens Energy n'a aucune séance manquante sur la période : tous ses rendements portent sur une seule séance. La règle compte quand même pour le benchmark (deux trous du DAX K en 2017) et pour les futurs téléchargements.
- Conserver les rendements extrêmes. Ils sont réels (les 8 vérifiés comme mouvements de marché) et pilotent les mesures de queue : un excès de kurtosis de 45,5 et une asymétrie de −3,4 excluent une VaR gaussienne. Utiliser des méthodes historiques ou historiques filtrées.

## G. Dictionnaire des données (fichiers validés : `validated/<slug>_validated.csv|parquet`)

| Colonne | Type | Signification |
|---|---|---|
| `symbol` | str | Identifiant Yahoo (`ENR.DE`, `^GDAXI`, `^GDAXIP`) |
| `date` | date | Date de séance Xetra (jour calendaire Europe/Berlin) |
| `open`, `high`, `low` | float, EUR ou points d'indice | Prix bruts de la séance (ajustés des divisions ; non ajustés des dividendes) |
| `close` | float | Clôture brute (fixing de clôture Xetra), ajustée des divisions, non ajustée des dividendes |
| `adj_close` | float | Clôture ajustée des divisions et des dividendes (facteur multiplicatif CRSP 1 − D/P à chaque détachement) |
| `volume` | int | Nombre d'actions échangées (action). Sans signification pour les indices |
| `currency` | str | EUR |
| `sessions_spanned` | int | Nombre de séances Xetra couvertes par le rendement (1 normalement ; > 1 après un trou) |
| `ret_simple_adj`, `ret_log_adj` | float | Rendements simple et log de adj_close par rapport à la séance valide précédente |
| `ret_simple_close`, `ret_log_close` | float | Idem sur la clôture brute (différent uniquement aux dates de détachement) |
| `ohlc_violation` | bool | L'une des règles H ≥ O, H ≥ C, H ≥ L, L ≤ O, L ≤ C, prix > 0 n'est pas respectée |
| `flat_bar` | bool | O = H = L = C (cotation possiblement figée) |
| `zero_volume` | bool | Volume = 0 |
| `ret_flag` | bool | \|z robuste\| ≥ 5 ou \|r\| ≥ 4 × σ EWMA de la veille |
| `gap_flag` | bool | Écart d'ouverture log(ouverture / clôture précédente) avec \|z robuste\| ≥ 6 |
| `volume_spike` | bool | log-volume ≥ 5 z robustes au-dessus de la médiane des 60 séances précédentes |
| `multi_session_return` | bool | `sessions_spanned` > 1 |
| `corporate_action_exdate` | bool | Date de détachement d'un dividende ou d'une division |

Les fichiers bruts (`raw/yahoo/<run_id>/`) conservent les valeurs de l'API sans modification et ajoutent `timestamp_utc` et `session_start_local`. Chaque modification entre le brut et le validé est listée dans `validated/transformation_log.json`.

Attention : `ret_flag`, `gap_flag` et `volume_spike` utilisent des statistiques calculées sur tout l'échantillon. Ils servent à l'audit, pas à la modélisation : la phase 2 les supprime pour éviter toute fuite d'information.

## H. Recommandation pour la phase 2

**Jeu de données**
- `ENR.DE` validé, du 29/09/2020 à la dernière séance complète (actuellement le 25/11/2026, 1 570 séances), avec `^GDAXI` et `^GDAXIP` aux mêmes dates.
- Garder en tête que l'historique couvre 6,2 ans : il inclut la crise énergétique de 2022 et la crise Siemens Gamesa de 2023. Les percentiles doivent être présentés « depuis la cotation », pas « à long terme ».

**Indicateurs, par ordre de priorité**
1. Volatilité réalisée sur les rendements log de adj_close, fenêtres de 20 / 60 / 120 / 252 séances, annualisée par √252. Ajouter l'EWMA (λ = 0,94) et Parkinson / Garman-Klass sur l'OHLC brut.
2. Lecture du régime : volatilité du jour face à son percentile en fenêtre croissante (sans regard vers le futur), avec des bandes à 10 / 50 / 90 %.
3. Baisses depuis le plus haut : en prix (close) et en rendement total (adj_close), étiquetées.
4. VaR et Expected Shortfall historiques à 95 % et 99 %, horizon 1 jour, fenêtre glissante de 250 séances plus échantillon complet. Backtester les dépassements ; ne pas utiliser de VaR gaussienne.
5. Relatif au benchmark : bêta, corrélation et volatilité relative glissants sur la paire en rendement total (60 / 120 / 252).
6. Catalogue de scénarios de stress construit à partir du rapport d'anomalies : les 8 événements vérifiés avec leurs causes.

**Architecture cible de production**

Le prototype livré utilise Streamlit (phase 3, voir le README principal) ; le schéma ci-dessous décrit la cible si l'outil passe en production.
```
planificateur (quotidien, après 18 h heure de Berlin)
  → data_download.py   JSON brut + métadonnées (sha256, URL, paramètres) par run_id, jamais écrasé
  → data_audit.py      Parquet validé + rapport + anomalies + journal des transformations
  → SQLite             runs(run_id, provider, retrieved_at, status)
                       files(run_id, slug, path, sha256, rows, first_date, last_date)
                       audit_results(run_id, slug, check, count, detail_json)
                       anomalies(run_id, slug, date, check, value, suggested_label, final_verdict, verdict_source)
                       transformations(run_id, slug, date, action, reason)
  → FastAPI            ne lit que le Parquet validé ; sert les indicateurs avec le run_id et la date des données d'origine
  → React + Plotly     chaque graphique affiche la date et la source des données
```
Règles : l'API ne lit jamais les données brutes ; une exécution qui échoue à l'audit (incohérence OHLC, clôture nulle sur une date passée, saut d'ajustement inexpliqué, changement de date inattendu par rapport à l'instantané précédent) est stockée mais pas publiée.

**Points ouverts avant la production**
1. Seconde source sous licence, pour une vérification indépendante du flux de Yahoo (Stooq concorde avec Yahoo mais semble partager la même source amont).
2. Confirmer les fermetures de Xetra d'avant 2022 avec les calendriers historiques de Deutsche Börse.
3. Vérification dans la presse des 4 mouvements extrêmes non encore sourcés (15/07/2021, 08/09/2021, 21/01/2022, 08/05/2024).
4. Conditions d'utilisation de Yahoo pour tout usage au-delà de la recherche personnelle.
