# Internationalisation

Ce package fournit les fonctions de traduction du jeu.

- `__init__.py` expose notamment `t`, `get_translator`, les fonctions de traduction des classes et la gestion du cache.
- `translations/` contient les dictionnaires de traduction chargés à la demande.

La langue par défaut et les langues prises en charge sont définies dans le module. Une clé manquante retombe sur la langue par défaut puis, si elle reste absente, sur la clé elle-même. Les variables de formatage sont injectées au moment de l'appel à `t`.
