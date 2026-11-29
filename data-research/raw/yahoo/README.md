# Réponses brutes de Yahoo

Inclus : `20261127T073600Z/`, les réponses exactes auditées le 27/11/2026, restaurées depuis le gist ci-dessous après vérification de chaque SHA-256.

L'environnement qui a construit ce projet ne pouvait pas joindre Yahoo. Les réponses auditées le 27/11/2026
ont été téléchargées dans la session Chrome de l'utilisatrice et archivées, avec leurs empreintes SHA-256, dans un gist secret :

https://gist.github.com/fatma2708/e4fd9c51cfd48c88af5d4f16d6c6f4a5 (fichier `volta_phase1_transfer.json`)

| Fichier restauré | Symbole | Requête |
|---|---|---|
| siemens_energy_raw.json | ENR.DE | period1=0, interval=1d, events=div,split, includeAdjustedClose=true |
| dax_raw.json | ^GDAXI (DAX P) | period1=1420070400 (01/01/2015), mêmes paramètres |
| dax_price_raw.json | ^GDAXIP (DAX K) | period1=1420070400 (01/01/2015), mêmes paramètres |

Restaurer et auditer :
```bash
python scripts/unpack_transfer_bundle.py ~/Downloads/volta_phase1_transfer.json   # vérifie chaque empreinte
python scripts/data_audit.py raw/yahoo/20261127T073600Z                           # régénère inspected/ et validated/
```
Nouveaux téléchargements : `python scripts/data_download.py` (un dossier horodaté par exécution, jamais écrasé).
