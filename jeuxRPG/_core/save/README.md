# Persistance locale du cœur historique

Ce répertoire fournit les primitives de sauvegarde utilisées par le contrôleur historique : validation d'identifiants, contrôle des chemins, écriture JSON atomique et gestion des entités sauvegardées.

Ces fonctions concernent ce mécanisme local. Elles ne décrivent pas le stockage SQLite utilisé par le service multijoueur, qui possède ses propres modules de persistance.
