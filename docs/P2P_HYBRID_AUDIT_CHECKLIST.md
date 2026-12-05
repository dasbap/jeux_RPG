# Checklist d'audit — migration P2P hybride

**Base vérifiée :** `master` après PR #111, SHA `7da66370ae9d0211c014efb072a8bd1f8c81bf3d`  
**Branche de travail :** `rpg/p2p-hybrid-audit`  
**Document de référence :** [P2P_HYBRID_MIGRATION.md](P2P_HYBRID_MIGRATION.md)

Légende :

- [x] vérifié par lecture du code au SHA indiqué ;
- [ ] reste à faire ou nécessite une preuve d'exécution ;
- [!] risque / décision bloquante.

Une case cochée signifie que le point a été audité statiquement, pas qu'une fonctionnalité de migration existe.

## A. Architecture d'exécution

- [x] Entrée applicative identifiée : `app.py` → `create_app()` dans `realtime.py`.
- [x] Transport WebSocket identifié : `/api/ws`, authentification de socket, routage des messages API et diffusion d'état.
- [x] Fallback HTTP du navigateur identifié dans `web/realtime.js`.
- [x] Sélection du runtime identifiée dans `runtime_configuration.py`.
- [x] Runtime Vercel/D1 identifié : `D1Coordinator.rpc()` → snapshot D1 → `RuntimeStore` SQLite mémoire → tick + requête → commit atomique.
- [x] Runtime persistant identifié : `Coordinator` avec ticker 200 ms, sauvegarde différée ; `SingleCoordinator` avec heartbeat/fencing D1.
- [x] Processus `host.py` identifié comme serveur persistant d'exploitation, non comme hôte joueur P2P.
- [x] Aucun flux WebRTC/ICE/DataChannel/TURN ni élection d'hôte joueur trouvé dans l'arbre de code examiné.
- [ ] Exécuter un parcours réseau en environnement déployé et confirmer les chemins réels via traces.
- [ ] Mesurer les requêtes D1, les temps CPU et le volume de données par action.

## B. Entrées autoritaires et commandes

### B1. Entrée unique des mutations

- [x] `GameService.command()` est l'entrée des commandes de jeu authentifiées.
- [x] Validation de la forme de commande et des paramètres via la table `allowed`.
- [x] Protection contre les rejeux : `request_id`, empreinte de payload, table `receipts` et conflit en cas de réutilisation différente.
- [x] Validation de révision de session avant mutation dans les flux concernés.
- [x] Dispatch vers `_execute()`, puis vers les handlers spécialisés.
- [x] Les mutations de l'aventure sont principalement centralisées par `_execute_adventure()` → `tutorial.execute()`.
- [x] Le commerce entre joueurs est un chemin distinct : `_execute_trade()`.
- [x] Le monde vivant dispose d'un chemin distinct via `LivingWorldMixin`.

### B2. Catalogue des commandes exposées par `GameService.command()`

| Domaine | Actions | Handler / sous-système principal |
| --- | --- | --- |
| Sessions / duel | `create`, `join`, `start`, `attack`, `leave` | `_execute_create`, `_execute_join`, `_execute_duel` |
| Démarrage aventure | `tutorial` | `_execute_tutorial`, `tutorial.new_party` |
| Exploration / monde | `enter_zone`, `explore`, `travel`, `move`, `talk`, `story` | `tutorial.execute`, `fields`, `world`, `narrative` |
| Combat joueur | `strike`, `skill`, `walk`, `battle_move`, `move_axis`, `stop_move`, `hide`, `harvest`, `leave_battle` | `tactics.execute`, `tutorial._execute_attack` |
| Combat tactique | `control_units`, `unit_order`, `unit_skill` | `tactics.control` |
| Repos / fatigue | `rest`, `recovery`, `pace` | `fatigue`, récupération du personnage |
| Religion / progression | `religion`, `endgame_claim` | `religion`, `content.claim_endgame` |
| Équipement / artisanat | `craft`, `upgrade`, `equip`, `unequip`, `discard` | `forge`, `carrying` |
| Commerce PNJ | `buy`, `sell`, `bag_upgrade` | `economy`, `carrying`, comptes marchands |
| Banque / auberge / bestiaire | `bank`, `inn`, `lore` | `banks`, `inns`, `bestiary_notes` |
| Déplacements organisés | `coach` | `coaches.depart` |
| Économie du monde vivant | `world_help`, `world_buy`, `world_sell` | `LivingWorldMixin` |
| Échange entre joueurs | `trade` | `_execute_trade` ; deux états de groupe peuvent être modifiés |

