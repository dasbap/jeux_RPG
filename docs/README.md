# Documentation du projet

Ce répertoire contient la documentation fonctionnelle et technique de `jeux_RPG`.

- Les guides décrivent l'utilisation des modes de jeu et des outils.
- Les documents d'architecture expliquent les responsabilités et les flux entre sous-systèmes.
- Les audits et inventaires datés sont des instantanés : leur date et leur périmètre doivent être lus avant de les considérer comme l'état actuel.
- Les documents liés à une migration ou à une PR ne prouvent pas à eux seuls qu'une fonctionnalité est livrée. Vérifier le code, les tests et les exécutions CI correspondants.

Le [README racine](../README.md) sert de point d'entrée général ; ce répertoire approfondit les sujets techniques. L'[index documentaire complet](INDEX.md) recense tous les fichiers Markdown suivis dans le dépôt, y compris les rapports historiques et les instructions d'agents.

## Références principales

- [Index documentaire complet](INDEX.md) : inventaire des documents suivis dans le dépôt.
- [Architecture actuelle](ARCHITECTURE.md) : modes d'exécution, persistance, capacité et limites.
- [État documentaire](ETAT_DOCUMENTATION.md) : périmètre et traçabilité des audits historiques.
- [Maintenance documentaire](MAINTENANCE_DOCUMENTATION.md) : sources de vérité, contrats de docstrings, preuves et contrôles.

## Guides d'utilisation

- [Utilisation du Builder principal](UTILISATION_BUILDER.md) : démarrage de l'Atelier, navigation dans les catalogues, édition des cartes, interface, sprites, audio, validation, sauvegarde et export.
- [Guide détaillé du Builder de cartes](BUILDER_GUIDE.md) : outils de terrain, spawners, PNJ, portes, zones, assemblage et trajets.
- [Onglet Interface du Builder](INTERFACE_BUILDER.md) : réglages visuels et application au jeu.
- [Sprite Maker](SPRITES.md) : création et association des sprites.
- [Audio](AUDIO_8BIT.md) : sons et associations audio.
