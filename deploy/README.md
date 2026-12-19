# Construction et préparation des distributions

Ce répertoire contient les éléments nécessaires à la construction des clients distribués.

- `build/Dockerfile` définit les étapes de construction des clients desktop et Android.
- `build/install_tools.py` prépare les outils de compilation Android verrouillés par le manifeste de versions.
- `build/tools.lock.json` décrit les versions et empreintes des outils téléchargés.

Les images Docker utilisent des versions d'images de base épinglées. Les étapes de construction installent des dépendances et génèrent des artefacts ; elles ne sont pas des commandes de développement sans effet de bord. Les scripts de lancement et de finalisation se trouvent dans `scripts/`.