Les paramètres optionnels/compatibilités (`position`, `position_seq`, `paths`, `encounter`, `bank_permission`, etc.) sont également contrôlés dans `command()`. Ne pas recopier une liste d'actions dans le futur protocole sans la comparer automatiquement à cette table.

### B3. Mutations et dépendances métier

| Mutation / famille | Point de mutation repéré | État concerné | Références de tests existantes |
| --- | --- | --- | --- |
| Création / adhésion / démarrage / fin de session | `service._execute_create/join/duel` | `sessions`, `members`, `events` | `test/server/test_multiplayer.py` |
| État de l'aventure | `service._execute_adventure` écrit `tutorials.data` et incrémente `sessions.revision` | agrégat JSON `tutorials.data` | `test/server/test_multiplayer.py`, tests `test/world/*`, `test/combat/*` |
| Déplacement / itinéraire | `tutorial._execute_travel`, `continue_journey`, `tactics.execute`, `fields.transition` | position, trajet, transit, route et séquence de position | `test/world/test_travel.py`, `test/world/test_travel_checkpoints.py`, `test/e2e/node/verify_motion_client.cjs`, `verify_reconnect_endurance.cjs` |
| Combat / compétences / effets | `tutorial._execute_attack`, `tactics.execute`, `tactics.advance`, `tactics.complete_casts`, `bleeding.advance` | personnages, mobs, invocations, cooldowns, effets, rencontre | `test/combat/*`, `test/server/test_multiplayer.py` |
| Contrôle d'unités | `tactics.control` | ordres, positions, routes, cibles et compétences des unités | `test/combat/test_tactics.py`, tests e2e tactiques |
| Récolte / terrain | `fields.execute`, `fields.advance`, `fields.reveal` | carte de terrain, ressources, cadavres, découverte | `test/world/test_fields.py`, e2e harvest |
| Progression / ressources | `progression.resources`, `progression.health_resources`, `achievements.settle` | XP, niveaux, PV, ressources, succès | tests combat, serveur et progression |
| Inventaire / équipement / artisanat | `carrying`, `forge`, `banks`, `economy` | inventaire, poids, équipements, recettes, soldes | e2e equipment/economy/banks, tests serveur |
| Quêtes / dialogues | `narrative.interact`, `narrative.combat_messages` | journal, étapes, mémoire PNJ, progression de quête | `test/e2e/browser/verify_narrative.cjs`, `verify_npc_dialogue.cjs` |
| Échange joueur-joueur | `service._execute_trade` | inventaires et or de deux joueurs, deux lignes `tutorials`, deux révisions | tests de commerce/économie à vérifier spécifiquement |
| Monde persistant | `LivingWorldMixin._advance_world`, `_execute_living_world` | tables/état `world_life`, marchands, caravanes, villes | `test/server/test_living_world_service.py`, `test/world/test_living_world.py` |
| Patrouilles PNJ | `guard_patrols.attach/commit` autour de `tutorial.advance` | groupes de gardes, positions, combats, échéances | `test/combat/test_guard_patrols.py`, e2e guard patrols |
| Brouillard / visibilité | `fields.reveal`, `tactics.vision_cells`, `cartography` | cellules explorées/visibles, cartes connues | e2e atlas, cave, bridge, fog/visibility à inventorier |

