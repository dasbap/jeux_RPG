# Scripts de maintenance et de production

Ce répertoire contient des outils exécutables indépendamment du serveur : génération et normalisation de contenu, compilation d'assets, préparation des plateformes, diagnostics, sauvegardes, déploiement et vérifications.

## Principales familles

- `author_*.py`, `*_catalog.py` et scripts de cartes : création ou mise à jour de données de jeu.
- `compile_*.py`, `generate_*.py`, `blender_*.py` : production d'assets.
- `build_*.py`, `prepare_*.py` et scripts shell : préparation des clients et environnements.
- `check_*.py`, `verify_*.py`, `measure_*.py` : contrôles, diagnostics et mesures.
- `export_*.py`, `repair_*.py`, `database_admin.py` : opérations de maintenance et de données.

Avant d'exécuter un script, lire son aide (`--help`) et son code : certains scripts modifient des fichiers, une base de données ou un environnement de déploiement. Ne pas supposer qu'un script est sans effet de bord.
