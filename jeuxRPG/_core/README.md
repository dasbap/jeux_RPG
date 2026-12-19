# Services de base

Ce répertoire contient des mécanismes transversaux historiques utilisés par le cœur Python du jeu.

- `factory/` : enregistrement et instanciation d'objets à partir de fabriques spécialisées.
- `object_creation.py` : configuration générique d'une classe cible et de ses attributs de construction.
- `game_controller.py` : façade historique qui coordonne les factories, la mémoire des créations et les sauvegardes.
- `save/` : primitives de lecture/écriture et gestion des sauvegardes.

Ces outils ne remplacent pas les services spécialisés du serveur multijoueur. Avant d'étendre une responsabilité, vérifier les usages et les tests existants afin de ne pas créer un second chemin de persistance.
