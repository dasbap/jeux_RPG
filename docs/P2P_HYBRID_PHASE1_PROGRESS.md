# Phase 1 P2P hybride — suivi de l'extraction

**Branche :** `rpg/p2p-hybrid-audit`  
**PR :** [#112](https://github.com/dasbap/jeux_RPG/pull/112)

Ce document suit les premiers changements de phase 1. Il ne déclare pas l'extraction du moteur terminée.

## Objectif

Définir une frontière indépendante du transport et de la persistance avant de déplacer les mutations de `GameService`. Le runtime D1 et le mode serveur restent les références de compatibilité pendant cette étape.

## Premier incrément — contrats de simulation

- [x] Introduire `SimulationState` avec session, révision, tick, horloge de jeu et données métier.
- [x] Introduire `Command` sans dépendance HTTP/WebSocket.
- [x] Introduire `Event` avec séquence et tick explicites.
- [x] Introduire `TickContext` avec horloge, delta et source aléatoire injectée.
- [x] Définir `RandomSource` et le port `PersistencePort`.
- [x] Ajouter des tests de validation des identifiants, compteurs, mappings et valeurs temporelles finies.
- [ ] Exécuter les tests ciblés et la suite complète sur le SHA courant.
- [ ] Faire consommer ces contrats par un adaptateur du runtime actuel.
- [ ] Extraire une première famille de règles métier sans accès direct à SQLite.
- [ ] Comparer les résultats de l'adaptateur historique et du moteur extrait sur les mêmes états et commandes.

## Invariants

- Les contrats ne transportent aucun token d'authentification, secret de compte ou permission bancaire.
- Un objet `SimulationState` n'est pas automatiquement un snapshot réseau. Le snapshot actuel `jeux-rpg-simulation` v1 reste strictement `backend_only`.
- Les commandes restent des intentions non fiables ; leur validation métier et leur autorisation ne sont pas transférées au client.
- Les séquences d'événements doivent être monotones par session et leur attribution sera faite par le moteur, pas par le client.
- Les temps de jeu restent distincts des temps muraux/monotones.
- Le runtime D1 conserve ses transactions et son fencing jusqu'à une bascule progressive validée.

## Vérification

Aucun résultat de test n'est présumé par la création des contrats. La validation attend les workflows du SHA courant. Le test Windows qui requiert Tcl/Tk doit s'exécuter avec le runtime fourni par Windows ; aucun skip ou xfail ne doit le remplacer.
