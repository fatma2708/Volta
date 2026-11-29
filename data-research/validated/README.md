Jeux validés produits par `python scripts/data_audit.py raw/yahoo/20261127T073600Z`.

- `siemens_energy_validated` : 1 570 séances, du 29/09/2020 au 25/11/2026 (26/11/2026 exclue : incomplète au moment de la récupération)
- `dax_validated` (^GDAXI, DAX P, rendement total) : 3 022 séances, du 02/01/2015 au 26/11/2026
- `dax_price_validated` (^GDAXIP, DAX K, indice prix) : 3 020 séances, du 02/01/2015 au 26/11/2026

Aucun prix n'a été comblé ni supprimé ; les signalements sont des colonnes. Chaque modification par rapport au brut est listée dans `transformation_log.json`. Colonnes : voir `research/data_methodology.md`, section G.

Les noms de colonnes et les valeurs codées (`action`, `reason`, étiquettes d'anomalie) restent en anglais : ce sont des identifiants lus par le code.
