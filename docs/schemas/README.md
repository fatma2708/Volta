# Schémas d'architecture

Réalisés dans **Lucidchart** (modifiables), exportés en PNG ici.

| Fichier | Contenu |
|---|---|
| `1_pipeline.png` | Des données brutes au gérant : les trois phases et leurs fichiers |
| `2_app_modules.png` | Organisation du code de l'application Streamlit |
| `3_walk_forward.png` | Protocole d'évaluation : développement, purge, test, fenêtre croissante (à l'échelle du temps) |
| `4_interaction.png` | Séquence d'une interaction : du changement de réglage à l'affichage |

**Sources** (`sources/`) :
- `lucid_standard_import.py` génère le fichier d'import Lucid (format « Standard Import ») des schémas 1 à 3, avec toutes les positions calculées : `python lucid_standard_import.py` produit `volta_lucid.json`, à importer dans Lucidchart.
- `4_interaction.puml` est la source PlantUML du schéma de séquence (importable dans Lucidchart ou tout outil PlantUML).