**Limite de l'inventaire :** le modèle d'aventure est un agrégat JSON stocké dans `tutorials.data`. La liste ci-dessus suit les principaux chemins, mais chaque sous-module métier doit encore être parcouru pour identifier les champs mutés, l'aléatoire et les dépendances indirectes. Les tests cités sont des candidats existants, pas une preuve que chaque cas y est couvert.

## C. Simulation périodique

- [x] `GameService.tick()` identifié comme tick d'orchestration.
- [x] Tick global : `_now()`, `_advance_world()`, `_expire()`.
- [x] Pour chaque session `running` : lecture de `tutorials.data`, `guard_patrols.attach()`, `tutorial.advance()`, `guard_patrols.commit()`.
- [x] Si l'état change : mise à jour de `tutorials.data`, incrément de `sessions.revision`, ajout des événements.
- [x] Préparation des vues par joueur possible dans le tick ; les vues préparées sont un cache, pas l'état autoritaire.
- [x] `tutorial.advance()` fait avancer ressources, terrain, casts, saignement, tactiques, messages narratifs, effets, trajets et rendez-vous.
- [x] `fields.advance()` et `tactics.advance()` sont des sous-ticks qui modifient l'état.
- [x] `GameClock` et `now` injecté rendent l'horloge de jeu distincte de l'horloge murale.
- [ ] Établir la liste complète des minuteries/cooldowns par système et leurs unités (temps réel vs temps de jeu).
- [ ] Identifier toutes les sources aléatoires et injecter un RNG à état sérialisable pour le rejeu.
- [ ] Vérifier si toutes les fonctions appelées depuis le tick sont pures hors mutation de `party`/DB.
- [ ] Mesurer le budget CPU d'un tick par session et par nombre d'entités.

### Ordonnancement constaté

- Runtime persistant `Coordinator.ticker` : sommeil 0,2 s entre ticks.
- Runtime D1 : appelle `store.service.tick()` dans chaque transaction avant la requête ; pas de ticker permanent propre à l'instance.
- Mode solo navigateur : `SoloGame.dispatch()` appelle `service.tick(active_session)` lors d'une requête authentifiée ; ce n'est pas le même ordonnancement qu'un serveur persistant.

## D. État et persistance

### D1. Stockage

- [x] Schéma versionné par migrations SQL dans `jeuxRPG/multiplayer/migrations/`.
- [x] Tables principales identifiées dans `schema.REQUIRED_TABLES`.
- [x] `sessions`, `members`, `events`, `receipts`, `receipt_expiry`, `tutorials` sont suivies par `RuntimeStore`.
- [x] `tutorials.data` contient l'agrégat d'aventure, dont une grande partie de l'état de jeu.
- [x] Comptes, statuts, audit et tables sociales ont des chemins de capture dédiés.
- [x] `RuntimeStore.capture()` détecte les différences et prépare les lots de checkpoint.
- [x] Les reçus ont un suivi dédié via `journal_changes`.
- [x] `state_bundles.py` construit des bundles d'affichage différentiel ; ce format n'est pas un snapshot complet de simulation.
- [ ] Définir un schéma de snapshot de simulation versionné, distinct de la vue publique et des bundles UI.
- [ ] Définir la politique de conservation et de compactage du journal de commandes/événements pour une reprise P2P.
- [ ] Identifier précisément les champs personnels/secrets à ne jamais répliquer aux pairs.
- [ ] Définir la frontière des données qui restent toujours sous contrôle backend (comptes, authentification, sanctions, transactions persistantes).

### D2. Classification initiale

| Classe | Données | Traitement cible |
| --- | --- | --- |
| Simulation répliquée | agrégat d'aventure `tutorials.data`, sessions actives, positions, entités, combat, quêtes, découvertes | snapshot + journal d'événements validés entre pairs |
| Autorité / coordination | hôte, epoch, bail, présence, membres de session | backend de coordination, avec messages signés/validés |
| Persistance sensible | comptes, sessions d'auth, tokens, mots de passe, audit, sanctions et données sociales privées | backend uniquement |
| Reçus et idempotence | `receipts`, `receipt_expiry` | journal de commandes borné ; persistance backend des opérations sensibles |
| Présentation | vues préparées, bundles UI, assets, audio, sprites | reconstruits côté client ; ne pas utiliser comme état de reprise |

