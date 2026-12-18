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

### B2.1 Contrat d'entrée exhaustif de `GameService.command()`

La table `allowed` de `service.py` est la source d'autorité. Les paramètres `session_id` et `revision` sont communs aux commandes de session, sauf `create`, `join` et `tutorial). Les exceptions de compatibilité sont listées après le tableau.

| Action | Paramètres propres | Famille de mutation / chemin |
| --- | --- | --- |
| `create` | aucun | session et membre propriétaire |
| `join` | `invite` | session et membre |
| `start`, `leave` | aucun | session, membres, événements |
| `attack` | `target` facultatif | duel |
| `tutorial` | `field_mode` facultatif ; paramètres vides acceptés | création de l'agrégat d'aventure |
| `enter_zone` | aucun | zone et position |
| `explore` | `world_context` facultatif | découverte, terrain, rencontre |
| `strike` | `target`, `encounter` facultatif | combat |
| `rest` | aucun | repos et ressources |
| `recovery` | `mode` | récupération |
| `pace` | `pace`, `encounter` facultatif | vitesse et déplacement |
| `religion` | `operation`, `deity`, `church` | religion et progression |
| `skill` | `skill_name`, `target`, `encounter` facultatif | combat et compétences |
| `coach` | `station`, `destination`, `expected_cost` | diligence et trajet |
| `inn` | `inn`, `operation`, `payment`, `expected_cost`, `encounter` facultatif | chambre, repos et paiement |
| `travel`, `move` | `destination`, `world_context` facultatif | trajet, position et transit |
| `talk` | `npc`, `world_context` facultatif | dialogue, reconnaissance et interactions |
| `story` | `npc`, `choice` | quêtes, choix et mémoire narrative |
| `craft`, `upgrade`, `equip`, `unequip` | `recipe` | artisanat et équipement |
| `endgame_claim` | `challenge` | progression de fin de jeu |
| `buy`, `sell` | `npc`, `item`, `quantity`, `encounter` facultatif | inventaire, monnaie et marchand |
| `bag_upgrade` | `npc`, `unit_price`, `encounter` facultatif | sac et monnaie |
| `bank` | `npc`, `operation`, `item`, `quantity`, `branch`, `unit_price`, `encounter` facultatif | compte bancaire et permissions |
| `lore` | `npc`, `species`, `unit_price`, `encounter` facultatif | bestiaire et monnaie |
| `discard` | `item`, `quantity` | inventaire |
| `trade` | `target_player`, `item`, `quantity`, `gold` | deux agrégats d'aventure et deux révisions |
| `world_help` | `town`, `kind` | monde vivant et ville |
| `world_buy`, `world_sell` | `item`, `quantity`, `unit_price` | stock, monnaie et monde vivant |
| `battle_move`, `walk` | `encounter` facultatif, `x`, `y`, `path` | position et itinéraire de combat |
| `move_axis` | `encounter` facultatif, `x`, `y` | déplacement continu |
| `stop_move` | `encounter` facultatif | arrêt du déplacement |
| `hide` | `encounter` facultatif | état furtif |
| `harvest` | `target`, `encounter` facultatif | ressource et cadavre |
| `control_units` | `units`, `encounter` facultatif | contrôle des unités |
| `unit_skill` | `units`, `skill_name`, `target` | compétences d'unités |
| `unit_order` | `encounter` facultatif, `units`, `order`, `target`, `paths` | ordres, cibles et itinéraires d'unités |
| `leave_battle` | `encounter` facultatif | fin du combat |

Compatibilités explicitement admises par le validateur :

- `encounter` est facultatif pour les actions tactiques : `pace`, `lore`, `bank`, `bag_upgrade`, `buy`, `sell`, `inn`, `walk`, `move_axis`, `battle_move`, `stop_move`, `unit_order`, `strike`, `skill`, `hide`, `harvest`, `control_units`, `unit_skill` et `leave_battle`.
- `position` est accepté en complément pour `move_axis`, `stop_move`, `pace`, `strike`, `skill`, `harvest`, `inn`, `buy`, `sell`, `bag_upgrade`, `bank` et `lore`.
- `position_seq` peut accompagner `position` pour ces mêmes actions ; il sert à rejeter les positions obsolètes.
- `paths` est accepté en complément de `move` et `travel`.
- `world_context` peut être omis pour `move`, `travel`, `explore` et `talk`.
- `unit_price` est facultatif pour `buy` et `sell) ; `bank_permission` est facultatif pour `buy` et `bag_upgrade).
- `attack` accepte aussi le paramètre facultatif `target`.

La correspondance avec les mutations de sous-systèmes et les fichiers de tests est donnée dans B3 et F. Cette matrice décrit le contrat d'entrée ; elle ne prétend pas que chaque variante de chaque commande dispose déjà d'une assertion dédiée.

### B3. Mutations et dépendances métier

| Mutation / famille | Actions API couvertes | Point de mutation repéré | État concerné | Références de tests existantes |
| --- | --- | --- | --- |
| Création / adhésion / démarrage / fin de session | `create`, `join`, `start`, `leave`, `attack` (duel) | `service._execute_create/join/duel` | `sessions`, `members`, `events` | `test/server/test_multiplayer.py` |
| État de l'aventure | `tutorial`, `enter_zone`, `explore` | `service._execute_adventure` écrit `tutorials.data` et incrémente `sessions.revision` | agrégat JSON `tutorials.data` | `test/server/test_multiplayer.py`, tests `test/world/*`, `test/combat/*` |
| Déplacement / itinéraire | `travel`, `move`, `coach`, `pace`, `walk`, `battle_move`, `move_axis`, `stop_move` | `tutorial._execute_travel`, `continue_journey`, `tactics.execute`, `fields.transition` | position, trajet, transit, route et séquence de position | `test/world/test_travel.py`, `test/world/test_travel_checkpoints.py`, `test/e2e/node/verify_motion_client.cjs`, `verify_reconnect_endurance.cjs` |
| Combat / compétences / effets | `attack` (aventure), `strike`, `skill`, `hide`, `leave_battle` | `tutorial._execute_attack`, `tactics.execute`, `tactics.advance`, `tactics.complete_casts`, `bleeding.advance` | personnages, mobs, invocations, cooldowns, effets, rencontre | `test/combat/*`, `test/server/test_multiplayer.py` |
| Contrôle d'unités | `control_units`, `unit_order`, `unit_skill` | `tactics.control` | ordres, positions, routes, cibles et compétences des unités | `test/combat/test_tactics.py`, tests e2e tactiques |
| Récolte / terrain | `harvest`, `enter_zone`, `explore` | `fields.execute`, `fields.advance`, `fields.reveal` | carte de terrain, ressources, cadavres, découverte | `test/world/test_fields.py`, e2e harvest |
| Progression / ressources | `rest`, `recovery`, `religion`, `endgame_claim`, `inn` | `progression.resources`, `progression.health_resources`, `achievements.settle` | XP, niveaux, PV, ressources, succès | tests combat, serveur et progression |
| Inventaire / équipement / artisanat | `craft`, `upgrade`, `equip`, `unequip`, `buy`, `sell`, `bag_upgrade`, `bank`, `lore`, `discard` | `carrying`, `forge`, `banks`, `economy` | inventaire, poids, équipements, recettes, soldes | e2e equipment/economy/banks, tests serveur |
| Quêtes / dialogues | `talk`, `story` | `narrative.interact`, `narrative.combat_messages` | journal, étapes, mémoire PNJ, progression de quête | `test/e2e/browser/verify_narrative.cjs`, `verify_npc_dialogue.cjs` |
| Échange joueur-joueur | `trade` | `service._execute_trade` | inventaires et or de deux joueurs, deux lignes `tutorials`, deux révisions | tests de commerce/économie à vérifier spécifiquement |
| Monde persistant | `world_help`, `world_buy`, `world_sell` | `LivingWorldMixin._advance_world`, `_execute_living_world` | tables/état `world_life`, marchands, caravanes, villes | `test/server/test_living_world_service.py`, `test/world/test_living_world.py` |
| Patrouilles PNJ | tick automatique, sans commande directe | `guard_patrols.attach/commit` autour de `tutorial.advance` | groupes de gardes, positions, combats, échéances | `test/combat/test_guard_patrols.py`, e2e guard patrols |
| Brouillard / visibilité | tick, `enter_zone`, `explore`, `move`, `walk`, `battle_move` | `fields.reveal`, `tactics.vision_cells`, `cartography` | cellules explorées/visibles, cartes connues | e2e atlas, cave, bridge, fog/visibility à inventorier |

### B3.1. Racines d'état mutées par les helpers du tick

