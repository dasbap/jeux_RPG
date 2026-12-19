# Factories du cœur historique

Ce répertoire contient le registre `Factory` et les factories spécialisées utilisées par `GameController` pour créer des objets métier.

- `factory.py` enregistre les factories, les retrouve par classe ou nom et délègue la création.
- `Character_factory.py` configure la création des personnages.

La configuration d'une factory est conservée dans l'instance ; ses attributs communs et sa dernière création peuvent donc influencer les appels suivants. Ce mécanisme historique est distinct des constructeurs et services du serveur multijoueur.
