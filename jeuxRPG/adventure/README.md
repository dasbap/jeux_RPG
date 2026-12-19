# Système d'aventure

Ce sous-package rassemble les règles et les données structurées du mode aventure.

- `catalog.py` définit les modèles de données et charge/valide le catalogue de contenu.
- `equipment.py` gère les définitions d'équipement, les recettes, les matériaux, l'inventaire, la fabrication et les bonus d'ensemble.
- `coordination.py` fournit un verrou inter-processus pour protéger les accès concurrents à un état de monde.
- Les autres modules de ce répertoire portent les systèmes de progression et de simulation associés à l'aventure.

Les définitions de contenu sont validées avant utilisation. Les identifiants, relations et contraintes du catalogue font partie du contrat du système.