Cette classification est une proposition à confirmer avec les migrations SQL et les handlers de chaque domaine avant de figer le protocole.

## E. Prédiction et synchronisation cliente

- [x] `motion_client.js` prédit localement le mouvement continu en combat.
- [x] Le client utilise l'horloge serveur estimée, les règles de vitesse et la géométrie locale.
- [x] Les intentions sont envoyées via `move_axis` / `stop_move` avec `position` et `position_seq`.
- [x] Le backend valide position/vitesse et renvoie des refus tels que `movement_speed`, `invalid_position`, `cannot_move`.
- [x] Le client rejette des snapshots obsolètes et réconcilie la vision.
- [ ] Étendre la cartographie aux autres prédictions éventuelles (animations, cast, cooldown, déplacement hors combat, interaction).
- [ ] Définir une séquence de commande globale par client et une séquence d'événement globale par session.
- [ ] Définir les règles de rejeu des intentions en attente après migration d'hôte.
- [ ] Vérifier que les timers d'interface dérivent d'une horloge autoritaire et ne sont pas figés par la cadence des snapshots.

## F. Matrice de tests de référence

Les fichiers suivants existent dans le dépôt au SHA audité. Cette liste indique où construire/compléter les tests de caractérisation ; elle ne prétend pas que les assertions couvrent déjà tous les cas.

| Domaine | Tests existants à réutiliser |
| --- | --- |
| Commandes, révisions, rejeu, concurrence, duel | `test/server/test_multiplayer.py`, `test/server/test_command_concurrency.py` |
| WebSocket, routage, erreurs, reconnexion | `test/server/test_realtime.py`, `test/server/test_realtime_failures.py`, `test/server/test_realtime_health.py` |
| Runtime D1 et conflits de snapshot | `test/persistence/test_d1_runtime.py`, `test/persistence/test_d1_client.py`, `test/persistence/test_runtime_storage_check.py` |
| Runtime persistant / fencing | `test/deploy/test_single_runtime.py`, `test/persistence/test_turso_only_checkpoints.py` |
| Schéma et migrations | `test/persistence/test_schema_migrations.py` |
| Moteur / simulation combat | `test/combat/test_tactics.py`, `test/combat/test_combat.py`, `test/combat/test_guard_patrols.py`, ensemble `test/combat/*` |
| Monde / trajets / terrain | `test/world/test_adventure.py`, `test/world/test_travel.py`, `test/world/test_fields.py`, `test/world/test_living_world.py` |
| Prédiction et transport navigateur | `test/e2e/node/verify_motion_client.cjs`, `verify_transport.cjs`, `verify_reconciliation_browser.cjs`, `verify_polling.cjs` |
| Runtime Python/Pyodide navigateur | `test/e2e/node/verify_browser_solo.cjs`, `verify_solo_transport.cjs`, `verify_carrying_pyodide.cjs`, `test/persistence/test_browser_solo.py` |
| Économie / équipement / progression | `test/e2e/browser/verify_economy_browser.cjs`, `verify_equipment_browser.cjs`, `verify_banks_browser.cjs`, tests serveur correspondants |

### F1. Assertions réellement lues — couverture partielle confirmée

Les assertions suivantes ont été lues dans les corps de tests au SHA de base audité. Elles prouvent uniquement les comportements indiqués.

