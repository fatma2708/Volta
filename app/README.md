# Phase 3 : le dashboard Streamlit

Application web qui montre en un coup d'œil si la volatilité de Siemens Energy est inhabituelle, comment elle a évolué, et ce qu'en disent les modèles.

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py      # http://localhost:8501
pytest -q                           # 35 tests (environ 25 s)
```

![Onglet Historique](../docs/captures/1_historique.png)

Les captures de tous les onglets sont dans [`../docs/guide.md`](../docs/guide.md#captures-de-chaque-onglet).

## Principe

L'application **ne calcule aucun modèle** : elle lit deux fichiers produits par `analytics/scripts/export_dashboard_data.py`.

| Fichier | Contenu |
|---|---|
| `data/daily.parquet` | Une ligne par séance (1 570) : prix, rendements, benchmarks, volatilités, VaR, baisses depuis le plus haut |
| `data/snapshot.json` | Ce qui ne change qu'avec une nouvelle estimation : prévisions du jour, paramètres GJR, comparaison des modèles, tests de Diebold-Mariano, backtests de VaR, plus fortes variations et leurs causes, diagnostics, provenance |

Seuls les indicateurs qui dépendent des réglages (volatilité sur la fenêtre choisie, percentile sur la période choisie, bêta face au benchmark choisi) sont recalculés, en quelques millisecondes.

## Organisation du code

```
streamlit_app.py      point d'entrée : page, barre latérale, en-tête, 6 indicateurs, onglets
settings.py           réglages de la barre latérale, seuils du verdict, couleurs, libellés
metrics.py            calculs purs (sans Streamlit) + build_context() qui produit un Context
formatting.py         mise en forme française : num, signed, pct, date, ordinal
components.py         CSS et éléments HTML : kpi_card, banner, table/Cell, pill, note, sparkline
charts.py             toutes les figures Plotly, avec un style commun (_style)
sections/             un module par onglet, chacun avec render(ctx)
  history.py          Historique
  unusual.py          Est-ce anormal ?
  benchmark.py        Comparaison DAX
  tail_risk.py        Risque extrême
  forecast.py         Prévisions
  methodology.py      Méthodologie et données
tests/test_app.py     tests des calculs, de la mise en forme et de l'app entière (AppTest)
.streamlit/config.toml  thème clair
```

À chaque interaction, `load_data()` rend les données déjà en mémoire, `context_for()` rend le contexte des réglages choisis (calculé une seule fois par combinaison), puis seul l'onglet ouvert est dessiné par `sections.<onglet>.render(ctx)`. Chaque figure Plotly est construite une fois par combinaison de réglages et réutilisée ensuite (`charts.cached`).

Schéma : [`../docs/schemas/2_app_modules.png`](../docs/schemas/2_app_modules.png).

## Le `Context`

Objet unique transmis à tous les onglets (voir `metrics.py`) :

| Champ | Signification |
|---|---|
| `daily`, `snap` | Données chargées |
| `benchmark`, `period`, `window` | Réglages choisis |
| `r`, `rb` | Rendements de l'actif et du benchmark |
| `vol`, `bench_vol`, `vol_period` | Volatilité glissante de l'actif, du benchmark, et de l'actif limitée à la période |
| `today`, `percentile`, `zscore`, `median`, `relative` | Valeurs du jour |
| `beta`, `corr` | Bêta et corrélation glissants sur 252 séances |
| `regime_label`, `tone`, `verdict` | Régime (extrême, élevée, normale, basse), couleur du bandeau et phrase de synthèse |
| `key` | Triplet des réglages, qui sert de clé au cache des figures |

## Ajouter un onglet

1. Créer `sections/mon_onglet.py` avec une fonction `render(ctx: Context) -> None` documentée.
2. Mettre les figures dans `charts.py` et les libellés ou seuils dans `settings.py`.
3. Ajouter le titre et le module dans le dictionnaire `TABS` de `streamlit_app.py`, et le titre dans la liste `TABS` de `tests/test_app.py`.
4. Lancer `pytest -q` : chaque onglet est ouvert pour chacune des 24 combinaisons de réglages.

## Mettre à jour les données

```bash
cd ../data-research && python scripts/data_download.py && python scripts/data_audit.py raw/yahoo/<nouveau_run_id>
cd ../analytics && bash run_all.sh       # régénère aussi app/data/
```

## Choix d'interface

La page se lit de haut en bas : le verdict en une phrase, puis six indicateurs, puis un onglet par question. Chaque graphique a un titre qui énonce ce qu'il montre (« Le cours est 40 % sous son plus haut »).

Les nombres suivent l'usage français : virgule décimale, espace fine avant `%`, dates du type « 25 nov. 2026 », vrai signe moins. La palette (bleu, orange, vert d'eau, ambre) a été vérifiée pour le daltonisme et le contraste ; le rouge et le vert sont réservés aux statuts et toujours accompagnés d'un mot (« non rejeté », « rejeté »).

Les prévisions sont montrées avec leur marge d'erreur mesurée hors échantillon, la VaR avec son backtest, et une cause n'est donnée pour un grand mouvement que si elle a été vérifiée.
