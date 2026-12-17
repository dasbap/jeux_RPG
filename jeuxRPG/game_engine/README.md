# Moteur de combat

Ce package expose `GameEngine`, moteur de gestion des combats asynchrones. Le point d'entrée public est exporté par `__init__.py`; l'implémentation se trouve dans `engine.py`.

Les règles de combat et les modèles de personnages restent définis dans les modules métier. Les changements apportés ici doivent préserver les contrats asynchrones et être accompagnés des tests de combat concernés.