La matrice précédente identifie les familles métier, mais ne suffit pas à localiser les sous-agrégats touchés par les helpers. Les racines ci-dessous sont celles directement écrites ou modifiées par les modules du chemin de tick ; les mutations imbriquées sont précisées lorsqu'elles sont portées par un sous-objet.

| Module | Racines d'état mutées | Sous-objets explicitement modifiés |
| --- | --- | --- |
| `tutorial.py` | `rules_version`, `characters`, `mobs`, `skill_ready`, `ready`, `effect_at`, `combat_step`, `position`, `autosave_checkpoint`, `visited`, `step`, `journey`, `field_now`, `transit`, `field_mode`, `fields`, `encounter_number`, `combat_size`, `seen_spawnpoints`, `training`, `rendezvous` | `characters[player]`, `skill_ready[player][skill]`, `effect_at[entity]`, `transit.*`, suppression de `rendezvous` |
| `fields.py` | `field_mode`, `fields`, `position`, `field_map`, `step`, `visited`, `encounter_number`, `training`, `mobs`, `battle`, `hp_regen`, `combat_step`, `linked_companions`, `seen_mobs`, `seen_spawnpoints`, `transit`, `field_return_from`, `field_return_entry`, `spawn_sequence` | `battle.players`, `battle.companions`, `battle.arrivals`, `battle.spawn_manifest`, `battle.initial_mobs`, `battle.awarded`, `hp_regen.*`, `fields[field_map]` |
| `tactics.py` | `ready`, `battle`, `characters`, `control_credit`, `step`, `kills`, `zone_kills`, `fields`, `field_map` | `battle.players`, `battle.corpses`, `battle.*`, `control_credit[owner]`, `zone_kills[zone]`, `characters[player]` |
| `bleeding.py` | `battle` | `battle.enemy_alerted` |
| `guard_patrols.py` | `characters`, `autosave_checkpoint`, `battle`, `effect_at` | `battle.guard_patrol`, `battle.torches`, `characters[player]`, `effect_at[entity]` |
| `forge.py` | `equipment`, `stored_equipment`, `equipment_set_bonuses`, `known_equipment` | `equipment[player][slot]`, `stored_equipment[player][recipe]`, `equipment_set_bonuses[player]`, `known_equipment[player]` | Migration, gestion et reconnaissance des pièces équipées et stockées. |
| `bestiary_notes.py` | `bestiary_notes` | `bestiary_notes[player][species]` | Connaissances de bestiaire personnelles. |
| `cartography.py` | `cartography` | `cartography[player]` | Cartes découvertes par joueur. |
| `content.py` | `custom_quests`, `endgame` | `custom_quests[quest]`, `endgame[contract]` | Progression des quêtes et contrats de fin de jeu. |
| `inns.py` | `inns` | `inns[player]` | État personnel des auberges et repos. |
| `kill_experience.py` | `kill_experience` | `kill_experience[player][species]` | Plafond de récompense de combat par joueur et espèce. |
| `spawn_cycles.py` | `spawn_timers` | `spawn_timers[field][spawnpoint]` | Échéances de réapparition des groupes. |
| `progression.py` | `hp_regen`, `mob`, `resource_at`, `regen_fraction`, `characters` | `hp_regen[entity]`, `regen_fraction[entity][resource]`, `characters[player]` |
| `fatigue.py` | `fatigue`, `autosave_checkpoint`, `ready` | `fatigue[player]`, `ready[player]` |
| `narrative.py` | `narrative_state`, `characters` | `narrative_state[player]`, `characters[player]` |
| `npc_notes.py` | `npc_notes` | `npc_notes[player]` |
| `carrying.py` | `gold`, `bags` | `gold[player]`, `bags[player]` |
| `achievements.py` | `achievements`, `battle`, `characters` | `achievements.*`, `battle.defeated_targets`, `characters[player]` |
| `day_night.py` | `environment` | `environment.*` |
| `world.py` | `visited`, `seen_mobs`, `position` | listes `visited` et `seen_mobs` recalculées ; `position` réaffectée lors d'une transition |
| `living_world.py` | aucune racine de `party` | mutation de l'agrégat monde séparé, géré par `LivingWorldMixin` |

Le contrôle AST du chemin atteignable depuis `tutorial.advance` suit les alias locaux, les sous-chemins imbriqués et les mutations via `append`, `update`, `setdefault` et `pop`. Il résout les fonctions importées, les méthodes appelées via `self`, les classes importées, les instances locales et les objets affectés à des attributs de `self` dans `__init__`. Il propage aussi les chemins d'état à travers les arguments positionnels et nommés, même lorsque les paramètres changent de nom entre fonctions. Il ne résout pas encore les alias construits dynamiquement, les types retournés par des factories, `getattr`, les méthodes affectées dynamiquement, les mutations cachées derrière des appels externes non résolus ni les expansions `*args`/`**kwargs`. Les frontières d'agrégats SQLite et ces cas résiduels restent à vérifier ; aucun statut de clôture n'est déduit de cette table seule.

**Limite de l'inventaire :** le modèle d'aventure est un agrégat JSON stocké dans `tutorials.data`. Le graphe AST couvre maintenant les méthodes et la propagation de chemins entre paramètres pour les formes statiques reconnues, mais il ne constitue pas une preuve exhaustive des appels dynamiques, des retours de factories, des mutations internes d'objets non résolus ni des dépendances SQLite/services. Chaque sous-module métier doit encore être rapproché de ses frontières d'agrégat et de ses effets. Les tests synthétiques prouvent les formes explicitement ciblées, pas toutes les variantes du programme.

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
- [x] Le runtime de simulation par session utilise désormais `SimulationRNG` (SplitMix64 versionné) ; son état est conservé dans l'agrégat d'aventure et dans la signature de checkpoint.
- [~] Le graphe de tick reçoit ce RNG par injection ; l'inventaire exhaustif des éventuelles sources aléatoires indirectes hors de ce chemin reste à confirmer.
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
- [x] Contrat `jeux-rpg-simulation` version 1 ajouté, avec session, révision, horloge de jeu, état complet et portée explicite `backend_only`.
- [x] `RuntimeStore.simulation_snapshot()` expose ce checkpoint interne ; le décodeur refuse les versions inconnues, les sessions différentes et toute portée autre que backend.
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
- [x] Le chemin de simulation par session utilise SimulationRNG SplitMix64 versionné et sérialisé ; random_source injecté reste un point d'injection pour les tests.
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
| `spawn_cycles.py` | `spawn_timers`, `spawn_sequence`, apparitions et échéances de repop | Les IDs combat_id de repop sont dérivés de l'origine du spawner et du compteur persistant spawn_sequence. |
| `guard_patrols.py` | escouades de patrouille dans l'état du monde vivant, rattachement temporaire à `battle`, checkpoints d'aventure | `attach()` avance et copie l'état du monde, pose un bail d'escouade et l'injecte dans le combat ; `commit()` retire la référence temporaire et sauvegarde le monde si son état a changé. Couplage simulation/persistance confirmé. |
| `living_world.py` | état partagé par royaume : file d'événements, villes, raids, caravanes, marchands, patrouilles | `WorldSimulation` travaille sur un état transmis ; `LivingWorld` charge/sauvegarde le JSON dans `meta` et exige une transaction SQLite ouverte pour écrire. Le tirage `roll(seed, identity, upper)` est déterministe par SHA-256, à distinguer du RNG de `GameService`. |
| `living_world_service.py` | état du monde vivant + `tutorials.data` + révision de session + événement | `_execute_living_world()` sauvegarde le monde et l'aventure dans la même transaction, après contrôle de révision et de l'état occupé. C'est une frontière d'atomicité à préserver. |

### I.1 Dépendances transversales confirmées

