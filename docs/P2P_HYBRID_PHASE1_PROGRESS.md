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

- [x] `GameService.command` authentifie et valide la commande avant de construire un `Command`.
- [x] `GameService` délègue l'exécution des commandes d'aventure à `SimulationEngine.execute_command`.
- [x] `GameService.tick` passe par `SimulationEngine` et un `TickContext`.
- [x] Les événements de session passent par des objets `Event`.
- [x] Le runtime historique conserve ses transactions et son ordre d'exécution.
- [ ] Valider tous les chemins de commande et les sessions multi-joueurs dans la CI complète.

## 3. Extraction progressive de SQLite

- [x] Ajouter `SQLiteSimulationStore` comme adaptateur du port de persistance.
- [x] Extraire le chargement et l'enregistrement de l'état de tutoriel.
- [x] Extraire l'ajout et la rétention des événements de session.
- [x] Refuser les écritures sur une révision périmée.
- [ ] Extraire les autres familles métier sans déplacer les contrôles d'identité et d'autorisation.
- [ ] Établir des adaptateurs de persistance alternatifs avant toute suppression de l'ancien chemin.

La première famille extraite est l'avancement de l'aventure via `tutorial.advance`. Les patrouilles de gardes restent coordonnées par l'adaptateur de service car elles ont des effets sur le monde persistant.

## 4. Équivalence et parité des commandes

- [x] Test de caractérisation comparant l'ancien appel direct à `tutorial.advance` et le nouveau `SimulationEngine`.
- [x] Comparaison de l'état complet, des messages et de l'état RNG.
- [x] Refus des ticks non monotones et des horloges qui reculent.
- [x] Tests P2P du cycle duel, de l'idempotence, du conflit de request_id et du refus d'un client non authentifié.
- [x] Tests P2P des commandes de déplacement, d'inventaire et d'achat/vente avec vérification de l'état SQLite.
- [x] Ajouter un scénario P2P initial d'artisanat, déséquipement et rééquipement avec contrôle de l'inventaire et de l'équipement persistés.
- [ ] Ajouter les scénarios de parité manquants pour combat tactique, échanges entre comptes et économie du monde vivant.
- [ ] Comparer les résultats autoritaires, événements, révisions, RNG et effets persistés pour chaque famille.
- [ ] Obtenir une CI complète verte sur le SHA final de cette phase.

## 5. Runtime hôte Pyodide

- [x] Ajouter `P2PHostRuntime`, isolé dans une base SQLite.
- [x] Conserver les jetons d'authentification internes dans le runtime hôte ; ils ne sont pas renvoyés aux clients locaux.
- [x] Ajouter un SharedWorker Pyodide utilisant l'archive du moteur existante.
- [x] Sérialiser les mutations reçues des ports clients sur une file unique.
- [x] Ajouter la route statique du worker et sa politique CSP.
- [x] Deux clients locaux partagent une session et voient les mêmes révisions et événements.
- [x] La reconnexion sur un nouveau port est couverte.
- [x] Fermeture idempotente et erreurs contrôlées après fermeture.

## 5.1 Persistance navigateur et reprise durable

- [x] SQLite fichier-backed avec journal `DELETE` et synchronisation `FULL` ; `:memory:` reste le défaut.
- [x] Monter IDBFS dans le SharedWorker, restaurer IndexedDB avant l'ouverture de SQLite et synchroniser après les mutations validées.
- [x] Refuser les requêtes lorsque la synchronisation durable échoue, en passant le runtime en état dégradé.
- [x] Persister l'identifiant client, le joueur associé, l'empreinte SHA-256 du jeton de reprise, son expiration et son état de révocation.
- [x] Révoquer les jetons et les renouveler à chaque reprise.
- [x] Remplacer le jeton interne du joueur après reprise ; il n'est jamais communiqué au navigateur.
- [x] Ajouter les tests de jeton invalide, expiré, révoqué et réutilisé après rotation.
- [x] Étendre le test SharedWorker pour reprendre une session après création d'un nouveau runtime Pyodide et restauration IDBFS.
- [ ] Valider la CI complète sur le SHA final.
- [ ] Tester une interruption brutale pendant `syncfs` et une base SQLite incomplète.
- [ ] Mesurer quotas, latence, migrations et compatibilité des navigateurs cibles (Chromium, Firefox et Safari).
- [ ] Documenter les limites transactionnelles de la synchronisation IDBFS.

