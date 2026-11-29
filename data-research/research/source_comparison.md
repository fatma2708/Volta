# Livrable A : comparaison des sources de données

**Recommandation :** Yahoo Finance (API chart v8) est la seule source qui nous a fourni gratuitement un historique quotidien complet et vérifiable pour Siemens Energy et les deux variantes du DAX. Elle a passé l'audit (voir `data_quality_audit.md`). Elle est non officielle et réservée à un usage personnel : VOLTA doit donc isoler le fournisseur derrière une interface et prévoir une source sous licence avant toute mise en production.

Date de la recherche : 27/11/2026. « Vérifié » signifie que la page a été ouverte ou que des données ont réellement été récupérées ; tout le reste est marqué « documentation seulement » ou « non vérifié ».

## Identité des instruments (vérifiée)

| Élément | Valeur | Comment c'est vérifié |
|---|---|---|
| Siemens Energy AG | Yahoo `ENR.DE`, XETRA, EUR, type EQUITY | Métadonnées de l'API chart de Yahoo (`longName`, `fullExchangeName`, `currency`) |
| ISIN | DE000ENER6Y0 | [Page de cotation Xetra](https://xetra.com/xetra-en/instruments/shares/listing-and-introduction/Siemens-Energy-AG-2262102), [communiqué de Deutsche Börse](https://deutsche-boerse.com/dbg-en/media/press-releases/Siemens-Energy-AG-new-in-Prime-Standard-on-the-Frankfurt-Stock-Exchange--2262122) |
| Premier jour de cotation | 28 sept. 2020, premier cours 22,01 € | Même page Xetra. **Yahoo et Stooq commencent tous deux le 29 sept. 2020** : le jour de cotation manque aux deux. |
| Benchmark DAX `^GDAXI` | Nom Yahoo « DAX P » : l'**indice de performance (rendement total)** | Métadonnées Yahoo ; la fiche STOXX indique que le DAX est d'abord calculé comme indice de performance ([fiche](https://www.stoxx.com/documents/stoxxnet/Documents/Indices/Factsheets/2023/September/DAX.pdf)) ; nos données : le DAX P devance le DAX K de 2,0 à 3,3 % par an, soit l'ordre de grandeur du rendement du dividende |
| Indice prix du DAX | Yahoo `^GDAXIP`, nom « DAX K » (Kursindex) | Métadonnées Yahoo ; `^DAXK`, `DAXK.DE`, `^DAXKI`, `^CDAX` testés et rejetés (404) |

**Conséquence :** le candidat `^GDAXI` du brief est un identifiant correct, mais c'est un indice de rendement total. Le comparer aux rendements de *prix* de Siemens Energy mélange rendement total et rendement de prix. VOLTA utilise les deux séries, appariées correctement (voir `data_methodology.md`).

## Tableau des fournisseurs

| Fournisseur | Couverture (ENR.DE) | OHLC quotidien | Prix ajustés | Volume | Benchmark | API | Coût | Limites | Recommandation |
|---|---|---|---|---|---|---|---|---|---|
| **Yahoo Finance** (API chart v8, également utilisée par `yfinance`), *récupéré* | 29/09/2020 → 26/11/2026, 1 571 lignes | Oui | `adjclose` = divisions + dividendes, méthode CRSP ([aide Yahoo](https://help.yahoo.com/kb/SLN28256.html)) ; `close` = ajusté des divisions seulement | Oui (action) | `^GDAXI` (DAX P, depuis le 30/12/1987, 10 009 lignes), `^GDAXIP` (DAX K) | Point d'accès JSON non officiel, sans clé | Gratuit | Non officiel ; « destiné à un usage personnel » selon l'[avertissement de yfinance](https://pypi.org/project/yfinance/0.2.49) ; la dernière barre peut être incomplète ; lignes vides certains jours fériés ; valeurs en float32 | **Source principale pour la recherche et le prototype** |
| **Stooq**, *pages lues, téléchargement refusé* | Table HTML : 1 571 lignes depuis le 29/09/2020 (jour de cotation manquant aussi) | Oui (HTML) | O, H, L, C **et volume** ajustés rétroactivement des dividendes (vérifié sur 33 séances) ; prix bruts arrondis au centime | Oui ; volume brut identique à Yahoo | Non vérifié | L'export CSV a renvoyé `Access denied` (lien direct et lien de la page) | Gratuit | Pas de téléchargement ; conditions non examinées ; même flux sous-jacent que Yahoo, donc corrobore sans vérifier de façon indépendante | Recoupement de Yahoo (fait : écart < 1 point de base sur 121 prix sur 132) |
| **Alpha Vantage**, *documentation seulement* | Format XETRA `MBG.DEX` selon la doc ; `ENR.DEX` non testé | Oui | `TIME_SERIES_DAILY_ADJUSTED` est payant ; ajuste l'OHLCV des divisions et dividendes en numéraire ([doc](https://www.alphavantage.co/documentation/), [support](https://www.alphavantage.co/support/)) | Oui | DAX non confirmé | REST + clé d'API | Clé gratuite : 25 requêtes/jour ; `outputsize=compact` gratuit = 100 derniers points ; historique complet payant | L'offre gratuite ne fournit pas 5 ans | Inadapté en offre gratuite |
| **Financial Modeling Prep**, *documentation seulement* | Non confirmée en offre gratuite | Oui (payant) | Non vérifié | Oui | Non vérifié | REST + clé d'API | Basic gratuit : 250 appels/jour, cotations limitées à une liste de symboles ; Ultimate à 99 USD/mois pour la couverture mondiale ([tarifs](https://site.financialmodelingprep.com/pricing-plans)) | Couverture européenne uniquement sur l'offre haute | Inadapté en offre gratuite |
| **Deutsche Börse / Xetra**, *officiel* | Marché de référence | Oui (fichiers payants) | Prix bruts de la bourse | Oui | DAX administré par STOXX | API Data Shop, fichiers batch ([Data Shop](https://mds.deutsche-boerse.com/mds-en/historical-data/deutsche-boerse-data-shop)) | Sous licence (par ex. [grille tarifaire WSS](https://www.mds.deutsche-boerse.com/resource/blob/1335206/407d1e73d82be81b55995bedc7730d1b/data/WSS%20agreement%20(schedule%20of%20fees%20%E2%80%93%20WSS%20batch).pdf)) | Coût et contractualisation ; le jeu public gratuit sur AWS [n'est plus maintenu](https://registry.opendata.aws/deutsche-boerse-pds/) | Référence pour l'identité et le calendrier ; source sous licence pour la production |
| **EODHD / Finnhub / Twelve Data**, *documentation seulement* | XETRA couvert | Oui | Selon le fournisseur | Oui | Selon le fournisseur | REST + clé | EODHD dès 19,99 USD/mois, offre gratuite à 20 appels/jour et 1 an de données de clôture ([offres](https://eodhd.com/help/plans)) ; Finnhub, données de clôture Deutsche Börse à 49,99 USD/mois ([page](https://www.finnhub.io/deutsche-borse-end-of-day-level-1-data)) ; Twelve Data, XETR sur l'offre Grow ([page](https://support.twelvedata.com/en/articles/5735196-deutsche-borse-xetra-xetr)) | Historique complet payant | Candidats pour une seconde source sous licence |

Version lisible par machine : `inspected/provider_comparison.csv`.

## Ce que nous n'avons pas pu faire, et pourquoi

- **Accès depuis le shell :** le proxy réseau de l'environnement d'analyse a refusé Yahoo, Stooq, Alpha Vantage, FMP et Deutsche Börse. Toutes les données ont été récupérées dans la session Chrome de l'utilisatrice et transférées via un gist GitHub secret, avec vérification SHA-256 aux deux extrémités.
- **Téléchargement Stooq :** refusé par le site (`Access denied`). Nous n'avons pas tenté de contourner ce refus.
- **Alpha Vantage et FMP :** tous deux exigent un compte et une clé d'API. Aucun compte n'a été créé au nom de l'utilisatrice.
- **Historique officiel de Deutsche Börse :** produit sous licence, non acheté.
- **Relations investisseurs de Siemens Energy :** non utilisées comme source de prix. Le dividende de 0,70 € (détachement le 27 févr. 2026) a été recoupé avec un [article de Reuters](https://www.stockopedia.com/share-prices/siemens-energy-ag-BER:ENR/news/siemens-energy-to-pay-dividend-for-2025-raises-mid-term-outlook-updated-019e69f5-cdeb-766b-abe8-658cf0245ecb/) indiquant la proposition d'un dividende de 0,70 €.