- **SQLite direct :** le service principal lit/écrit directement la base ; `LivingWorld` utilise `meta` pour l'état du monde ; `LivingWorldMixin` met à jour `tutorials.data`, `sessions.revision` et les événements. Les comptes et la présence ont leurs propres mixins/registries. L'extraction du moteur ne peut donc pas consister à déplacer simplement `tutorial.advance()` sur un client.
- **Transactions :** `GameService._transaction()` ouvre `BEGIN IMMEDIATE` ou un savepoint imbriqué. Le tick sauvegarde l'agrégat d'aventure après comparaison JSON ; `_execute_living_world()` écrit monde + aventure dans le même contexte transactionnel. Le commerce joueur-joueur doit être vérifié séparément sur son chemin dédié.
- **Temps :** `GameClock` calcule le temps de jeu à partir d'une ancre murale puis d'une horloge monotone, avec un ratio configurable. `GameService._now()` applique aussi un plancher persistant `meta.last_game`. À distinguer des horloges murales utilisées pour présence, expiration de sessions et observabilité, ainsi que de `time.monotonic()` utilisé pour limiter les logs.
- **Hasard de simulation :** le chemin autoritaire de session initialise SimulationRNG (SplitMix64 versionné) à partir de l'identifiant de session et persiste son état avec l'agrégat tutorials.data. Les appels de tick/commande utilisent ce flux ; random_source reste un point d'injection pour les tests. L'état n'est réécrit que lorsqu'un tirage a effectivement avancé le générateur. Le test de rejeu et le snapshot vérifient la reprise du flux futur.
- **Identifiants non déterministes dans l'état :** fields.repop() produit désormais les combat_id à partir de l'origine du spawner et du compteur spawn_sequence persisté dans l'agrégat ; les tests comparent les identifiants après copie/reprise d'un checkpoint. banks.authorize() conserve un jeton de permission uuid4 dans party[bank_permissions] : il s'agit d'une autorisation privée backend, jamais d'un identifiant de gameplay. Les snapshots sont backend_only ; ce jeton ne doit jamais être inclus dans un snapshot remis à un pair/client. Les identifiants de requête, de compte et de chat restent générés par des sources cryptographiques côté backend.
- **Aléatoire hors simulation :** le jitter de reconnexion JavaScript et le backoff D1 utilisent du hasard pour répartir les tentatives réseau ; ils ne doivent pas entrer dans le journal de simulation.
- **Monde vivant :** son tirage déterministe par hash est reproductible à partir de `seed` et `identity`, mais le JSON de monde est actuellement stocké via SQLite/D1. Une réplication pair-à-pair nécessite de versionner cet état et son catalogue, pas seulement `tutorials.data`.

### I.2 Portée de cette passe et éléments encore ouverts

- [x] Principaux modules métier parcourus et familles de champs de premier niveau recensées.
- [x] Clés littérales de l'agrégat, structures sérialisées de personnage/mob/unité et racine du monde vivant inventoriées ; les écritures dynamiques indirectes restent explicitement hors de cette extraction.
- [x] Frontières de persistance du service, comptes, monde vivant, runtimes D1, solo et capture de checkpoints cartographiées.
- [x] Sources aléatoires de simulation, identifiants non déterministes et horloges métier/infrastructure classés.
- [x] Assertions ciblées lues dans les tests de combat, patrouilles, monde vivant, commerce, inventaire, auberge, narration, mémoire PNJ et runtime.
- [x] Tests de caractérisation ajoutés pour le rejeu, le rollback d'un échange entre deux sauvegardes, l'isolation du carnet PNJ, l'activation par vision, les réactions de confiance explicites, la découverte de factions et les relais de nouvelles.
- [ ] Résultats CI verts sur le SHA courant pour tous les tests ajoutés.
- [ ] Contrat de `RandomSource`, format/version de snapshot et stratégie d'identifiants déterministes documentés avant la phase 1 ; l'adaptateur de production sera implémenté en phase 1.
- [ ] Identifiants de simulation dérivés d'événements/compteurs déterministes ; UUID d'autorisation bancaire maintenu hors snapshot.
- [ ] Matrice exhaustive de chaque commande vers toutes les sous-clés mutées indirectement, y compris les mutations dans les objets de classes et helpers, finalisée.
- [~] Reprise du tick à partir d'un snapshot testée avec horloge contrôlée, RNG restauré et comparaison après un tick ; la caractérisation complète du couplage guard_patrols.attach/commit et de tous les effets de persistance reste à étendre.
- [ ] Mesure de taille des snapshots et coût CPU/mémoire sur des sessions représentatives (1, 4, 16 et 40 joueurs) réalisée.
- [ ] Tests d'élection, changement d'hôte et réconciliation des actions non confirmées : **phase 4/5**, hors critères de sortie de la phase 0.

**Conclusion :** la cartographie statique de la première passe est substantiellement complétée et les lacunes connues sont explicitement nommées. La phase 0 reste ouverte jusqu'à la CI verte, la matrice exhaustive, la mesure des snapshots, la caractérisation du tick de service et la documentation des contrats déterministes. Les tests de reprise d'hôte et de failover relèvent des phases 4/5.

## J. Inventaire de l'état sérialisé — passe statique détaillée

**Base de code :** `7da66370ae9d0211c014efb072a8bd1f8c81bf3d`.  
**Méthode :** relevé des accès et écritures à clés littérales dans les modules métier parcourus. Cette extraction couvre les clés explicites, pas les clés construites dynamiquement ni les mutations effectuées à l'intérieur des objets Python avant leur réécriture.

### J.1 Agrégat d'aventure

Les champs de premier niveau relevés dans les modules parcourus se regroupent ainsi :

| Domaine | Champs de l'agrégat |
| --- | --- |
| Personnages et progression | `characters`, `kills`, `kill_experience`, `achievements`, `training`, `linked_companions`, `fatigue`, `hp_regen`, `regen_fraction`, `resource_at` |
| Combat et tactique | `battle`, `mobs`, `mob`, `ready`, `skill_ready`, `effect_at`, `combat_size`, `combat_step`, `control_credit`, `encounter_number` |
| Inventaire et économie | `inventory`, `gold`, `equipment`, `equipment_set_bonuses`, `stored_equipment`, `bags`, `known_equipment`, `bank_accounts`, `bank_permissions`, `_merchant_ledger` |
| Monde et déplacement | `position`, `step`, `visited`, `journey`, `transit`, `field_map`, `field_mode`, `field_now`, `field_return_entry`, `field_return_from`, `fields`, `spawn_timers`, `seen_mobs`, `seen_spawnpoints` |
| Narration et connaissance | `quest`, `custom_quests`, `narrative_state`, `npc_notes`, `social_memory`, `bestiary_notes`, `cartography`, `religion` (dans les personnages) |
| Services et sauvegarde | `inns`, `autosave_checkpoint`, `rules_version`, `zone_kills`, `rendezvous` |

La liste décrit les champs repérés dans les modules et l'initialisation de l'aventure ; elle ne prétend pas qu'ils sont tous mutés à chaque commande. Les données de quête, d'inventaire, de personnage et de combat sont imbriquées dans cet agrégat JSON stocké dans `tutorials.data`.

### J.2 Structures imbriquées à préserver

| Structure | Champs sérialisés observés | Risque de migration |
| --- | --- | --- |
| Personnage (`tutorial.pack`) | `religion` optionnelle, `class_name`, `id`, `name`, `level`, `exp`, `stats` (max/current), `energies` (type/max/current/regen), `cooldowns`, `effects` (group/type/name/value/duration/stat), `invocations` récursives | Les invocations sont des personnages sérialisés imbriqués ; préserver les types d'énergie, effets et cooldowns. |
| Mob | `combat_id`, `mob_id`, `name`, `stats`, `position`, `home`, `rank`, `next_attack`, `next_move`, `next_call`, `calling_until`, `windup_until`, `stunned_until`, `search_until`, `effects`, `bleeding`, `ability_cast`, `energies`, `energy_at`, `target`, `state`, `intent`, `patrol_route`, `patrol_index`, `allies`, `known_dead`, `provoked`, `alerted` | L'identité et l'origine du spawn doivent survivre au snapshot ; un identifiant UUID régénéré casse l'égalité d'état. |
| Unité tactique / invocation | `position`, `route`, `order`, `owner`, `hidden`, `casting`, `next_move`, `next_attack`, `control_at`, `motion_at`, `motion_until`, `motion_axis`, `position_budget`, `position_budget_at`, `position_sequence`, `attack_slow_until`, `agent_waypoint`, `energies`, `hp` | Les commandes et la prédiction de mouvement dépendent des échéances et de la séquence de position. |
| Carnet PNJ personnel | `npc_notes[player].people`, `adventurers`, `bards` et `news` ; rencontres, lieux observés, affiliations connues et nouvelles publiques reçues | Donnée privée par joueur ; ne pas la fusionner dans une connaissance commune du groupe. |
| Mémoire sociale | `social_memory[player][npc]` avec `met`, `services` et `trusted` | Reconnaissance, services et confiance explicitement accordée par une quête ; aucun score numérique implicite. |
| Monde vivant | `version`, `catalog`, `realm`, `seed`, `origin`, `time`, `processed`, `queue`, `towns`, `patrols`, `merchant`, `reporters`, `news`, `news_cargo`, `events` | Agrégat partagé distinct de l'aventure ; ses relais publics, son catalogue et sa version doivent accompagner les snapshots. |

**Limite restante :** les structures imbriquées sont relevées à partir des sérialisations explicites et des clés littérales. Les sous-champs écrits par mutation dynamique, helpers d'inventaire, objets de classes ou contenu généré ne sont pas déclarés exhaustifs.

## K. Frontières de persistance et de base de données

