# Phase 1 P2P hybride — extraction du moteur et prototype local

**Branche :** `rpg/p2p-hybrid-audit`  
**PR :** [#112](https://github.com/dasbap/jeux_RPG/pull/112)

Cette phase prépare un moteur de simulation indépendant du transport. Elle ne bascule pas encore l'autorité des sessions vers un joueur et n'introduit pas WebRTC.

## 1. Contrats indépendants

- [x] `SimulationState` porte session, révision, tick logique, horloge de jeu et données métier.
- [x] `Command` représente une intention identifiée sans dépendance HTTP/WebSocket.
- [x] `Event` représente un événement séquencé par session.
- [x] `TickContext` injecte l'horloge, le delta et la source aléatoire.
- [x] `PersistencePort` définit le chargement, l'enregistrement et l'ajout d'événements.
- [x] Tests de validation des identifiants, compteurs, mappings et valeurs temporelles finies.

## 2. Adaptation de GameService

- [x] `GameService.command` construit un `Command` après authentification et conserve l'idempotence existante.
- [x] `GameService.tick` passe par `SimulationEngine` et un `TickContext`.
- [x] Les événements de session passent par des objets `Event`.
- [x] Le runtime historique conserve ses transactions et son ordre d'exécution.
- [ ] Valider tous les chemins de commande et les sessions multi-joueurs dans la CI.

## 3. Extraction progressive de SQLite

- [x] Ajouter `SQLiteSimulationStore` comme adaptateur du port de persistance.
- [x] Extraire le chargement et l'enregistrement de l'état de tutoriel.
- [x] Extraire l'ajout et la rétention des événements de session.
- [x] Refuser les écritures sur une révision périmée.
- [ ] Extraire les autres familles métier sans déplacer les contrôles d'identité et d'autorisation.
- [ ] Établir des adaptateurs de persistance alternatifs avant toute suppression de l'ancien chemin.

La première famille extraite est l'avancement de l'aventure via `tutorial.advance`. Les patrouilles de gardes restent coordonnées par l'adaptateur de service car elles ont des effets sur le monde persistant.

## 4. Équivalence avec l'ancien moteur

- [x] Ajouter un test de caractérisation comparant l'ancien appel direct à `tutorial.advance` et le nouveau `SimulationEngine`.
- [x] Comparer l'état complet, les messages et l'état RNG.
- [x] Vérifier le refus des ticks non monotones et des horloges qui reculent.
- [ ] Obtenir le succès CI du test de parité sur le SHA courant.
- [ ] Étendre les fixtures de parité aux commandes de déplacement, combat, inventaire et économie.

## 5. Runtime hôte Pyodide

- [x] Ajouter `P2PHostRuntime`, isolé dans une base SQLite en mémoire.
- [x] Conserver les jetons d'authentification dans le runtime hôte ; ils ne sont pas renvoyés aux clients locaux.
- [x] Ajouter un SharedWorker Pyodide utilisant l'archive du moteur existante.
- [x] Sérialiser les mutations reçues des ports clients sur une file unique.
- [x] Ajouter la route statique du worker et sa politique CSP.
- [ ] Valider le chargement Pyodide et les dépendances dans la CI UI.

## 6. Deux clients locaux avant WebRTC

- [x] Ajouter un test Node qui ouvre deux ports sur le même SharedWorker.
- [x] Enregistrer deux joueurs distincts.
- [x] Créer et rejoindre une session avec une invitation.
- [x] Démarrer le duel et envoyer une attaque depuis le premier client.
- [x] Vérifier que les deux clients observent la même révision et les mêmes joueurs.
- [ ] Obtenir le succès CI du test Pyodide à deux clients.
- [ ] Ajouter ensuite les tests de déconnexion/reconnexion et de fermeture de l'hôte.

Ce prototype valide deux clients locaux connectés à un hôte partagé dans un même navigateur. Il ne valide ni une connexion réseau entre machines, ni l'élection d'un hôte, ni la réplication P2P.

## Invariants conservés

- Les clients envoient des intentions ; ils ne valident pas les règles métier.
- L'authentification, les permissions et la validation restent dans `GameService`.
- Le snapshot `jeux-rpg-simulation` v1 reste `backend_only` ; il n'est pas exposé aux clients.
- Le runtime D1 conserve ses transactions et son fencing.
- Aucun test n'est ignoré, neutralisé ou transformé en succès artificiel.
- Les tests Tk Windows restent bloquants tant que l'environnement Tcl/Tk Windows ne fournit pas `init.tcl`.
- Le déploiement Vercel de production reste manuel (`workflow_dispatch`).

## État de validation

Les cases décrivent les changements présents dans le code, pas leur réussite en CI. Les validations de la révision courante sont suivies dans GitHub Actions et doivent toutes être terminées avant de considérer cette phase validée.