| Domaine | Tests et assertions observées | Ce que cela prouve / ne prouve pas |
| --- | --- | --- |
| Combat / cooldowns / mouvement | `test/combat/test_tactics.py` : coûts d'énergie et cooldown, refus de téléportation et de trajectoire invalide sans mutation, poursuite autonome, casts interrompus, saignement périodique, mort/récompense, plafond XP personnel et persistant | Prouve plusieurs règles de simulation et refus atomiques en mémoire. Ne prouve pas le rejeu complet du combat après snapshot. |
| Patrouilles PNJ | `test/combat/test_guard_patrols.py` : état partagé sauvegardé sans contexte privé, pas de double tick entre sessions, récupération idempotente, attaques non dupliquées au même timestamp, batch D1 contenant `meta.world_life` et `tutorials` | Prouve les invariants de patrouille ciblés et une frontière de checkpoint commune. Ne prouve pas tous les scénarios de bascule d'autorité P2P. |
| Monde vivant | `test/world/test_living_world.py` : catch-up égal à une simulation continue après sérialisations/reprises, échéance répétée sans effet, simulation bornée, rollback SQLite puis reprise depuis disque | Prouve la reproductibilité du calendrier du monde vivant et sa récupération transactionnelle dans les scénarios testés. Ne prouve pas le rejeu déterministe du combat principal. |
| Actions du monde vivant | `test/server/test_living_world_service.py` : échec d'insertion du reçu provoquant rollback de l'or et du stock ; mutation monde + aventure dans le même batch ; achats idempotents | Prouve le rollback du chemin d'achat testé et la présence des deux agrégats dans le batch. Ne couvre pas toutes les branches d'aide/commerce ni la réplication pair-à-pair. |
| Commerce entre joueurs | `test/economy/test_economy.py` : transfert entre deux sauvegardes, répétition du même request id sans double transfert, refus allié/distance sans mutation, échange dans une sauvegarde partagée avec conservation de l'or et des objets | Prouve les cas nominaux et refus listés. Aucun test lu ne force une panne entre l'écriture du premier et du second agrégat ; l'atomicité en cas de panne doit rester à caractériser. |
| Inventaire | `test/economy/test_carrying.py` : sac plein refuse achat/déséquipement sans changement, poids affecte vitesse, changement de charge annule route, butin partagé refusé si un sac ne peut pas recevoir | Prouve plusieurs invariants inventaire/déplacement. Ne couvre pas toutes les opérations de stockage et banque. |
| Auberge | `test/economy/test_inns.py` : coût, respawn, migration de sauvegarde, refus de paiement/localisation, expiration de chambre, récupération accélérée, financement sponsorisé | Prouve les assertions présentes dans ce fichier ; ne couvre pas toute l'interaction avec une reprise d'hôte. |
| Narration / mémoire | `test/story/test_narrative.py` : faits et journal personnels, apprentissage d'informations après écoute, choix et quêtes par joueur, progression/reprise d'arc narratif, financement PNJ | Prouve les scénarios narratifs listés. Les relations de factions et la circulation générale des nouvelles ne sont pas couvertes par ces seuls tests. |
| Progression générale | `test/story/test_progression.py` vérifie les calculs de niveau/XP du modèle Character ; `test/combat/test_tactics.py` vérifie le plafond XP de kill côté aventure | Les tests de progression du modèle Character ne remplacent pas une caractérisation du tick autoritaire complet. |

**Correction de portée :** la matrice F initiale localise des fichiers candidats ; F1 distingue désormais les assertions effectivement lues. Les tests de commerce joueur-joueur ne doivent pas être décrits comme une preuve de rollback en cas de panne au milieu de deux sauvegardes tant que ce cas n'est pas ajouté.

### Tests de caractérisation à ajouter avant extraction

- [ ] Même état initial + même commande + même RNG → même nouvel état et mêmes événements.
- [ ] Même état initial + même séquence de ticks → même état final.
- [ ] Rejeu du journal après snapshot → même hash d'état.
- [ ] Ordre inversé de deux commandes concurrentes → résultat défini par séquence, sans perte de mutation.
- [ ] Deux sessions indépendantes → aucune mutation croisée.
- [ ] Échange joueur-joueur → atomicité des deux agrégats.
- [ ] Combat interrompu à chaque frontière de tick → reprise sans double dégâts/récompenses.
- [ ] Mouvement interrompu → reprise sans téléportation ni dépense d'endurance dupliquée.
- [ ] Reprise avec RNG et horloge restaurés → même apparition/choix aléatoire.
- [ ] Snapshot de schéma N chargé par runtime N et refus explicite d'une version incompatible.