| Fichier / composant | Rôle observé | Conséquence pour la migration |
| --- | --- | --- |
| `service.py` | SQLite autoritaire, commandes, sessions, événements, reçus, comptes, transactions `BEGIN IMMEDIATE` / savepoints | Extraire les règles de simulation sans déplacer comptes, reçus et autorisations vers l'hôte joueur. |
| `accounts.py`, mixins sociaux | Comptes, sessions de compte, équipes, guildes, amitiés et présence persistante | Données d'identité et sociales serveur ; ne pas répliquer les secrets de connexion. |
| `admin.py` | Audit et opérations administratives | Hors simulation P2P ; rester côté backend. |
| `realtime_store.py` | SQLite mémoire, capture des changements, signatures de progression, reçus et lots de persistance | Adapter les signatures de checkpoint aux nouveaux champs ; ne pas confondre snapshot UI et snapshot moteur. |
| `serverless.py`, `d1_runtime.py`, `d1_client.py` | Rechargement de l'état, exécution locale en mémoire et commit atomique dans D1 | Backend de coordination/persistance ; à conserver pendant la migration progressive. |
| `living_world.py`, `living_world_service.py` | État partagé sous `meta.world_life:<realm>`, écrit dans la même transaction que l'aventure et sa révision | Le monde vivant est un second agrégat ; conserver atomicité et fencing. |
| `browser_solo.py`, `solo_export.py` | SQLite local navigateur et transfert contrôlé online → solo | Réutilisable pour les tests de sérialisation, mais non équivalent au runtime online. |
| `schema.py`, migrations SQL | Version de schéma et tables requises | Le snapshot P2P doit avoir sa propre version de format, distincte du schéma SQL. |
| `observability.py` | Lectures de métriques / diagnostic | Ne pas inclure les données de diagnostic dans le snapshot de simulation. |

Les tables SQL structurantes relevées dans `schema.REQUIRED_TABLES` couvrent notamment comptes, sessions de compte, personnages de compte, équipes, guildes, présence, chat, méta, joueurs, sessions de jeu, membres, événements, reçus, expiration des reçus, aventures, statut de compte, audit administratif, limites de requêtes et flux de chat. `schema_version` est gérée séparément.

Les helpers de présence en mémoire, la file de commandes et le ticker coordonnent l'exécution mais ne constituent pas des agrégats de jeu à répliquer.

## L. Horloges, échéances et unités

Le moteur utilise une horloge de jeu issue de `GameClock`, avec ancre murale et progression monotone. `GameService._now()` applique aussi le plancher persistant `meta.last_game`. Les échéances métier sont généralement exprimées dans cette horloge de jeu ; la conversion vers les secondes réelles passe par `progression.RATIO`. Les durées de présence, délais réseau, backoff et temporisations d'observabilité utilisent au contraire des horloges murales ou monotones.

| Sous-système | Champs temporels observés |
| --- | --- |
| Ressources / personnages | `ready`, `skill_ready`, `effect_at`, `resource_at`, `cooldowns`, `effects.duration` |
| Combat / mobs | `next_move`, `next_attack`, `next_call`, `calling_until`, `windup_until`, `stunned_until`, `search_until`, `ability_cast.ends_at`, `energy_at` |
| Unités tactiques | `control_at`, `motion_at`, `motion_until`, `position_budget_at`, `attack_slow_until`, `casting.ends_at` |
| Trajets / repos | `started_at`, `ready_at`, `remaining`, `paused_at`, `next_encounter`, `pace_ready_at`, `inn_until` |
| Spawns / patrouilles | `spawn_timers.next_at`, `lease_until`, `next_step`, `next_heal`, `fallback_at` |
| Monde vivant | `queue.at`, `starts_at`, `ends_at`, `arrives_at`, `since`, `origin`, `time` |
| Infrastructure | `presence.seen`, expiration de session, limite de chat, échéance de sauvegarde et temporisation monotone des workers |

**Règle d'extraction :** ne jamais mélanger une échéance en temps de jeu avec un timestamp mural. Les tests de migration doivent reprendre juste avant et à l'échéance, après pause/reprise et après restauration d'un snapshot.

## M. Tests de caractérisation ajoutés

Les tests suivants ont été ajoutés sur cette branche. Ils sont des tests de caractérisation ciblés ; ils ne prouvent pas à eux seuls la migration P2P complète.

- `test/combat/test_simulation_replay.py` : deux exécutions depuis le même état avec le même RNG donnent le même état ; une sauvegarde JSON et la restauration de l'état de `random.Random` reproduisent les ticks suivants.
- `test/economy/test_economy.py::test_trade_rolls_back_both_saves_when_target_persistence_fails` : une erreur SQLite provoquée sur la seconde sauvegarde doit annuler les deux agrégats et leurs révisions.
- `test/story/test_npc_notebook.py::test_private_npc_notebook_is_not_in_shared_tutorial_view` : le carnet personnel n'est pas renvoyé dans la vue partagée brute.
- `test/server/test_realtime.py::test_progress_signature_tracks_personal_npc_notebook_changes` : une modification du carnet est prise en compte par la signature de checkpoint.

Le test de rejeu utilise un `random.Random` à état restaurable dans le test. Le runtime de production utilise encore `secrets.SystemRandom().random` par défaut : il ne dispose donc pas encore d'un contrat de snapshot RNG. La CI doit confirmer les tests sur le SHA courant avant de les considérer validés.

## N. Correctifs de confidentialité / checkpoint apportés

- `tutorial.view()` exclut désormais `npc_notes`, qui était une partition par joueur non exclue de la projection partagée. Un test empêche sa réapparition dans cette vue.
- `realtime_store.progress_signature()` inclut désormais `npc_notes`, afin qu'une évolution de ce champ soit détectée par la capture et la persistance des checkpoints.
- `tutorial.advance()` alimente le carnet après la révélation de vision ; `tutorial.view()` expose une projection personnelle et la biographie l'affiche.
- Les quêtes avec `trust: true` enregistrent une confiance qualitative par PNJ et joueur ; les salutations suivantes en tiennent compte.
- Les affiliations découvertes alimentent les relations de factions dirigées sans révéler les affiliations inconnues.
- Le monde vivant transporte les nouvelles publiques par caravane et aventurier ; les bardes les racontent périodiquement. Les audiences privées restent exclues.
- Aucun protocole P2P, transport WebRTC, TURN, élection d'hôte ou failover n'a été ajouté.


## H. Critères de sortie de la phase 0

- [x] Point d'entrée réseau et modes runtime cartographiés.
- [x] Entrée des commandes autoritaires et catalogue des actions inventoriés.
- [x] Tick principal et principales sous-simulations repérés.
- [x] Stockage durable, agrégat d'aventure et reçus identifiés.
- [x] Prédiction actuelle de déplacement décrite.
- [x] Premiers fichiers de tests de référence localisés.
- [x] Première cartographie statique des clés, horloges, RNG et accès DB réalisée.
- [x] Tests de caractérisation ciblés ajoutés.
- [x] CI complète de la PR verte sur le SHA `32e10c14ec8782cbba9ff52664759ef4610be6ec` : Python 3.11/3.12/3.13, Builder, UI, D1 Worker, lint, installation, client Windows et performance.
- [x] Matrice B2.1 de toutes les actions et paramètres API comparée à `GameService.command()`, reliée aux familles de mutation B3 ; les variantes et assertions encore absentes sont listées dans F1.
- [x] RNG SplitMix64 de production versionné/restaurable et snapshot `jeux-rpg-simulation` v1 `backend_only` testés, y compris version inconnue, session incorrecte, horloge, RNG et rollback atomique.
- [x] Identifiants de repop basés sur `origin + spawn_sequence` persistant, avec test de reprise.
- [x] Mesures CPU/mémoire, tick p50/p95, taille/encodage/décodage, restauration en SQLite mémoire et persistance SQLite locale pour 1, 4, 16 et 40 joueurs ; résultats détaillés dans O.5 et l'artifact Performance.
- [x] Isolation du carnet et des nouvelles via HTTP, WebSocket RPC, bundle différentiel et RuntimeStore restauré à deux joueurs ; relais public/privé/équipe testé par aventurier, caravane et barde, provenance `observed` conservée.
- [x] Tick complet de patrouille caractérisé avec horloge contrôlée et restauration de checkpoint, incluant `guard_patrols.attach/commit`.

**État de phase 0 : clôturée comme audit de préparation et caractérisation du runtime actuel.** La matrice des commandes, les familles d'agrégats, les contrats déterministes, le snapshot backend-only, les mesures multi-tailles et les frontières de confidentialité disposent maintenant de preuves ciblées et d'une CI verte sur le SHA indiqué. La cartographie de sous-clés mutées indirectement par chaque helper et les mesures de latence d'un backend distant restent des portes d'entrée de la phase 1 avant extraction ou réplication ; elles ne sont pas présentées comme déjà validées. Aucun transport WebRTC, TURN, hôte joueur, élection ou failover n'est implémenté.