Le jeton de reprise a une durée de validité de 30 jours. Il est stocké sous forme d'empreinte, renouvelé lors d'une reprise réussie et invalidé par rotation ou révocation.

## 6. Deux clients locaux avant WebRTC

- [x] Deux ports clients sur un même SharedWorker.
- [x] Deux joueurs distincts, création et adhésion à une session.
- [x] Démarrage, commande de jeu et état partagé.
- [x] Reconnexion sur un nouveau port avec un jeton de reprise aléatoire de 256 bits.
- [x] Reprise après redémarrage complet du worker et création d'un nouveau runtime Pyodide.
- [x] Refus d'un jeton invalide et refus de réutilisation d'un ancien jeton après rotation.
- [x] Échec de synchronisation simulé : le worker refuse ensuite les requêtes.
- [x] Ajouter les tests de commandes simultanées dans un duel et de rejeu concurrent d'un même request_id.
- [x] Tester l'isolation d'une corruption JSON dans une session face à la lecture d'une autre session indépendante.
- [ ] Tester la progression concurrente de plusieurs sessions indépendantes.
- [ ] Tester interruption de stockage et récupération explicite.

Ce prototype valide plusieurs clients locaux connectés à un hôte partagé dans un même navigateur. Il ne valide ni une connexion réseau entre machines, ni l'élection d'un hôte, ni la réplication P2P.

## Invariants conservés

- Les clients envoient des intentions ; ils ne valident pas les règles métier.
- L'authentification, les permissions et la validation restent dans `GameService`.
- Le snapshot `jeux-rpg-simulation` v1 reste `backend_only` ; il n'est pas exposé aux clients.
- Le runtime D1 conserve ses transactions et son fencing.
- Aucun test n'est ignoré, neutralisé ou transformé en succès artificiel.
- Les tests Tk Windows restent bloquants tant que l'environnement Tcl/Tk Windows ne fournit pas `init.tcl`.
- Le déploiement Vercel de production reste manuel (`workflow_dispatch`).
- La PR #112 reste ouverte et non fusionnée.

## État de validation

Les cases décrivent les tests et changements ajoutés, pas leur réussite en CI. Les tests de reprise durable, de parité initiale (déplacement, inventaire, achat/vente, artisanat et équipement), de concurrence P2P et d'isolation après corruption viennent d'être ajoutés. La première CI a révélé deux assertions de test incorrectes, corrigées sur le HEAD `267270bc1ec45fada00670b6ae146597b26c2764` : le trajet stocke l'identifiant de route `rosee_brume` et `state` renvoie directement le snapshot. La nouvelle CI complète est en cours ; aucun test n'a été ignoré ou neutralisé. La phase 1 ne doit pas être déclarée terminée avant une CI complète verte et la fermeture des critères encore ouverts ci-dessus.

## Mise à jour — 7 décembre 2026, couverture complémentaire

Le test P2P de combat tactique vérifie maintenant le refus hors portée sans mutation SQLite, puis les dégâts, l'événement et la révision après une frappe valide. La matrice P2P inclut aussi le refus explicite d'un échange entre deux clients locaux non associés à des comptes, et une contribution au monde vivant qui vérifie en une commande la dépense du joueur, les réserves de la ville, le checkpoint, l'événement et la révision. Le SharedWorker du navigateur active désormais le monde vivant.

Un test supplémentaire fait progresser deux sessions indépendantes en parallèle. Le parcours IDBFS simule un échec de synchronisation, redémarre un runtime Pyodide distinct et vérifie que l'inscription non confirmée n'a pas été persistée. Ces scénarios sont ajoutés sur le HEAD `908d002df1d1cf2012266d7a3f87cee723e2db3f` ; la CI complète est en cours. Aucun test n'a été ignoré ou neutralisé.

Restent à valider avant clôture : CI complète verte sur un même SHA, couverture nominale/refusée plus systématique des commandes, mesure des quotas/latences IDBFS et compatibilité navigateur au-delà du test Node/Pyodide.