## G. Décisions techniques avant extraction

- [!] Le code métier reçoit actuellement `self.db`, `self.clock`, `self.random`, présence runtime et configuration. Il n'est pas encore un moteur pur indépendant du stockage.
- [!] Le hasard par défaut est `secrets.SystemRandom().random` dans `GameService`. Il n'expose pas un état RNG reproductible : le rejeu déterministe exige un générateur explicite et sérialisable.
- [!] Les opérations sensibles de compte/économie ne doivent pas être déléguées à un hôte joueur sans validation backend.
- [!] `guard_patrols.attach/commit` couple le tick de simulation à des accès DB via le service.
- [!] `LivingWorldMixin` et le monde vivant ont leur propre état persistant ; leur frontière de réplication doit être définie.
- [!] `GameService.tick()` prépare parfois des vues en plus de simuler : cette préparation doit être séparée du tick autoritaire.
- [ ] Définir un contrat `SimulationState`, `Command`, `Event`, `TickContext`, `RandomSource` et `PersistencePort`.
- [ ] Définir les transactions métier atomiques, notamment trade, banque, récompenses et progression.
- [ ] Définir le modèle d'événements versionné et les règles de compatibilité de snapshots.
- [ ] Décider du runtime hôte après prototype comparatif Pyodide Worker / Python local.


## I. Audit métier approfondi — première passe statique

**Base de lecture :** `7da66370ae9d0211c014efb072a8bd1f8c81bf3d`.  
**Méthode :** lecture des points d'entrée et des écritures explicites dans les modules listés. Les champs ci-dessous sont les clés de premier niveau repérées ; ils ne constituent pas encore un inventaire exhaustif des sous-clés mutées indirectement par les objets `Character`, les handlers importés ou les helpers.