## O. Recontrôle après corrections — 6 décembre 2026

**Révision contrôlée avant ce correctif :** `9a511fdee7dec13dd2cb1ba6c38b70b4d8825e64`  
**Méthode :** lecture du code et des catalogues authored/livrés, puis inspection des runs CI de la PR (`47582541005` et `47582541013`) et de leurs journaux de jobs.

### O.1 Erreurs détectées et corrections poussées

- [x] `WorldSimulation._event()` transmet ses six arguments métier à `_merchant()` ; la signature de la méthode est alignée sur cet appel.
- [x] Les six jalons de confiance sont présents avec `trust: true` dans les deux catalogues : `mira_hunt_1`, `trois_silences`, `prix_outil`, `rusk_temoin`, `ceux_qu_on_garde` et `accord_vivants`.
- [x] La fixture de visibilité du test runtime accepte les arguments nommés utilisés par `lighting.can_see()`.
- [x] L'assertion du carnet emploie la ponctuation réellement rendue par le code.
- [x] `jeuxRPG/maps/content.json` et `projects/authored/content.json` sont identiques pour le catalogue de contenu contrôlé.
- [x] Le test des jalons de confiance ne dépend plus de `content.DATA`, car le `test/conftest.py` global redirige volontairement `RPG_MAPS_FILE` vers `test/fixtures/reference_world`. Il lit explicitement les deux fichiers JSON et conserve l'assertion exacte des six identifiants.

### O.2 État des preuves CI observées

- [x] Journaux des jobs terminés des runs `47582541005` et `47582541013` lus.
- [x] Le run moteur/POC a terminé la suite Python 3.13 avec `2,644 passed, 21 skipped, 1 failed`. L'unique échec était le mauvais catalogue chargé par le test de confiance, pas une absence des six propriétés dans les catalogues authored/livrés.
- [x] Les jobs UI, Builder et D1 Worker ont réussi. Les workflows de lint/syntaxe, installation/lancement, performance moteur et client Windows ont également réussi sur la révision contrôlée.
- [x] Le build Vercel Preview a réussi ; le déploiement a été refusé par la limite quotidienne du plan gratuit (`api-deployments-free-per-day`). Les tests navigateur après déploiement ont donc été ignorés.
- [~] Le test de confiance est corrigé dans la révision suivante ; sa réussite doit être confirmée par la CI de ce nouveau SHA. La validation globale n'est pas verte.
- [ ] Obtenir les résultats complets des suites Python 3.11 et 3.12, annulées sur le run observé, puis confirmer la suite complète sur le nouveau SHA.
- [ ] Refaire les mesures de snapshots et CPU/mémoire pour 1, 4, 16 et 40 joueurs.
- [ ] Terminer la matrice exhaustive commande → sous-clés mutées → assertions réellement exécutées.
- [ ] Définir le contrat de RNG restaurable, le format/version de snapshot et la stratégie d'identifiants déterministes.
- [ ] Caractériser le tick complet avec horloge contrôlée et restauration de checkpoint, incluant `guard_patrols.attach/commit`.
- [ ] Réexécuter le parcours Vercel déployé lorsque le quota de déploiements le permettra.

**Statut phase 0 :** toujours ouverte. Le correctif du test et les jobs déjà réussis ne remplacent ni les mesures, ni les contrats déterministes, ni la matrice exhaustive.



## O.3 Recontrôle CI — SHA final de la PR — 6 décembre 2026

