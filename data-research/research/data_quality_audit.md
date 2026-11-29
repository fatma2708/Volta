# Livrables B et C : rapport sur les jeux de données et audit de qualité

**Conclusion :** le jeu Yahoo de Siemens Energy est exploitable pour VOLTA après trois exclusions documentées. Il ne présente aucune incohérence OHLC, aucun doublon, aucun prix invalide et aucune séance Xetra manquante, et ses ajustements de dividendes respectent la règle CRSP à 1,4·10⁻⁷ près. Les problèmes trouvés sont une dernière barre incomplète, des lignes fantômes entièrement vides dans les séries du DAX et un jour de cotation manquant. Les 8 rendements extrêmes de Siemens Energy correspondent tous à de vrais mouvements de marché ; 4 sont confirmés par la presse.

Récupération : 27 nov. 2026, 8 h 36 heure de Berlin (avant l'ouverture de Xetra), API chart v8 de Yahoo, dans la session Chrome de l'utilisatrice. Archive brute : gist secret `fatma2708/e4fd9c51cfd48c88af5d4f16d6c6f4a5`, restaurable avec `scripts/unpack_transfer_bundle.py`. Code d'audit : `scripts/data_audit.py`, lancé sur les réponses brutes restaurées depuis le gist. L'exécution antérieure de `scripts/browser_audit.js` dans le navigateur avait donné des résultats identiques. Chiffres complets : `inspected/data_quality_report.json` ; lignes signalées : `inspected/anomaly_report.csv`.

## B. Rapport sur les jeux de données

| | Siemens Energy `ENR.DE` | DAX P `^GDAXI` (rendement total) | DAX K `^GDAXIP` (prix) |
|---|---|---|---|
| Lignes livrées | 1 571 | 3 027 | 3 027 |
| Période | 29/09/2020 → 26/11/2026 | 02/01/2015 → 26/11/2026 (demandé depuis 2015 ; l'historique existe depuis le 30/12/1987) | 02/01/2015 → 26/11/2026 |
| Colonnes | timestamp, open, high, low, close, adjclose, volume + événements de dividende | identiques, sans événements | identiques, sans événements |
| Valeurs nulles | 1 ligne : close et adjclose nuls le 26/11/2026 | 5 lignes entièrement vides | 7 lignes entièrement vides |
| Séances valides / séances Xetra attendues | 1 570 / 1 570 | 3 022 / 3 022 | 3 020 / 3 022 |
| Dates en double, lignes de week-end, ordre | 0, 0, strictement croissant | 0, 0, strictement croissant | 0, 0, strictement croissant |
| Prix négatifs, nuls ou non finis | 0 | 0 | 0 |
| Violations des règles OHLC | 0 sur les six règles | 0 | 0 |
| Lignes à volume nul | 0 | 13 | 2 345 (volume à 0 jusqu'au 11/03/2024) |
| Rendements extrêmes / écarts d'ouverture / pics de volume signalés | 8 / 23 / 17 | 22 / 27 / sans objet | 21 / 26 / sans objet |
| Volatilité annualisée, échantillon complet (rendements log ajustés) | 53,0 % | 19,0 % | 19,0 % |
| Asymétrie / excès de kurtosis | −3,36 / 45,5 | −0,56 / 9,9 | −0,55 / 9,8 |
| Opérations sur titres | Dividendes de 0,10 € (détachement le 25/02/2022) et 0,70 € (27/02/2026) ; aucune division | sans objet | sans objet |
| **Conclusion** | **Exploitable** après exclusion du 26/11/2026 | **Exploitable** après suppression de 5 lignes fantômes | **Exploitable** à partir de 2020 ; deux vraies séances manquent en 2017 |

## C. Problèmes détectés

### 1. Dernière séance incomplète (Siemens Energy, 26/11/2026)
- **Constat :** ouverture 119,48, plus haut 119,50, plus bas 116,76 et volume 1 876 450 sont présents ; close et adjclose sont nuls.
- **Preuve d'un retard du fournisseur, et non d'un événement de marché :** Stooq affiche une clôture de 117,00 ce jour-là, et les métadonnées de Yahoo indiquent elles-mêmes `regularMarketPrice` = 117.
- **Traitement :** exclue du jeu validé, non comblée. La série validée s'arrête au 25/11/2026. La tâche de téléchargement doit rejeter les barres sans clôture et retélécharger après 18 h (heure de Berlin).

### 2. Lignes fantômes entièrement vides les jours sans cotation (DAX)
- `^GDAXI` : 25/12/2015, 05/06/2017, 03/10/2017, 31/10/2017, 21/05/2018.
- `^GDAXIP` : les cinq mêmes, plus **le 02/01/2017 et le 04/09/2017, qui étaient des jours de cotation normaux**. `^GDAXI` a des valeurs ces deux jours : ce sont donc de vrais trous chez le fournisseur.
- **Traitement :** supprimées et consignées dans le journal des transformations. Les deux trous de 2017 font que les rendements suivants du DAX K couvrent deux séances (03/01/2017 et 05/09/2017). Ces rendements sont signalés `multi_session_return`. Les deux dates précèdent l'introduction en bourse de Siemens Energy : aucun effet sur VOLTA.

### 3. Jour de cotation manquant (Siemens Energy, 28/09/2020)
- Xetra indique le 28 sept. 2020 comme premier jour de cotation, avec un premier cours de 22,01 €. Yahoo et Stooq commencent tous deux le 29 sept. Le champ `chartPreviousClose` de Yahoo (21,85) montre qu'il connaît la clôture précédente, mais il ne livre aucune barre pour ce jour.
- **Traitement :** documenté. Le premier rendement exploitable est celui du 30/09/2020 par rapport au 29/09/2020. Fabriquer la barre manquante reviendrait à inventer des données.

### 4. Changement du calendrier Xetra en 2022 (pas une erreur de données)
- Jusqu'en 2021, toutes les séries du DAX sautent le lundi de Pentecôte et le jour de l'Unité allemande (3 octobre), ainsi que le 31 oct. 2017. Siemens Energy saute aussi le lundi de Pentecôte 2021 (24/05/2021).
- Le [calendrier de cotation Xetra 2022](https://www.eurexchange.com/resource/blob/2833162/2f53999770c09ce9c0bee8194c1fe60d/data/xetra-trading-calendar-2022.pdf) indique une cotation tous les jours ouvrés sauf les 15 avril, 18 avril et 26 décembre. Xetra cote aujourd'hui l'Ascension, le lundi de Pentecôte, la Fête-Dieu et le 3 octobre ([page du calendrier Xetra](https://www.eurexchange.com/xetra-en/Handelskalender-und-zeiten-17870)).
- **Traitement :** codé dans `scripts/xetra_calendar.py` comme fermetures jusqu'en 2021. Avec cette règle, Siemens Energy n'a aucune séance manquante. *Point ouvert :* confirmer les fermetures d'avant 2022 avec les calendriers historiques de Deutsche Börse.

### 5. Heure de début de séance variable (sans conséquence)
- 14 lignes de Siemens Energy commencent à 8 h (heure de Berlin) au lieu de 9 h. Ce sont des jours de fin d'année (par ex. 30/12/2021, 29/12/2023) et les jours fériés cotés depuis 2023 (Ascension, lundi de Pentecôte, 3 octobre). La date attribuée est correcte ; seul l'horodatage diffère.
- **Traitement :** les dates sont ramenées à la date calendaire de Berlin ; aucun effet sur les rendements.

### 6. Le volume des indices n'est pas exploitable
- Le DAX K affiche un volume nul sur 2 345 lignes (jusqu'au 11/03/2024), et le DAX P sur 13 lignes. Un indice n'a pas de volume échangé propre.
- **Traitement :** le volume des indices est ignoré dans VOLTA ; les contrôles de volume ne portent que sur l'action.

### 7. Précision float32 dans l'API
- Les prix arrivent en float32 élargis en float64 (18.96500015258789 pour 18,965).
- **Traitement :** les fichiers bruts conservent les valeurs exactes. Les fichiers validés stockent le décimal le plus court correspondant au même float32 (consigné ; sans perte).

### 8. Rendements extrêmes : aucun signe d'erreur de cotation

Seuils : |z robuste| ≥ 5 (médiane / MAD des rendements log) ou |r| ≥ 4 × σ EWMA de la veille (λ = 0,94, sans regard vers le futur). Aucun n'a été supprimé.

| Date | Rendement | DAX K le même jour | z du volume | Lendemain | Verdict |
|---|---|---|---|---|---|
| 23/06/2023 | −37,34 % | −0,99 % | 8,4 | −2,05 % | Réel : prévisions de bénéfice retirées à cause des problèmes de qualité de Siemens Gamesa. Reuters rapporte une baisse de 37,3 % de clôture à clôture ([source](https://sg.finance.yahoo.com/news/siemens-energy-ceo-setback-turbine-061428548.html)), conforme à nos données |
| 26/10/2023 | −35,49 % | −1,08 % | 8,1 | +9,00 % | Réel : négociations sur des garanties de l'État. CNBC rapporte une chute de 35 % ([source](https://www.cnbc.com/2023/10/26/siemens-energy-shares-slide-32percent-after-company-seeks-support-from-german-government-.html)) |
| 27/01/2025 | −19,95 % | −0,53 % | 4,5 | +7,53 % | Réel : choc DeepSeek sur les valeurs liées à l'électricité pour l'IA. Morningstar rapporte une chute de 20 % ([source](https://morningstar.ca/ca/news/259726/tech-stocks-slide-on-chinese-ai-disruption.aspx)) |
| 13/11/2024 | +18,95 % | −0,16 % | 3,3 | −0,26 % | Réel : résultats annuels 2024 et objectifs 2028 relevés. Sharecast : hausse de près d'un cinquième ([source](https://sharecast.com/amp/news/international-companies/siemens-energy-ups-mid-term-targets-after-stellar-results-shares-soar--18037315.html)) |
| 21/01/2022 | −16,63 % | −1,94 % | 8,3 | −5,67 % | Réel (confirmé par le volume, sans retournement) ; source de presse non vérifiée |
| 08/05/2024 | +12,80 % | +0,37 % | 3,5 | +3,28 % | Réel (confirmé par le volume, sans retournement) ; source de presse non vérifiée |
| 15/07/2021 | −11,09 % | −1,01 % | 4,9 | −0,96 % | Réel (confirmé par le volume, sans retournement) ; source de presse non vérifiée |
| 08/09/2021 | −8,09 % | −1,47 % | 5,0 | −0,09 % | Réel (confirmé par le volume, sans retournement) ; source de presse non vérifiée |

Aucun des 8 ne présente la signature d'une erreur de cotation : un retournement complet le lendemain sans volume derrière. Les 23 écarts d'ouverture et les 17 pics de volume sont listés dans `inspected/anomaly_report.csv`. Quatre des pics de volume tombent des vendredis d'échéance trimestrielle.

### 9. Contrôle de l'ajustement des dividendes (règle CRSP)

| Détachement | Dividende | Clôture de la veille | Facteur attendu 1 − D/P | Facteur implicite chez Yahoo | Écart |
|---|---|---|---|---|---|
| 25/02/2022 | 0,10 € | 19,485 | 0,9948678 | 0,9948680 | 1,4·10⁻⁷ |
| 27/02/2026 | 0,70 € | 164,85 | 0,9957537 | 0,9957538 | 6,1·10⁻⁸ |

Le facteur adj_close / close ne change qu'à ces deux dates, et adj_close est égal à close après la dernière. La série ajustée de Yahoo est cohérente en interne.

## Vérification indépendante

**Stooq contre Yahoo, 33 séances** (`inspected/stooq_vs_yahoo_sample.csv`). L'échantillon couvre les premiers jours de cotation, l'invasion de l'Ukraine et le dividende 2022, les krachs de juin et d'octobre 2023, une semaine ordinaire (sept. 2024), le choc DeepSeek, le choc des droits de douane d'avril 2025, le dividende 2026 et les dernières séances. Il a été relevé sur les pages d'historique publiques de Stooq le 27 nov. 2026.

| Contrôle | Résultat |
|---|---|
| Dates | Mêmes séances des deux côtés ; Stooq commence aussi le 29/09/2020 (jour de cotation manquant là aussi) |
| Méthode d'ajustement | Stooq ajuste rétroactivement **l'ouverture, le plus haut, le plus bas, la clôture et le volume** des dividendes. Yahoo n'ajuste que `adjclose`. Les facteurs implicites de Stooq concordent avec ceux de Yahoo (0,990643 avant février 2022, 0,995754 avant février 2026) à 1-2·10⁻⁶ près |
| Prix, après application du facteur de Yahoo | 121 valeurs sur 132 à moins d'un point de base. Les 11 autres (toutes entre juin et octobre 2023, cours de 7 à 14 €) diffèrent de 2 à 6 points de base : Stooq stocke les prix bruts arrondis au centime (7,49), Yahoo conserve le pas de cotation plus fin de Xetra (7,488) |
| Rendements quotidiens | Écart maximal de 2,9 points de base |
| Volume | Stooq = Yahoo × 1,00426 avant le dividende 2026 et × 1,00945 avant le dividende 2022 ; identique ensuite. C'est exactement l'inverse des facteurs de prix : les volumes bruts sous-jacents sont donc identiques |
| Articles de presse sur les variations de clôture à clôture | 4 événements vérifiés sur 4 concordent à l'arrondi près (tableau ci-dessus) |
| Données officielles de cotation (Xetra) | Confirment l'instrument, l'ISIN et le premier jour de cotation, et montrent que le jour de cotation manque aux deux sources |
| Révision de la dernière barre | Nouveau téléchargement à 20 h 50 (heure de Berlin) le 27 nov. : la clôture du 26 nov. vaut désormais 117 (comme chez Stooq) et le volume du 26 nov. est passé de 1 876 450 à 1 879 197. Les barres récentes changent après coup |

Portée de ces vérifications :
- Les chiffres de Yahoo sont reproduits par un second fournisseur public à l'arrondi près, les jours calmes comme les plus extrêmes. Yahoo est le plus précis des deux sur les périodes de cours bas.
- Des volumes bruts identiques et le même jour de cotation manquant suggèrent que les deux fournisseurs puisent dans le même flux amont. Leur accord ne peut donc pas exclure une erreur dans ce flux.
- Seule une source sous licence (Deutsche Börse ou un distributeur agréé par la bourse) peut fournir ce contrôle. C'est le principal point ouvert pour la production (voir `data_methodology.md`).
