# Serveur et services multijoueurs

Ce répertoire contient le serveur web du jeu et les composants qui portent l'état multijoueur.

## Responsabilités

- `server.py` expose le serveur HTTP, sert les ressources du client et orchestre les traitements périodiques.
- `service.py` porte les opérations métier, les sessions, les commandes, les transactions et la simulation persistante.
- Les modules voisins séparent les responsabilités : comptes, authentification, commandes, état local, journalisation, persistance, simulation, transport temps réel et signalisation P2P.
- `migrations/` contient les évolutions du schéma de persistance.
- `web/` contient les ressources web associées au serveur.

Le serveur conserve l'autorité sur les opérations qu'il valide et persiste. La présence de composants de transport P2P ne signifie pas que toutes les fonctions d'un réseau pair-à-pair complet (élection d'hôte, reprise après panne ou relais universel) sont nécessairement disponibles : se référer aux documents P2P et aux tests correspondant à chaque capacité.