**SHA contrôlé :** `a5a399b5e81e0d2edfcd704f25f7dd97d886a5fb`  
**PR :** [#112](https://github.com/dasbap/jeux_RPG/pull/112) — branche `rpg/p2p-hybrid-audit`  
**Runs :** moteur/POC `47589241056`, performance `47589241029`, Preview `47589241028`, lint `47589241061`, installation `47589241017`, client Windows `47589241027`.

### Résultats finaux

- [x] Tests Python 3.11 : `2,645 passed, 21 skipped`.
- [x] Tests Python 3.13 : `2,645 passed, 21 skipped`.
- [x] Tests Python 3.12 : job terminé avec succès.
- [x] UI, Builder et D1 Worker : jobs terminés avec succès.
- [x] Lint et syntaxe : workflow réussi.
- [x] Installation et lancement : workflow réussi.
- [x] Client Windows : workflow réussi.
- [x] Performance moteur : workflow réussi.
- [x] Vercel Preview et parcours navigateur : workflow réussi sur ce SHA.
- [x] Les six workflows associés au SHA sont terminés avec la conclusion `success`.

### Mesures effectivement disponibles

Le smoke test de charge du workflow performance a utilisé 10 utilisateurs, dont 5 sessions de combat et 5 sessions de ville, pendant 5,3 secondes sur localhost :

- 50 requêtes d'état et 10 déplacements réussis ;
- 0 erreur, taux d'erreur 0 % ;
- latence p50 97,6 ms, p95 216,68 ms, maximum 248,55 ms ;
- traitement serveur p95 205,58 ms ;
- taille moyenne d'une réponse complète 227 498 octets, delta 35 604 octets, réduction 84,3 % ;
- CPU serveur 3,6389 s et RSS mémoire maximal 134 574 080 octets.

Le contrôle de charge respecte son seuil de latence p95 de 500 ms. Le contrôle de chemins indique 1 226 cas identiques et une baisse CPU de 89,5 % par rapport à sa baseline. Ces résultats ne sont pas des mesures P2P : ils caractérisent le runtime serveur actuel et un test court sur une seule machine.

### État restant de la phase 0

- [ ] Mesurer explicitement la taille des snapshots et le coût CPU/mémoire du moteur pour 1, 4, 16 et 40 joueurs dans une même session.
- [ ] Terminer la matrice exhaustive commande → champs mutés → assertions réellement exécutées.
- [ ] Définir et tester un contrat RNG de production restaurable ; le passage de la CI ne prouve pas ce contrat.
- [ ] Définir le format et la version du snapshot de simulation.
- [ ] Remplacer/valider les identifiants non reproductibles, notamment les identifiants de mobs créés au repop.
- [ ] Caractériser le tick complet avec horloge contrôlée et restauration de checkpoint, incluant `guard_patrols.attach/commit`.
- [ ] Définir la politique de réplication des champs privés, des autorisations temporaires et des transactions persistantes.

**Conclusion mise à jour :** la CI de la PR est verte sur le SHA final. La phase 0 reste ouverte, non à cause de la CI, mais parce que les contrats déterministes, la matrice exhaustive, les mesures multi-tailles et le format de snapshot ne sont pas encore démontrés. Aucun protocole P2P n'est implémenté.


## O.4. Vérification intermédiaire — état historique remplacé par O.5

**SHA fonctionnel audité :** bde8d8f0263dc30eeb8f88bc979ea923c259c730.  
**PR :** [#112](https://github.com/dasbap/jeux_RPG/pull/112), conservée ouverte et non fusionnée.

### Correctifs et preuves présents dans le code

- RNG de session : SplitMix64 versionné, état stocké dans l'agrégat et repris par snapshot ; injection de source aléatoire alignée sur le contrat à trois valeurs.
- Horloge : restauration de game_time et des métadonnées epoch_wall, epoch_game, last_game ; rejet d'un snapshot plus ancien que le tick déjà persisté.
- Atomicité : un trigger SQLite provoque une erreur au milieu de la restauration ; le test vérifie que sessions, agrégat et méta-données reviennent à leur état antérieur.
- Identifiants : fields.repop() utilise origin:repop:<spawn_sequence> ; le compteur est persisté et comparé après reprise.
- Confidentialité : HTTP et WebSocket (réponse RPC et bundle différentiel), deux joueurs, nouvelles publiques/privées/équipe, déduplication et reprise du RuntimeStore. Le bundle inclut le carnet déjà filtré par joueur.
- Matrice : le test parse le dictionnaire allowed, tactical_actions et compare les paramètres de chaque commande avec sa ligne B2.1 et les compatibilités.
- Benchmark : 1/4/16/40 joueurs synthétiques ; tick wall/CPU p50/p95, mémoire Python tracée, taille et encode/decode snapshot, transaction de restauration SQLite en mémoire, écriture/lecture d'un fichier SQLite local.

### Statut historique

Cette section reflète l'état intermédiaire avant l'ajout des tests de relais observé/caravane et avant la correction de la fixture RNG. Ses limites et ses statuts sont remplacés par la revalidation O.5 ci-dessous. Les limites qui restent vraies (absence de mesures D1/Turso distantes et inventaire détaillé de sous-clés) sont reprises explicitement dans O.5.


## O.5 Revalidation après correction du test RNG compact — 6 décembre 2026

**SHA code validé :** `32e10c14ec8782cbba9ff52664759ef4610be6ec`  
**PR :** [#112](https://github.com/dasbap/jeux_RPG/pull/112)

### Cause et correction

Le test `test_compact_confirmation_skips_rendering_and_keeps_action_validation` remplaçait `game.random` mais ne renseignait pas `game.random_source`. Depuis l'introduction de `SimulationRNG`, `_session_random()` ne sélectionne le générateur injecté que si `random_source` est défini. Le test utilisait donc le RNG de production et ne garantissait plus la rencontre attendue. La fixture injecte maintenant les deux références ; aucune règle de simulation ni assertion métier n'a été affaiblie.

### Résultats CI sur le SHA

- [x] Python 3.11 : `2,662 passed, 21 skipped`.
- [x] Python 3.12 : `2,662 passed, 21 skipped`, contrôle `quality_budget.py` réussi.
- [x] Python 3.13 : `2,662 passed, 21 skipped`.
- [x] Builder et D1 Worker : succès.
- [x] UI : succès.
- [x] Lint et syntaxe : succès.
- [x] Installation et lancement : succès.
- [x] Client Windows : build et vérification : succès.
- [x] Performance moteur : succès.

### Mesures du benchmark de phase 0

| Joueurs | Sessions | Tick p95 (ms) | Snapshot total (octets) | Restore p95 (ms) | Pic Python tracé (octets) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 3.0585 | 1,839 | 1.5272 | 1,649,258 |
| 4 | 1 | 2.1785 | 4,131 | 2.1909 | 1,321,123 |
| 16 | 4 | 20.0967 | 24,432 | 2.9722 | 2,813,923 |
| 40 | 10 | 51.0855 | 64,196 | 3.1335 | 3,867,897 |

Chaque point utilise 25 ticks et des sessions synthétiques de quatre joueurs maximum. La restauration est mesurée avec une transaction SQLite en mémoire ; la persistance utilise un fichier SQLite local en `synchronous=FULL`. Ces mesures ne couvrent ni D1/Turso distant, ni latence réseau, ni clients P2P.

Le smoke test de charge distinct a utilisé 10 utilisateurs sur localhost pendant 5.14 s : 50 requêtes d'état, 10 déplacements réussis, aucune erreur, latence p95 161.11 ms, traitement serveur p95 146.76 ms, delta moyen 35,665 octets contre 227,651 octets pour l'état complet (réduction 84.3 %), CPU 3.3155 s et RSS maximal 132,399,104 octets.

### Tests de caractérisation confirmés

- `test_guard_patrol_tick_replays_from_checkpoint` restaure deux RuntimeStore depuis le même checkpoint, exécute le tick avec horloge contrôlée et compare l'aventure, le monde vivant et la révision ; le chemin `guard_patrols.attach/commit` est inclus.
- `test_caravan_relay_filters_private_news` vérifie le transport d'un événement public observé, sa provenance, son origine, son transporteur et son heure de réception ; les audiences privée et équipe ne sont pas livrées.
- Les tests de nouvelles couvrent aussi aventurier, barde, déduplication et conservation de la confiance d'une rumeur.
- `test_private_npc_notebook_and_news_stay_scoped_through_http_websocket_and_restore` vérifie deux joueurs, la réponse HTTP, le RPC WebSocket, le bundle différentiel et la restauration du RuntimeStore.

**Limites maintenues :** la cartographie de chaque mutation imbriquée dynamique par helper et le coût d'une persistance distante restent des portes de validation avant extraction/activation. Les tests WebRTC, TURN, élection et failover appartiennent aux phases ultérieures.

## O.6 Réconciliation transversale de l'issue #126 — 11 décembre 2026

**HEAD contrôlé :** `a1923d85881ff45923b16332d919d87086bd8fec`.  
**CI GitHub Actions :** les cinq workflows du commit sont terminés avec succès : Lint et syntaxe, Installation et lancement, Performance du moteur, Client Windows, Tests du moteur et du POC.

Cette section distingue les preuves déjà présentes des travaux transférés vers les issues de phase qui les consommeront. Une case transférée n'est pas déclarée validée.

### Preuves présentes sur le HEAD

| Invariant | Preuve vérifiée | Résultat / limite |
| --- | --- | --- |
| Catalogue des commandes → matrice B2.1/B3 | `test_phase_0_matrix_covers_every_command_and_declared_parameter`, `test_phase_0_mutation_matrix_maps_every_command_to_handler_state_and_tests` | Le catalogue déclaré par `GameService.command()` est comparé aux matrices ; chaque famille documentée possède handler, état et référence de test. |
| Graphe de tick et racines mutées | `test_tick_mutation_inventory_tracks_mutated_aggregate_roots`, `test_reachable_tick_mutations_are_classified_in_b31_matrix`, `test_tick_call_graph_resolves_imported_class_methods_and_parameter_aliases`, `test_tick_mutation_inventory_follows_nested_aliases_and_mutating_methods` | Le graphe suit les fonctions et méthodes statiquement résolues ; les chemins mutés traversent les alias et les paramètres renommés. Les appels dynamiques, factories et effets externes restent hors couverture. |
| Sources RNG et horloges globales | `test_simulation_modules_do_not_import_global_entropy_or_wall_clocks`, `docs/P2P_HYBRID_RNG_INVENTORY.md` | Les modules listés n'importent pas les générateurs/horloges globaux interdits ; l'inventaire couvre les modules listés. La fermeture du graphe d'appels indirects reste à démontrer. |
| Timers et unités | `test_phase_0_timer_inventory_tracks_authoritative_timer_fields`, `docs/P2P_HYBRID_TIMER_INVENTORY.md` | Les champs surveillés existent dans les sources et l'inventaire distingue temps de jeu, temps mural et monotone. Les scénarios exhaustifs de pause/reprise et de bascule restent à tester. |
| Déterminisme du moteur | `test_extracted_engine_matches_the_legacy_tick_and_random_stream`, `test_extracted_engine_replays_a_complete_tick_sequence` | Parité d'un tick legacy/extrait avec RNG contrôlé et répétabilité d'une séquence de ticks. Le rejeu snapshot + journal complet n'est pas démontré ici. |
| Projections UI | `test_state_projection_does_not_persist_view_only_mutations` | Une projection de vue ne persiste ni état privé RNG ni révision. La séparation complète de tous les chemins de préparation de vues du tick reste à auditer. |
| Fluidité du runtime P2P navigateur | `test/e2e/browser/verify_p2p_host_worker_browser.cjs` | Tick + IDBFS p95 observé entre 5 et 8,4 ms et CPU p95 entre 0,8 et 1 ms sur Chromium, Firefox et WebKit. Le test borne tick + synchronisation à 200 ms, CPU à 100 ms, inscription/reprise à 8 s et création de session à 200 ms. Le démarrage à froid reste un coût distinct du tick actif. |
| Atomicité trade | `test_trade_rolls_back_both_saves_when_target_persistence_fails` | Un échec injecté sur la seconde sauvegarde annule les deux agrégats et leurs révisions. Cela ne couvre pas à lui seul banque, récompenses et progression. |

### Transfert des travaux non démontrés

| Travail restant | Issue propriétaire | Condition de sortie |
| --- | --- | --- |
| Graphe transitif depuis `tutorial.advance`, mutations imbriquées via alias et méthodes d'objets, dépendances SQLite/services dans les helpers du tick, séparation exhaustive simulation/projections | [#120 — Runtime hôte](https://github.com/dasbap/jeux_RPG/issues/120) | Inventaire AST reproductible, chemins imbriqués reportés, classification des appels et tests empêchant une dépendance d'infrastructure non déclarée. |
| Sources RNG indirectes restantes, séquences de commandes/événements globales, prédictions et timers d'interface reliés à l'horloge autoritaire | [#121 — Protocole et transport](https://github.com/dasbap/jeux_RPG/issues/121) | Inventaire transitif et contrat de séquence/horloge validés avant le transport. |
| Journal de commandes/événements : rétention, compactage, snapshot + rejeu et hash d'état ; champs privés/secrets exclus ; frontière backend ; transactions banque/récompenses/progression ; reprise combat/mouvement à chaque frontière | [#123 — Réplication et reprise](https://github.com/dasbap/jeux_RPG/issues/123) | Tests de restauration/rejeu et de panne, projection filtrée par joueur, atomicité des opérations sensibles et absence de double mutation. |
| Comparatif Pyodide/Worker et Python local sur scénarios identiques, mesure mémoire du runtime et seuils de budget par nombre d'entités | [#120 — Runtime hôte](https://github.com/dasbap/jeux_RPG/issues/120) | Baseline Python locale : p95 CPU de 61,44 ms/tick pour 40 joueurs. Le test navigateur mesure séparément 5–8,4 ms tick + IDBFS sur deux clients ; ces scénarios ne sont pas encore strictement comparables. La mesure de mémoire Pyodide et la parité sur une fixture identique restent à produire. |

### Conclusion de réconciliation

L'issue #126 a rempli son rôle d'audit transversal : les preuves existantes sont référencées, les limites ne sont pas maquillées en validations, et chaque travail restant a désormais une issue propriétaire dans la feuille de route. Les issues #120, #121 et #123 portent les critères transférés et doivent les valider avant toute activation P2P correspondante. La fermeture de #126 ne signifie ni clôture de la phase 1, ni autorisation de démarrer WebRTC, ni validation des éléments transférés.


## O.7 Isolation des projections UI — 12 décembre 2026

**Changement préparé sur la branche :** la préparation des vues appelle désormais `tutorial.view` sur une copie profonde de l'agrégat. Une projection ne peut donc pas modifier l'objet de simulation fourni par le tick, ni contaminer les projections suivantes par une mutation accidentelle.

**Test ajouté :** `test_projection_preparation_uses_an_isolated_party_copy` vérifie que la fonction de vue reçoit une copie distincte, que sa mutation ne modifie ni le candidat autoritaire ni le JSON persisté, et que la projection produite est bien mise en cache.

**Validation :** le test est ajouté et reste à exécuter dans la CI du nouveau SHA. Cette correction ne prouve pas à elle seule la séparation exhaustive des vues, des mutations métier et des adaptateurs SQLite ; les autres critères de l'issue #120 restent ouverts.


## O.8 Comparaison reproductible Python natif / Pyodide — 13 décembre 2026

- Le scénario `p2p-two-clients-12-ticks-v1` définit les deux clients, la séquence create/join/start/attack, le nombre de ticks, leur cadence et les budgets communs.
- Le benchmark Python natif et le parcours navigateur SharedWorker consomment ce même scénario et exportent chacun leurs échantillons de latence murale, CPU, mémoire Python et révision finale.
- Le workflow performance exécute les deux runtimes sur le même runner, produit les deux rapports et appelle `scripts/compare_p2p_runtimes.py`.
- La comparaison échoue si le scénario, la séquence de commandes, le nombre d'échantillons ou les budgets diffèrent. Elle publie les ratios Pyodide/Python natif et la taille du tas WebAssembly.
- Tests de contrat ajoutés pour le scénario divergent, les échantillons incomplets et le dépassement de budget.
- Le port `PersistencePort` expose maintenant les opérations d'horloge/checkpoint utilisées par le service ; `GameService` accepte une implémentation injectée au lieu de construire obligatoirement l'adaptateur SQLite. Un test exerce le tick via un port instrumenté.

**Validation restante :** exécuter la suite performance enrichie et les cinq workflows sur le HEAD qui contient ces changements. Les chiffres comparatifs ne seront documentés qu'à partir de l'artefact CI réel. Cette évolution ne ferme pas les limites d'analyse statique dynamique ni toutes les frontières de l'agrégat monde vivant.


## O.9 Écriture des événements derrière le port — 13 décembre 2026

- `PersistencePort` expose désormais `append_message_event`, avec allocation de séquence et lecture de révision réalisées dans l'adaptateur.
- `SQLiteSimulationStore` réalise la création et l'ajout de l'événement dans une transaction atomique.
- `GameService._event` ne construit plus de requête SQL pour déterminer la séquence ou la révision ; il délègue au port.
- Le test de service avec port instrumenté vérifie que l'événement de création du tutoriel emprunte bien cette frontière.

**Validation restante :** tests unitaires, shards serveur/performance, navigateur et CI complète sur le nouveau HEAD.


## O.10 Scénario comparatif avec simulation effective — 13 décembre 2026

Le scénario initial create/join/start/attack ne déclenchait pas de progression de l'agrégat tutoriel : `P2PHostRuntime.tick` pouvait mesurer un tick sans transition métier. Ses premières mesures ne sont donc pas retenues.

Le scénario a été remplacé par `p2p-two-clients-field-simulation-12-ticks-v2` :
- deux clients rejoignent le même salon ;
- le propriétaire démarre le tutoriel en mode terrain ;
- les ticks passent par `GameService.tick`, `SimulationEngine` et `SQLiteSimulationStore` ;
- le benchmark vérifie que la révision progresse avant la fermeture puis après restauration ;
- le comparateur rejette tout rapport dans lequel les révisions initiale et finale sont identiques.

Le benchmark Python natif utilise un fichier SQLite durable et redémarre le runtime avant la reprise ; le benchmark navigateur redémarre le SharedWorker avant la reprise. Les deux rapports contiennent la séquence de commandes, le nombre de ticks, les échantillons, les révisions et les mesures mémoire.

**Validation restante :** exécuter les deux parcours et le comparateur sur le nouveau scénario, puis valider les tests et la CI complète sur le SHA final. Les mesures précédentes issues du parcours sans progression ne doivent pas être utilisées.


## O.11 Mesures comparatives du scénario actif — 13 décembre 2026

**Source :** workflow Performance du moteur, run `49048540837`, SHA `7802860205cb271c22b1913340bc678d363804c1`, artefact `performance`. Scénario Chromium, deux clients, tutoriel en mode terrain, 12 ticks à 200 ms, SQLite fichier côté natif et IDBFS côté navigateur.

| Mesure | Python natif | Pyodide / SharedWorker |
|---|---:|---:|
| Inscription / démarrage à froid | 16,27 ms | 5 809,47 ms |
| Création de session | 2,17 ms | 10,42 ms |
| Reprise après redémarrage | 13,02 ms | 6 095,03 ms |
| p95 tick mural + persistance | 97,13 ms | 71,20 ms |
| p95 CPU par tick | 67,72 ms | 65,60 ms |
| Pic mémoire Python tracé | 735 200 octets | 1 018 369 octets |
| Tas WebAssembly | — | 79 233 024 octets |

Ratios Pyodide / natif : p95 mural 0,733 ; p95 CPU 0,969 ; mémoire Python 1,385. Les deux runtimes respectent les budgets mesurés de 200 ms par tick, 100 ms CPU et 256 MiB de mémoire Python. Le tas WebAssembly mesuré est d'environ 75,6 MiB.

**Décision de phase 2 :** retenir Pyodide dans le SharedWorker comme runtime hôte candidat pour le client navigateur. Dans ce scénario actif, ses ticks restent sous la cadence de 200 ms et son CPU p95 est proche du natif ; le surcoût principal est le démarrage/reprise à froid d'environ 5,8–6,1 s. Le runtime serveur reste disponible comme solution de repli. Aucun déploiement ni activation en production n'est autorisé par cette décision.

**Limites :** mesure de performance effectuée sur Chromium et un scénario de deux clients ; elle ne constitue pas un benchmark multi-échelle par nombre d'entités ni un test de charge de production. `navigator.storage.persist()` a renvoyé `false` sur ce runner ; la politique de rétention/quota navigateur doit être traitée avant toute activation réelle.


## O.12 Validation finale du durcissement P2P et benchmark v3 — 16 décembre 2026

**HEAD :** `b436dbcd92a4172b4cf447f18e13641a874c55e2`. **CI :** 30/30 check-runs réussis. Workflow tests moteur/POC : Python 3.11/3.12/3.13, shards serveur/persistance/combat/monde et autres domaines, UI core/persistance/combat/monde/P2P, Builder Windows et vérification. Lint, installation et performance également verts.

- `test_projection_sanitizes_private_fields_at_every_nested_level` vérifie le filtrage des champs privés à tous les niveaux et la non-mutation de la projection source.
- `test_p2p_host_transport_keeps_npc_notebooks_private_between_players` valide l'isolation des notes PNJ de deux joueurs via le protocole JSON de l'hôte.
- Le benchmark v3 utilise le scénario identique `p2p-two-clients-field-simulation-12-manual-ticks-v3` pour Python natif et Pyodide/SharedWorker : deux clients, une session, cinq entités, douze ticks et révisions 4 → 16.
- Artefact `performance`, workflow Performance du moteur, run `49651493543` : p95 CPU/tick 47,35 ms natif et 25,50 ms Pyodide ; p95 mural/tick 48,32 ms natif et 29,80 ms Pyodide ; pics mémoire Python 833 105 et 511 484 octets ; tas WebAssembly 37 748 736 octets.
- Le comparateur confirme `same_scenario: true` et les budgets définis dans le rapport sont respectés. Les horloges CPU sont différentes (`thread_time` contre `process_time`) : les ratios CPU sont indicatifs.
- Le démarrage et la reprise navigateur mesurés (2 036,12 ms et 1 983,24 ms) sont plus lents que le natif (28,27 ms et 16,66 ms), mais restent sous le budget de 8 s.
- Le benchmark synthétique Phase 0 mesure 1/4/16/40 joueurs et 1/4/20/51 entités. Il n'inclut ni clients réseau ni base distante ; il ne valide pas les performances de production ou de D1/Turso.

**Statut :** les contrôles de code et le comparatif de scénario sont validés sur ce SHA. Cela ne clôt pas la Phase 2 : restent notamment l'évaluation de charge à plus grande échelle, les garanties de persistance navigateur (le rapport précédent indiquait `storagePersistenceGranted: false`), la validation de toutes les frontières de reprise et la décision d'architecture documentée pour le déploiement. Aucun transport WebRTC/ICE/DataChannel n'est démarré par cette validation.


## O.13 Validation finale sur le HEAD 70fc3be — 17 décembre 2026

**HEAD contrôlé :** `70fc3be05b2bb13778fa69f25a8bcd51c9cb5931` sur `rpg/p2p-phase2-hardening`. Cette section remplace les états de validation antérieurs des sections O.12 et précédentes pour ce HEAD.

### CI complète

Les cinq workflows Actions sont terminés avec succès sur ce SHA :
- [Lint et syntaxe](https://github.com/dasbap/jeux_RPG/actions/runs/50061376408)
- [Installation et lancement](https://github.com/dasbap/jeux_RPG/actions/runs/50061376414)
- [Client Windows](https://github.com/dasbap/jeux_RPG/actions/runs/50061376661)
- [Tests du moteur et du POC](https://github.com/dasbap/jeux_RPG/actions/runs/50061376290)
- [Performance du moteur](https://github.com/dasbap/jeux_RPG/actions/runs/50061376453)

L'artefact `performance` du run 50061376453 contient les six rapports natif/Pyodide et les trois comparaisons validées.

### Comparaison multi-échelle

Scénarios Chromium avec 2, 4 et 8 clients, soit respectivement 1, 2 et 4 sessions, 5, 10 et 20 entités. Chaque comparaison indique `same_scenario: true`, 12 ticks et une révision 4 → 16.

| Clients | Sessions / entités | p95 CPU/session natif | p95 CPU/session Pyodide | p95 mural Pyodide |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 1 / 5 | 17,75 ms | 24,80 ms | 30,30 ms |
| 4 | 2 / 10 | 11,57 ms | 21,20 ms | 48,40 ms |
| 8 | 4 / 20 | 5,88 ms | 18,85 ms | 80,20 ms |

Les trois cas restent sous le budget de 100 ms CPU par session et par tick, 256 MiB de mémoire Python et 256 MiB de tas WebAssembly. Le tas WebAssembly observé est de 37 748 736 octets. Démarrage et reprise Pyodide restent autour de 2,0 à 2,12 secondes. Les horloges CPU diffèrent (`thread_time` en natif, `process_time` dans Pyodide) : les valeurs CPU vérifient les budgets séparément et ne doivent pas être interprétées comme une comparaison absolue de vitesse.

Le smoke test HTTP de ce run couvre 10 utilisateurs locaux, 50 requêtes d'état et 10 déplacements, sans erreur ; p95 HTTP 169,60 ms pour une cible de 500 ms. Il ne constitue pas un test de charge distribué.

### Contrôles fonctionnels confirmés dans le code et les tests

- Le tick autoritaire est distinct de `prepare_views`; le test de projection vérifie que la vue reçoit une copie et ne modifie ni le candidat autoritaire ni l'état persisté.
- Le test de transport JSON vérifie, pour deux joueurs membres de la même session, que chacun reçoit son propre carnet PNJ et ne reçoit ni les noms ni les secrets de l'autre.
- `tutorial.view` exclut `npc_notes` de la projection et construit `npc_notebook` avec l'identité du joueur courant. Le runtime hôte filtre également récursivement les champs privés des réponses.
- Les snapshots de simulation sont marqués `backend_only` ; ils ne constituent pas un format de snapshot pair.
- Les tests couvrent fermeture des ports/pages, redémarrage du SharedWorker, reprise et rotation de jetons, réutilisation refusée, révocation inter-hôtes, rollback d'inscription/reprise/révocation, échec de synchronisation, quota simulé et restauration après indisponibilité simulée.
- Aucun test n'a été ignoré, désactivé ou rendu non bloquant dans les changements de cette campagne.

### Limites qui restent explicitement ouvertes

Le runner ne prouve pas l'épuisement physique du quota IndexedDB, l'éviction effective, le mode privé, l'effacement des données du site ni Safari natif macOS/iOS. Les erreurs de quota et d'indisponibilité sont injectées ; WebKit CI n'est pas Safari natif. Ces essais exigent des appareils et navigateurs réels.

La matrice de panne réseau multi-phase (partition, double autorité, perte DataChannel/TURN, ancien hôte, réplication et réconciliation) reste suivie dans #125 et les phases 3 à 6. Les scénarios non testés ne sont pas cochés.

**Décision :** les critères techniques de sortie de Phase 2 sont validés sur le HEAD `70fc3be05b2bb13778fa69f25a8bcd51c9cb5931` par le code, les tests ciblés, les benchmarks et les cinq workflows CI. La Phase 2 peut être considérée terminée dans le périmètre du prototype. #125 reste ouverte pour les essais terrain et les scénarios transversaux. Cette validation n'autorise ni merge, ni activation en production, ni déploiement.

## O.14 Atomicité des mutations du runtime hôte P2P — 18 décembre 2026

### Frontière transactionnelle vérifiée

Les commandes du runtime hôte passent par `GameService.command()`, qui ouvre une unité de travail SQLite autour de l'exécution métier, de l'ajout des événements et de l'enregistrement du reçu idempotent. Les adaptateurs de simulation et du monde vivant utilisent des transactions imbriquées via des savepoints ; elles restent incluses dans la transaction de commande.

Les tests ci-dessous injectent une erreur SQLite avec un trigger `BEFORE INSERT ON events`. Pour le déplacement et le combat, le trigger est déclenché après l'appel à `SQLiteSimulationStore.save_state()`. Pour le monde vivant, il intervient après l'écriture du nouvel état de ville et de l'aventure. La transaction extérieure doit alors annuler l'ensemble avant que le runtime réponde.

### Preuves automatisées

| Scénario | Test | Invariants vérifiés |
| --- | --- | --- |
| Déplacement / itinéraire | `test_p2p_movement_failure_rolls_back_state_and_keeps_other_session_independent` | JSON de l'aventure identique après échec, état et révision de session inchangés, aucun événement ni reçu partiel ; une autre session reste intacte et peut encore se déplacer. |
| Combat / dégâts | `test_p2p_combat_failure_rolls_back_damage_events_and_revision` | PV du monstre, aventure, révision, événements et reçu restaurés après l'échec. |
| Mise à jour du monde vivant | `test_p2p_world_update_failure_rolls_back_world_player_and_revision` | État persistant de la ville, or du joueur, aventure, révision, événements et reçu restaurés ensemble. |

Le helper `_assert_p2p_mutation_failure_rolls_back_and_retries` contrôle les lignes SQLite avant/après l'échec. Le runtime renvoie HTTP 503 `host_storage_unavailable`, sans reçu ni événement partiel. Après retrait du trigger, la même commande et le même identifiant de requête réussissent ; son rejeu renvoie le reçu initial sans ajouter de deuxième événement ni de deuxième reçu.

La preuve de reprise est donc une reprise après échec avant commit, suivie d'un rejeu idempotent après commit. Elle ne prétend pas simuler un accusé perdu après un commit physique déjà effectué.

### Limites et distinction des scénarios

- L'injection par trigger vérifie l'atomicité SQLite de la commande et des adaptateurs concernés. Elle ne simule pas une panne physique du disque, une coupure d'alimentation pendant le commit, ni une défaillance matérielle du système de fichiers.
- Les erreurs de `FS.syncfs`, le quota IDBFS/IndexedDB, l'interruption d'accusé et le redémarrage du SharedWorker sont couverts séparément par `test/e2e/node/verify_p2p_host_worker.cjs` et la campagne `docs/P2P_BROWSER_FAILURE_CAMPAIGN.md`. Ces tests injectés ne prouvent pas une saturation physique ou une éviction réelle.
- Les tests ciblent les chemins `move`, `strike` et `world_help`. Ils ne démontrent pas le rollback de chaque action de combat, d'économie, de progression ou de banque.
- Les transactions SQLite locales ne constituent pas une transaction distribuée entre plusieurs bases distantes.
- La réplication pair-à-pair, l'élection d'hôte, le failover et les partitions réseau restent hors de cette Phase 2 et sont suivis dans les issues des phases suivantes.

Aucun code métier ni mode solo n'est modifié par ces tests. Aucun transport WebRTC/DataChannel/TURN, mécanisme d'autorité distribuée ou test spécifique Safari/macOS/iOS n'est ajouté.