| Module | Mutations / données repérées | Dépendances et remarques |
| --- | --- | --- |
| `tutorial.py` | `characters`, `mobs`, `battle`, `ready`, `skill_ready`, `effect_at`, `position`, `journey`, `transit`, `step`, `kills`, `visited`, `spawn_timers`, `autosave_checkpoint` | Orchestrateur métier principal. Appelle progression, fatigue, narration, tactiques, économie, forge, banques, auberges, diligence et terrain. Reçoit le callable RNG du service. |
| `tactics.py` | `characters`, `mobs`, `battle`, `ready`, `skill_ready`, `effect_at` et sous-états des unités | Combat, déplacements, vision, invocations, casts, IA des mobs et récompenses. Reçoit le RNG pour casts/IA/drops ; plusieurs mutations transitent par les objets décompressés puis réécrits dans `party`. |
| `fields.py` | `field_map`, `mobs`, `fields`, `visited`, `spawn_timers`, état de combat et positions de terrain | Entrées/sorties de zones, récolte, révélations, expiration et repop. `repop()` crée des identifiants `combat_id` avec `uuid.uuid4()`, donc ces identifiants ne sont pas reproductibles par le RNG de simulation. |
| `fatigue.py` | `fatigue`, `characters`, `ready`, `autosave_checkpoint` | Dépenses et récupération liées au temps, à l'activité, au trajet et au combat. Le tick reçoit `now`, le ratio de jeu et les règles temporelles. |
| `progression.py` | ressources et statistiques des personnages sérialisés dans `characters` | Calculs de ressources/points de vie et progression. Les mutations finales sont réécrites via `tutorial.pack()`. |
| `bleeding.py` | altérations des mobs/personnages, dégâts périodiques et état de combat | Sous-système de tick appelé par les tactiques ; reçoit le RNG lorsqu'une défaite déclenche la résolution des récompenses. |
| `narrative.py` | progression de quêtes, journal, états narratifs et mémoire sociale des PNJ | Peut déclencher cartographie, économie, récompenses, succès et mémoire sociale ; ce n'est pas un simple système de lecture. |
| `cartography.py` | `cartography` et découvertes cartographiques | Écrit dans l'agrégat d'aventure ; visibilité et projection dépendent des cartes et du monde. |
| `social_memory.py` | `social_memory` | Mémoire relationnelle par joueur/PNJ, utilisée par les dialogues et reconnaissances. |
| `carrying.py` | inventaires, stockage, capacité et équipements associés aux personnages | Les opérations d'ajout/retrait sont partagées par forge, banques, économie, récompenses et butin. |
| `economy.py` | soldes, comptes marchands, inventaires et stocks/échanges | Les handlers de commerce utilisent les prix/catalogues et peuvent appeler banques et forge. L'échange inter-joueurs reste un autre chemin transactionnel dans le service. |
| `forge.py` | équipement, recettes/craft, découvertes et bonus d'ensemble | Dépend de carrying, economy, progression, fatigue, succès et contenu. |
| `banks.py` | comptes et stocks bancaires, permissions d'achat, transferts/dépôts/retraits | L'autorisation bancaire est stockée dans `party["bank_permissions"]` et son jeton est produit par `uuid.uuid4()`. Les paiements doivent rester soumis à validation atomique. |
| `inns.py` | mode de fatigue/hébergement, paiement et état de séjour | Dépend de la fatigue, des ressources, du mouvement et des positions ; les actions d'entrée/sortie sont exécutées dans l'agrégat d'aventure. |
| `coaches.py` | trajet/transit, position, paiement et état de restauration de zone | La diligence combine tarif, déplacement et changement de zone ; le trajet doit être réconcilié comme une seule mutation logique. |
| `achievements.py` | `achievements`, événements de combat et progression des personnages | Les récompenses sont réglées sur l'état de combat et les personnages ; les tests doivent vérifier l'absence de double attribution au rejeu. |
| `spawn_cycles.py` | `spawn_timers`, apparitions et échéances de repop | Dépend des définitions de spawners et du temps de jeu ; la création d'entités est liée à `fields.repop()`. |
| `guard_patrols.py` | escouades de patrouille dans l'état du monde vivant, rattachement temporaire à `battle`, checkpoints d'aventure | `attach()` avance et copie l'état du monde, pose un bail d'escouade et l'injecte dans le combat ; `commit()` retire la référence temporaire et sauvegarde le monde si son état a changé. Couplage simulation/persistance confirmé. |
| `living_world.py` | état partagé par royaume : file d'événements, villes, raids, caravanes, marchands, patrouilles | `WorldSimulation` travaille sur un état transmis ; `LivingWorld` charge/sauvegarde le JSON dans `meta` et exige une transaction SQLite ouverte pour écrire. Le tirage `roll(seed, identity, upper)` est déterministe par SHA-256, à distinguer du RNG de `GameService`. |
| `living_world_service.py` | état du monde vivant + `tutorials.data` + révision de session + événement | `_execute_living_world()` sauvegarde le monde et l'aventure dans la même transaction, après contrôle de révision et de l'état occupé. C'est une frontière d'atomicité à préserver. |

### I.1 Dépendances transversales confirmées

