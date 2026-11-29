# VOLTA : volatilité de Siemens Energy face au DAX

Test technique pour Sanso Longchamp AM, novembre 2026. Fatma Ben Mlouka.

Un dashboard web qui répond aux deux questions d'un gérant : comment la volatilité de Siemens Energy a évolué, et si son niveau actuel est inhabituel. Les données ont été auditées avant tout calcul, et les modèles de prévision ont été jugés sur une période qu'ils n'avaient jamais vue.

![Aperçu du dashboard](docs/apercu_dashboard.png)

## Lancer l'application

Python 3.11 ou plus récent.

```bash
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

L'application s'ouvre sur http://localhost:8501. Elle fonctionne sans réseau ni clé d'API : les données auditées et les résultats des modèles sont dans `app/data/`.

Avec Docker : `docker build -t volta .` puis `docker run -p 8501:8501 volta`.

Pour tout reconstruire et lancer les 57 tests (environ 3 minutes) :

```bash
pip install -r requirements-dev.txt
(cd data-research && pytest -q)       # phase 1 : 12 tests
(cd analytics && bash run_all.sh)     # phase 2 : recalcule variables, modèles et données de l'app, puis 14 tests
(cd app && pytest -q)                 # phase 3 : 31 tests
```

## Structure du code

| Dossier | Rôle |
|---|---|
| `data-research/` | Phase 1. Comparaison des sources, téléchargement traçable, audit de qualité, données validées |
| `analytics/` | Phase 2. Variables sans regard vers le futur, diagnostics, évaluation des modèles de prévision et de VaR |
| `app/` | Phase 3. Le dashboard Streamlit, qui ne fait que lire les fichiers produits par la phase 2 |
| `docs/` | Guide détaillé, schémas d'architecture, capture d'écran |

Dans `app/`, les calculs (`metrics.py`) ne dépendent pas de Streamlit et sont testés seuls. Les graphiques sont dans `charts.py`, la mise en forme française dans `formatting.py`, et chaque onglet a son module dans `sections/`.

![Pipeline](docs/schemas/1_pipeline.png)

## Démarche

J'ai travaillé en trois temps, chaque étape ne lisant que la sortie validée de la précédente.

**Les données d'abord.** J'ai comparé cinq fournisseurs et retenu Yahoo Finance, le seul à donner gratuitement l'historique complet avec les cours bruts et ajustés. Avant de m'en servir, je l'ai audité : 1 570 séances depuis la cotation, aucune séance Xetra manquante, aucune incohérence entre ouverture, plus haut, plus bas et clôture, dividendes ajustés comme prévu. J'ai recoupé 33 séances avec Stooq et les quatre plus fortes variations avec la presse. Les trois problèmes trouvés (dernière séance incomplète, lignes vides dans le DAX, jour de cotation absent) sont traités et documentés, sans jamais combler ni supprimer de prix.

**Les indicateurs et les modèles ensuite.** La volatilité est calculée de clôture à clôture et avec l'estimateur de Yang-Zhang, qui tient compte des écarts d'ouverture fréquents sur ce titre. Pour dire si le niveau est inhabituel, j'utilise le percentile et le z-score plutôt que des seuils de loi normale, parce que les rendements ont des queues très épaisses. J'ai comparé sept modèles de prévision en walk-forward sur 2025-2026, une période gardée de côté jusqu'à la fin : l'EWMA, le GARCH et le HAR sont à égalité, le machine learning fait nettement moins bien. L'application affiche donc l'EWMA et le GJR-GARCH, avec leur marge d'erreur.

**Le dashboard enfin.** Un bandeau donne le verdict en une phrase, six indicateurs le chiffrent, et six onglets répondent chacun à une question : historique et jours de choc, caractère inhabituel (distribution, cône de volatilité, percentile au jour le jour), comparaison au DAX, risque extrême, prévisions, méthodologie.

Le détail des choix, le guide d'utilisation, les résultats complets et la correspondance avec le cahier de structure sont dans [`docs/guide.md`](docs/guide.md).

## Exemple de lecture

Au 25 novembre 2026, la volatilité sur 21 séances de Siemens Energy est de 78,6 % annualisés, soit le 95e percentile depuis la cotation et 3,6 fois celle du DAX. Elle a monté par rapport à son niveau sur six mois (55 %), et toutes les fenêtres jusqu'à 126 séances sont au-dessus de leur troisième quartile historique. Le bêta sur un an est de 1,86, mais le DAX n'explique qu'un tiers des variations quotidiennes : l'essentiel du risque est propre au titre. La perte possible sur une journée, au seuil de 99 %, est estimée à 11,6 %, et ce modèle de VaR a passé ses tests sur 2025-2026.

## Limites

Yahoo Finance est une source non officielle, réservée à un usage personnel. Elle suffit pour un prototype, pas pour un outil en production, qui demanderait une source sous licence. C'est aussi pour cette raison que le dépôt est privé.

Les données s'arrêtent au 25 novembre 2026, et les deux ou trois dernières séances peuvent encore être révisées par le fournisseur (je l'ai constaté sur le 26 novembre).

Siemens Energy n'est coté que depuis septembre 2020. « Inhabituel » veut donc dire inhabituel depuis 2020.

La volatilité de ce titre vient surtout de sauts liés à l'actualité. Aucun modèle ne les anticipe : à 21 séances, la volatilité réalisée s'écarte typiquement de la prévision d'un facteur 1,37, dans un sens ou dans l'autre, d'où l'affichage en fourchette.

Le verdict est une aide à la lecture, pas une recommandation d'investissement.

## Usage de l'IA

J'ai écrit le code avec l'aide d'un assistant IA (Claude), ce que le test autorise. Les choix sont les miens : le titre, la source, les indicateurs, les seuils du verdict, et la règle de ne choisir aucun modèle d'après la période de test.

Pour vérifier ce qui était produit, j'ai testé chaque calcul sur des cas dont je connais la réponse, par exemple une volatilité simulée à 30 % que les estimateurs doivent retrouver, et j'ai confronté les chiffres à des sources extérieures. Cela m'a fait corriger plusieurs erreurs : une moyenne mobile exponentielle initialisée avec un faux rendement nul, une simulation de test dont le prix repartait du même niveau chaque jour, et un verdict de backtest qui déclarait valide un modèle dont le test de Kupiec échouait. La première maquette de l'interface, générée avec un outil de design, contenait des chiffres inventés : je les ai tous remplacés par les valeurs calculées.
