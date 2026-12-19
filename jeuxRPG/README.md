# Package `jeuxRPG`

Ce package contient le moteur du jeu et ses modes d'exécution Python. Il regroupe les modèles de personnages et de monde, les règles de jeu, les systèmes d'aventure, les sauvegardes, l'internationalisation et le serveur multijoueur.

## Principaux sous-packages

- `_class/` : modèles métier historiques des personnages, créatures, lieux, objets, compétences et ressources.
- `_core/` : mécanismes génériques de création d'objets, de factories et de sauvegarde.
- `adventure/` : catalogue de contenu, équipement, inventaire et règles de l'aventure.
- `game_engine/` : moteur de combat asynchrone.
- `i18n/` : chargement et résolution des traductions.
- `multiplayer/` : serveur HTTP, services de jeu, simulation persistante et transport multijoueur.
- `resources/` : données et ressources utilisées par le jeu.

## Points d'entrée

- `python -m jeuxRPG` lance le CLI défini dans `jeuxRPG/__main__.py` ; ajoutez `--interactive` pour ouvrir la boucle de commandes.
- `python main.py` démarre le serveur web par défaut. Certains arguments CLI reconnus par le répartiteur racine basculent vers le CLI.

Le mode CLI et le serveur web sont deux modes distincts. Voir [le point d'entrée CLI](cli.py) et [l'architecture](../docs/ARCHITECTURE.md).