- **SQLite direct :** le service principal lit/écrit directement la base ; `LivingWorld` utilise `meta` pour l'état du monde ; `LivingWorldMixin` met à jour `tutorials.data`, `sessions.revision` et les événements. Les comptes et la présence ont leurs propres mixins/registries. L'extraction du moteur ne peut donc pas consister à déplacer simplement `tutorial.advance()` sur un client.
- **Transactions :** `GameService._transaction()` ouvre `BEGIN IMMEDIATE` ou un savepoint imbriqué. Le tick sauvegarde l'agrégat d'aventure après comparaison JSON ; `_execute_living_world()` écrit monde + aventure dans le même contexte transactionnel. Le commerce joueur-joueur doit être vérifié séparément sur son chemin dédié.
- **Temps :** `GameClock` calcule le temps de jeu à partir d'une ancre murale puis d'une horloge monotone, avec un ratio configurable. `GameService._now()` applique aussi un plancher persistant `meta.last_game`. À distinguer des horloges murales utilisées pour présence, expiration de sessions et observabilité, ainsi que de `time.monotonic()` utilisé pour limiter les logs.
- **Hasard de simulation :** le service injecte `random_source`, mais utilise par défaut `secrets.SystemRandom().random`. Le callable n'expose aucun état à sérialiser. Il est transmis aux chemins de spawn, combat, IA et drops. Un RNG à état explicite doit remplacer ce défaut avant de promettre un rejeu déterministe.
- **Identifiants non déterministes dans l'état :** `fields.repop()` génère les `combat_id` via `uuid.uuid4()` ; `banks.authorize()` génère un jeton de permission via `uuid.uuid4()` et le place dans `party["bank_permissions"]` : cette donnée doit être explicitement classée comme privée/éphémère et exclue des snapshots pair-à-pair publics, ou remplacée par une autorisation opaque validée côté backend. Ces valeurs ne sont pas des tirages de gameplay, mais elles rendent les snapshots/replays byte-à-byte différents si elles sont régénérées. Les identifiants de requête, de compte et de chat sont hors simulation et doivent rester générés par des sources cryptographiques côté backend.
- **Aléatoire hors simulation :** le jitter de reconnexion JavaScript et le backoff D1 utilisent du hasard pour répartir les tentatives réseau ; ils ne doivent pas entrer dans le journal de simulation.
- **Monde vivant :** son tirage déterministe par hash est reproductible à partir de `seed` et `identity`, mais le JSON de monde est actuellement stocké via SQLite/D1. Une réplication pair-à-pair nécessite de versionner cet état et son catalogue, pas seulement `tutorials.data`.

### I.2 Portée de cette passe et éléments encore ouverts

- [x] Principaux modules métier parcourus et familles de champs de premier niveau recensées (lecture statique, SHA de base indiqué ci-dessus).
- [x] Sources aléatoires de la simulation principale et générateurs d'identifiants non déterministes repérés dans les modules parcourus.
- [x] Frontières SQLite explicites du service, du monde vivant et des interactions de monde vivant confirmées.
- [ ] Sous-clés exhaustives de chaque objet `Character`, mob, unité tactique, inventaire et état de quête inventoriées.
- [ ] Tous les appels DB des mixins `accounts`, `admin`, `serverless`, `realtime_store`, `browser_solo` et runtimes D1 rapprochés des chemins de jeu.
- [ ] Audit ligne par ligne des tests existants : les noms de tests de la matrice F ne sont toujours pas une preuve de couverture.
- [ ] Matrice action → champs précis mutés → assertions de tests réellement couvrantes établie.
- [ ] Tests de caractérisation déterministes ajoutés, puis exécutés avec preuve CI.

**Conclusion de cette passe :** les modules métier ont désormais une première cartographie utile, mais la phase 0 reste incomplète. Les sous-structures mutées indirectement et les assertions de test doivent encore être vérifiées avant de figer les interfaces de simulation.

## H. Critères de sortie de la phase 0

- [x] Point d'entrée réseau et modes runtime cartographiés.
- [x] Entrée des commandes autoritaires et catalogue des actions inventoriés.
- [x] Tick principal et principales sous-simulations repérés.
- [x] Stockage durable, agrégat d'aventure et reçus identifiés.
- [x] Prédiction actuelle de déplacement décrite.
- [x] Premiers fichiers de tests de référence localisés.
- [ ] Audit champ par champ de chaque module métier terminé.
- [ ] Cartographie exhaustive des appels DB et sources d'aléatoire terminée.
- [ ] Matrice action → mutations de champs → tests réellement couvrants validée.
- [ ] Tests de caractérisation ajoutés et exécutés dans CI.

**État de phase 0 : audit structurel effectué ; audit exhaustif champ par champ et preuves de test encore ouverts.** Ne pas déclarer la phase 0 entièrement terminée tant que les quatre dernières cases de cette section ne sont pas satisfaites.
