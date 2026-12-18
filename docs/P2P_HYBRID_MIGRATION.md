# Audit et migration vers un multijoueur P2P hybride

**Date de l'audit :** 5 décembre 2026  
**Révision auditée :** `7da66370ae9d0211c014efb072a8bd1f8c81bf3d` (fusion de la PR 111)  
**Branche d'audit :** `rpg/p2p-hybrid-audit`  
**Portée :** lecture statique des points d'entrée réseau, du runtime, de la simulation, de la persistance et des clients. Aucun comportement du jeu n'est modifié par cette PR.

> Ce document décrit ce qui est présent dans le code à la révision indiquée. Les propositions de migration ne sont pas des fonctionnalités déjà implémentées.

## 1. Décision d'architecture proposée

Cible retenue pour la migration :

- P2P hybride avec un joueur hôte élu automatiquement par session.
- Simulation autoritaire exécutée par le runtime du joueur hôte.
- Clients non hôtes : prédiction locale limitée, interpolation et réconciliation sur les états confirmés.
- WebRTC DataChannels pour les échanges directs.
- TURN uniquement comme relais de transport lorsque la connexion directe échoue.
- Signalisation, authentification, présence, élection/fencing et persistance conservées côté backend.
- En cas de disparition de l'hôte : gel temporaire des mutations, élection d'un successeur, reprise depuis un état répliqué et changement d'époque d'autorité.
- Le runtime serveur actuel reste disponible comme mode de compatibilité et de secours pendant la migration.

Deux mécanismes distincts sont requis :

1. **Relais réseau TURN** : transporte les paquets entre pairs. Il n'exécute aucune règle de jeu et ne devient pas l'autorité de la session.
2. **Relais de simulation / reprise d'autorité** : désigne un nouveau processus hôte parmi les joueurs restants. Il doit récupérer l'état et obtenir une nouvelle époque d'autorité. TURN ne réalise pas cette opération.

Cette cible est une architecture de migration, pas une description du fonctionnement actuel.

## 2. État réel du dépôt au SHA audité

### 2.1 Transport actuel

L'application Vercel entre par `app.py`, qui appelle `create_app()` dans `jeuxRPG/multiplayer/realtime.py`.

Le WebSocket `/api/ws` :

- vérifie l'origine et applique des limites de connexions/messages ;
- authentifie le compte par une requête interne ;
- reçoit des messages contenant un chemin `/api/*`, une méthode, des en-têtes et un corps ;
- transmet ces requêtes au coordinateur Python via `coordinator.rpc()` ;
- pousse périodiquement un nouvel état aux clients abonnés.

Le client `jeuxRPG/multiplayer/web/realtime.js` ouvre ce WebSocket, envoie des requêtes API et reçoit les états. Si l'ouverture ou une requête échoue dans les cas prévus, il retombe sur `fetch()`.

**Conclusion :** le WebSocket actuel est un transport navigateur → backend et un canal de diffusion d'état. Ce n'est pas un réseau P2P entre joueurs.

### 2.2 Runtime Vercel en mode D1

Sur Vercel, lorsque `RPG_DATABASE_BACKEND=d1` et qu'aucun mode n'est explicitement remplacé, `runtime_mode()` sélectionne `d1`.

`build_coordinator()` construit alors `D1Coordinator` :

1. verrouille les opérations concurrentes dans l'instance ;
2. lit un snapshot de runtime depuis D1 ;
3. crée un `RuntimeStore` SQLite en mémoire ;
4. avance le tick du moteur ;
5. exécute la requête HTTP/WebSocket dans le moteur Python ;
6. calcule les différences de tables ;
7. valide les changements auprès du Worker D1 ;
8. en cas de conflit de snapshot, relit et réessaie la même opération.

Le mode D1 ne conserve pas un propriétaire de simulation en RAM entre deux requêtes et ne dépend pas d'un tick d'arrière-plan permanent. Chaque opération simulée passe encore par le backend et par la transaction D1.

**Conséquence :** réduire la charge Vercel exige de déplacer le traitement fréquent des commandes et des ticks hors de ce chemin transactionnel. Le simple ajout de WebRTC ne suffit pas si les clients continuent à envoyer chaque commande au backend.

### 2.3 Runtime mono-processus historique

Le `Coordinator` de `realtime.py` possède un `RuntimeStore` en mémoire et exécute un ticker toutes les 200 ms. Il planifie aussi des checkpoints vers le stockage durable.

`SingleCoordinator` réutilise ce modèle pour un processus persistant hors Vercel, avec prise de snapshot D1, heartbeat, fencing du runtime et sauvegarde avant arrêt.

Le point d'entrée `jeuxRPG/multiplayer/host.py` lance ce serveur persistant avec Uvicorn et retarde son arrêt tant que le checkpoint final n'est pas confirmé.

**Attention :** ce `host.py` est le processus serveur persistant d'exploitation. Ce n'est pas un hôte joueur P2P et son fencing D1 n'est pas une élection d'hôte par session.

### 2.4 Simulation et commandes autoritaires

Les responsabilités métier restent principalement dans `jeuxRPG/multiplayer/service.py` et les modules qu'il appelle :

- `GameService.tick()` fait avancer l'horloge/le monde, expire les états et appelle `tutorial.advance()` pour les sessions actives ;
- `GameService.command()` vérifie l'identifiant de requête, l'action, les paramètres, l'identité du joueur, les reçus idempotents et la révision avant d'exécuter la mutation ;
- les actions de déplacement, combat, inventaire, économie, dialogue et monde utilisent ce chemin de validation.

La liste des actions autorisées dans `GameService.command()` est un point d'entrée important pour cartographier les mutations à extraire. La simulation ne se limite pas à un seul fichier : il faut suivre les fonctions appelées par `tutorial.advance()`, les systèmes de monde et les services métier.

### 2.5 Prédiction cliente existante

`jeuxRPG/multiplayer/web/motion_client.js` réalise déjà une prédiction locale pour le déplacement continu en combat :

- interpolation du mouvement entre deux réponses ;
- estimation de l'horloge du monde à partir des snapshots ;
- envoi d'intentions `move_axis` / `stop_move` et de positions séquencées ;
- réconciliation et refus lorsque le serveur juge la position ou la vitesse invalide.

Cette prédiction ne rend pas le client autoritaire : la commande est toujours validée par `GameService`. Elle constitue un précédent utile pour séparer intention locale, rendu prédit et confirmation autoritaire.

### 2.6 Runtime Python dans le navigateur : possibilité existante

Le mode solo charge déjà le moteur Python dans un Web Worker avec Pyodide :

- `browser_solo_assets.py` construit une archive contenant les sources Python/JSON/SQL ;
- `solo_worker.js` initialise l'environnement Python, crée `SoloGame`, traite les opérations et sérialise la base SQLite locale ;
- `browser_solo.py` réutilise `GameService` avec une base SQLite en mémoire.

Cependant, le mode solo est volontairement distinct : certaines actions en ligne (`create`, `join`, `start`, `attack`) sont explicitement refusées, et la persistance solo est locale au navigateur.

**Décision à prendre après prototype :** tester si un runtime Pyodide dédié peut héberger une session multijoueur dans le navigateur, éventuellement dans un Worker, en réutilisant les modules métier. Il faudra vérifier les dépendances Python, le coût de démarrage, le CPU, la mémoire, les contraintes Worker et le pont entre WebRTC et le moteur. Cette voie doit être comparée à un runtime Python installé localement. Un portage TypeScript/WASM complet n'est pas justifié avant cette mesure.

## 3. Écarts entre l'existant et la cible

| Domaine | État observé | Travail requis |
| --- | --- | --- |
| Connexion joueurs | WebSocket client → backend, fallback HTTP | Signalisation et connexions WebRTC entre pairs |
| Simulation | Exécutée dans le runtime Python backend | Runtime hôte joueur, séparé du transport |
| Autorité | Backend valide les mutations | Autorité par session attribuée à un hôte avec epoch |
| Prédiction | Mouvement continu en combat uniquement | Étendre prudemment aux actions compatibles, sans valider localement |
| Élection d'hôte joueur | Absente dans le flux P2P | Candidats, score, quorum/règles de décision, bail et epoch |
| TURN | Aucun chemin WebRTC/TURN identifié dans le code audité | Service TURN et gestion des ICE candidates |
| Réplication entre pairs | Pas de snapshot P2P identifié | Snapshot + journal d'événements validés, répliqués sur plusieurs pairs |
| Reprise après panne hôte | Reconnexion backend et reprise depuis stockage ; pas de transfert P2P | Élection, restauration du dernier état répliqué et réconciliation |
| Persistance | D1 transactionnel pour le mode Vercel | Conserver D1 pour comptes, coordination et checkpoints durables |
| Anti-triche | Validation serveur centralisée | Définir explicitement les limites de confiance d'un hôte joueur |

Aucune implémentation WebRTC, ICE, TURN ou DataChannel n'a été identifiée dans l'arbre de code recherché à cette révision. Cette absence est une observation de l'audit, pas une garantie qu'aucune dépendance externe ne puisse exister dans un environnement de déploiement.

## 4. Contrats à définir avant le développement P2P

### 4.1 Identité et autorité

Chaque session doit porter au minimum :

- `session_id` ;
- `host_player_id` ;
- `epoch` monotone ;
- identifiant de monde et version de schéma ;
- numéro de tick ;
- révision d'état ;
- échéance du bail de l'hôte ;
- identifiant du dernier événement confirmé.

Tous les messages de simulation doivent inclure `session_id`, `epoch`, `tick` et un identifiant de commande/événement. Un pair doit rejeter les messages d'une époque inférieure à celle qu'il a acceptée.

L'epoch d'hôte joueur doit être distinct du `runtime_fence` D1 existant : le premier protège l'autorité d'une session P2P ; le second protège les écritures du runtime de stockage.

Le backend doit être le point de coordination qui accorde ou confirme le nouveau bail/epoch. Une élection purement locale sans fencing centralisé peut créer deux hôtes concurrents après une partition réseau.

### 4.2 Élection

Le choix ne doit pas reposer uniquement sur le ping. Les critères à mesurer sont :

- stabilité et pertes de paquets ;
- latence vers les pairs ;
- débit montant disponible ;
- capacité CPU/mémoire ;
- disponibilité et compatibilité du runtime hôte ;
- capacité à atteindre les pairs via le réseau direct ou TURN.

Les poids et seuils ne sont pas décidés par cet audit. Ils doivent être instrumentés puis calibrés à partir de sessions réelles. Tous les candidats doivent calculer le même classement à partir d'un jeu de mesures identifié et daté.

### 4.3 État répliqué

Le format du snapshot et du journal doit couvrir les données nécessaires à une reprise déterministe :

- monde, zone, météo/horloge et tick ;
- joueurs, positions, états, ressources et inventaires ;
- PNJ, créatures, combats, effets et déplacements en cours ;
- quêtes, dialogues et événements ;
- brouillard de guerre et découverte ;
- économie, stocks, banques et transactions ;
- relations sociales/factions si elles modifient le monde ;
- reçus/idempotence ou identifiants d'événements confirmés ;
- versions de schéma et de contenu.

Les snapshots doivent être versionnés, bornés en taille et validés avant installation. Une réplication vers au moins deux pairs est à évaluer selon la taille de l'état et le nombre de joueurs.

La réplication protège contre la perte accidentelle de l'hôte ; elle ne prouve pas qu'un hôte est honnête. Un hôte joueur peut falsifier son état. Le niveau de protection contre la triche doit donc être défini par système métier, et les opérations sensibles (comptes, paiements, échanges persistants, sanctions) doivent rester vérifiables côté backend.

### 4.4 Prédiction et réconciliation

Le client non hôte peut prédire l'affichage, mais ne doit pas confirmer les mutations. Les intentions non confirmées doivent être identifiées et rejouables uniquement après validation par le nouvel hôte.

Les timers affichés doivent être calculés à partir d'une horloge/tick autoritaire synchronisé et d'un temps de réception local ; une valeur de cooldown ne doit pas rester figée entre deux snapshots. Le serveur/hôte doit confirmer le début et la fin réels de l'action.

## 5. Plan de migration

Chaque phase doit avoir sa propre revue, des tests ciblés et une preuve sur le SHA de la branche. Ne pas combiner extraction du moteur et bascule réseau dans un seul changement massif.

### Phase 0 — Cartographie et caractérisation du runtime (précondition)

- [x] Localiser les routes HTTP/WebSocket principales, l'entrée de commandes et les consommateurs de l'état.
- [x] Comparer automatiquement B2.1 (toutes les actions et leurs paramètres) à `GameService.command()`, relier les commandes aux familles de mutation B3 et répertorier les assertions manquantes dans F1.
- [x] Parcourir les appels de combat, mouvement, monde vivant, PNJ, économie, inventaire, quêtes et visibilité.
- [x] Distinguer l'agrégat d'aventure, le monde partagé, les données privées, la présence et les projections de rendu.
- [x] Inventorier les dépendances runtime déclarées : Python >= 3.11, `python-dotenv`, FastAPI, Uvicorn et WebSockets ; dépendances optionnelles de test, art et charge ; SQLite/Pathlib du standard library, catalogues JSON, migrations SQL, stockage local, modes local/single/D1 et adaptateur D1.
- [x] Identifier les tests de référence, lire les assertions et signaler explicitement les mutations qui n'ont pas encore de test dédié.
- [x] Mesurer CPU/mémoire, ticks, snapshots, encodage/décodage, restauration et persistance locale pour 1, 4, 16 et 40 joueurs.
- [x] Documenter les limites D1/Vercel et le maintien du runtime backend comme compatibilité.
- [x] Ajouter les tests de rejeu RNG, snapshot versionné, rollback transactionnel, identifiants de repop déterministes et tick de patrouille restauré.
- [x] Ajouter les tests de normalisation des connaissances, de confiance, des factions et des nouvelles ; CI confirmée sur le SHA courant.
- [x] Ajouter les tests HTTP/WebSocket de confidentialité à deux joueurs, du bundle différentiel et de la restauration ; couvrir les audiences publique/équipe/privée et les relais d'aventurier, caravane et barde.

**Sortie de phase 0 :** matrice action → handler → famille d'état/tables modifiés → assertions connues → fréquence de tick → criticité de reprise ; contrats RNG et snapshot préparés ; mesures de capacité locale documentées. Les mutations imbriquées dynamiques qui ne peuvent pas être attribuées statiquement à une seule clé restent explicitement listées dans F1/I et constituent un verrou de phase 1 avant l'extraction des règles concernées. Aucun transport P2P n'est requis à cette phase. Les tests d'élection et de failover appartiennent aux phases 4/5.

### Phase 1 — Extraction de la simulation

- [ ] Séparer les règles de simulation des entrées HTTP/WebSocket et de la persistance.
- [ ] Définir les contrats `SimulationState`, `Command`, `Event`, `TickContext`, `RandomSource` et `PersistencePort`.
- [ ] Remplacer le RNG de production non restaurable par une source à état explicite et versionner son format avec le snapshot.
- [ ] Dériver les identifiants qui font partie de l'état de simulation d'événements/compteurs déterministes ; garder les jetons d'autorisation hors snapshot.
- [ ] Garder le runtime D1 existant comme adaptateur de compatibilité.
- [ ] Créer des tests de caractérisation comparant les résultats avant/après extraction.
- [ ] Garantir la reproductibilité des calculs qui doivent être rejoués.

**Critère de sortie :** même commande et même état initial produisent le même résultat métier dans le runtime actuel et dans le moteur extrait, selon les tolérances explicitement définies.

### Phase 2 — Prototype du runtime hôte

- [ ] Construire un prototype Pyodide dédié au multijoueur sans modifier le mode solo.
- [ ] Vérifier les dépendances, les performances, le démarrage et la mémoire.
- [ ] Tester l'exécution dans un Worker et le pont de messages avec le thread navigateur.
- [ ] Comparer avec un runtime Python installé localement.
- [ ] Choisir le runtime sur mesures, pas par hypothèse.

**Critère de sortie :** une session de test exécute des ticks et valide des commandes depuis le runtime hôte candidat sans appel de simulation à Vercel.

### Phase 3 — Protocole et WebRTC

- [x] Définir les schémas de messages versionnés et leur validation.
- [x] Ajouter la signalisation via le backend existant, avec file persistante SQLite/D1, TTL et lecture à usage unique.
- [x] Établir deux DataChannels entre deux navigateurs (canal fiable/ordonné et canal transitoire/non ordonné).
- [x] Ajouter la configuration ICE et un TURN de test ; le parcours CI force aussi le relais.
- [x] Mesurer latence, pertes, débit, reconnexion et coût du relais de façon reproductible dans le parcours CI Chromium + coturn.
- [x] Garder le transport actuel disponible comme fallback.

**Critère de transport :** le test navigateur CI établit une connexion directe puis une connexion forcée via TURN. Les DataChannels échangent les données entre pairs ; le backend ne transporte que les offres, réponses et candidats ICE. Les mesures réseau détaillées et la validation d'un Worker D1 réellement déployé restent ouvertes.

#### Avancement du 17 décembre 2026 — PR #159

La PR [#159](https://github.com/dasbap/jeux_RPG/pull/159) ajoute la migration `0005_p2p_signals.sql`. La table de signalisation est incluse dans les snapshots et transactions runtime, et le handler serverless utilise le stockage SQLite/D1 plutôt qu'un broker mémoire recréé à chaque requête. Le Worker D1 expose la table dans ses snapshots et exige le schéma version 5. Aucun déploiement ni migration distante n'a été exécuté.

Tests ajoutés : validation des enveloppes incompatibles, signalisation HTTP authentifiée et réservée aux membres, consommation unique, reprise après restauration d'un snapshot RuntimeStore, prise en compte de la table dans le test local du Worker D1, et séquences de canal restaurées après reconnexion via `getSequenceState()` (état conservé par l'appelant).

Mesures d'un passage CI local Chromium + coturn (50 messages fiables et 50 transitoires par scénario) :

| Mesure | Direct | TURN forcé |
| --- | ---: | ---: |
| RTT aller-retour | 5 ms | 4 ms |
| Débit fiable observé | 2 941 msg/s | 10 000 msg/s |
| Pertes transitoires observées | 0 / 50 | 0 / 50 |
| Reconnexion | 1 025 ms | 1 092 ms |
| Type du pair sélectionné | host | relay |
| Octets envoyés/reçus après reconnexion | 1 568 / 1 738 | 1 326 / 1 277 |

Ces chiffres sont des mesures de boucle locale CI sur un échantillon court, pas des objectifs de production ni une comparaison de débit sur Internet. Le JSON complet est archivé dans l'artefact Performance (`p2p-transport-metrics.json`). Le parcours navigateur direct + TURN a réussi ; le workflow complet est relancé après correction d'un défaut du broker mémoire révélé par le smoke test HTTP.

La Phase 3 n'est pas clôturée : il reste à vérifier le parcours contre un Worker D1 réellement déployé après migration contrôlée de la base, et à terminer les compléments RNG, timers autoritaires et prédictions clientes de l'issue #121.

### Phase 4 — Élection et fencing

- [ ] Définir les critères de capacité et leur mesure.
- [ ] Définir les règles de quorum, de départage et de timeout.
- [ ] Faire délivrer par le backend un bail et un epoch monotone.
- [ ] Rejeter les messages d'un ancien epoch dans tous les clients.
- [ ] Tester partition réseau, retour d'ancien hôte et deux élections simultanées.

**Critère de sortie :** une seule autorité acceptée par session, y compris après reconnexion et partition.

### Phase 5 — Réplication et reprise

- [ ] Définir le format et la version des snapshots.
- [ ] Ajouter un journal d'événements validés et idempotents.
- [ ] Répliquer les snapshots vers plusieurs pairs.
- [ ] Élire un nouvel hôte après perte du bail.
- [ ] Restaurer snapshot + événements confirmés et réconcilier les intentions en attente.
- [ ] Conserver un checkpoint durable backend à une fréquence mesurée.

**Critère de sortie :** la session reprend après fermeture brutale de l'hôte sans dupliquer les mutations confirmées ni accepter celles d'un ancien epoch.

### Phase 6 — Bascule progressive

- [ ] Activer le P2P uniquement pour des sessions de test opt-in.
- [ ] Comparer les coûts Vercel/D1/TURN et les performances par session.
- [ ] Ajouter métriques et traces sans exposer de secrets ni données personnelles.
- [ ] Prévoir un retour au runtime serveur sans perte ou duplication.
- [ ] Étendre progressivement après validation des critères de qualité.

**Critère de sortie :** les mesures démontrent une baisse de charge backend sans dégradation de la cohérence, de la reprise ou de l'expérience utilisateur.

## 6. Tests de panne et de cohérence obligatoires

- [ ] Hôte perdu pendant un déplacement continu.
- [ ] Hôte perdu pendant un combat, une compétence ou un cooldown.
- [ ] Hôte perdu pendant une transaction d'inventaire ou d'économie.
- [ ] Hôte perdu pendant un tick de PNJ ou de monde.
- [ ] Deux pairs revendiquent simultanément l'autorité.
- [ ] Ancien hôte revient avec des messages et snapshots périmés.
- [ ] Partition réseau où les deux groupes continuent à recevoir certains pairs.
- [ ] Perte de DataChannel direct avec bascule TURN.
- [ ] TURN indisponible et reconnexion différée.
- [ ] Snapshot incomplet, corrompu, trop ancien ou d'une version incompatible.
- [ ] Journal avec doublons, trous, ordre différent ou événement non confirmé.
- [ ] Hôte lent, onglet masqué, suspension navigateur ou fermeture du Worker.
- [ ] Commande rejouée après timeout et accusé de réception perdu.
- [ ] Client malveillant envoyant une position, un inventaire ou un résultat incohérent.
- [ ] Retour temporaire au runtime serveur et réconciliation des révisions.

## 7. Risques et décisions encore ouvertes

| Sujet | Risque | Décision nécessaire |
| --- | --- | --- |
| Runtime hôte | Pyodide solo n'est pas encore un runtime multijoueur | Prototype comparatif Pyodide / Python local |
| Autorité client | L'hôte joueur peut tricher ou se déconnecter volontairement | Définir les opérations vérifiées backend et le niveau anti-triche |
| Split-brain | Deux hôtes peuvent simuler deux branches d'état | Bail, epoch central et règles de quorum |
| Reprise | Snapshot incomplet ou trop ancien | Réplication multi-pairs, journal et checkpoint durable |
| Réseau | NAT, pare-feu, TURN et coûts de relais | Mesures sur plusieurs réseaux et régions |
| Déterminisme | Ordre des événements, horloge et aléatoire | RNG contrôlé, séquence de commandes et tests de rejeu |
| Données persistantes | Une session P2P peut tenter d'écrire un état falsifié | Validation backend des mutations persistantes sensibles |
| Performance | Simulation hôte consomme CPU, mémoire et batterie du joueur | Budgets mesurés et critères d'éligibilité |

## 8. Périmètre de la PR d'audit initiale

La PR d'audit initiale apportait :

- un audit de l'architecture réelle au SHA indiqué ;
- la distinction entre WebSocket actuel, WebRTC P2P, TURN et migration d'autorité ;
- une cible technique, des phases de migration et deux checklists d'audit ;
- un filtrage du carnet PNJ personnel dans la vue partagée ;
- l'inclusion du carnet PNJ dans la signature de checkpoint ;
- des tests de caractérisation du rejeu, du rollback du trade et de la confidentialité.

Cette description concerne uniquement la PR d'audit initiale. Les travaux de transport de la Phase 3 sont suivis séparément dans la PR #159 ; ils ne changent pas l'autorité de simulation et n'activent ni élection d'hôte, ni réplication des commandes métier, ni failover.

## 9. Sources du dépôt examinées

- `app.py` — entrée de l'application FastAPI.
- `jeuxRPG/multiplayer/realtime.py` — WebSocket, coordinateur, ticker, routage HTTP.
- `jeuxRPG/multiplayer/runtime_configuration.py` — sélection du mode d'exécution.
- `jeuxRPG/multiplayer/d1_runtime.py` — transactions stateless D1.
- `jeuxRPG/multiplayer/single_runtime.py` — runtime persistant mono-processus et fencing.
- `jeuxRPG/multiplayer/realtime_store.py` — SQLite en mémoire, snapshots et capture des changements.
- `jeuxRPG/multiplayer/service.py` — commandes et tick métier.
- `jeuxRPG/multiplayer/command_queue.py` — sérialisation des commandes du serveur local.
- `jeuxRPG/multiplayer/web/realtime.js` — client WebSocket et fallback HTTP.
- `jeuxRPG/multiplayer/p2p_signaling.py` — validation et stockage de la signalisation.
- `jeuxRPG/multiplayer/web/p2p_transport.js` — enveloppes et DataChannels WebRTC.
- `jeuxRPG/multiplayer/migrations/0005_p2p_signals.sql` — file de signalisation persistante.
- `cloudflare/d1-worker.mjs` — snapshots et transactions D1 incluant la signalisation.
- `jeuxRPG/multiplayer/web/motion_client.js` — prédiction et réconciliation du déplacement.
- `jeuxRPG/multiplayer/browser_solo.py`, `browser_solo_assets.py`, `web/solo_worker.js` — moteur Python/Pyodide du mode solo.
- `jeuxRPG/multiplayer/host.py` — entrée du serveur persistant hors Vercel.
- `docs/ARCHITECTURE.md` et `docs/realtime.md` — documentation d'exploitation actuelle.


## 10. Résultats de l'audit structurel (phase 0)

L'inventaire détaillé et la checklist vérifiable sont maintenus séparément dans [P2P_HYBRID_AUDIT_CHECKLIST.md](P2P_HYBRID_AUDIT_CHECKLIST.md).

### Chaîne d'autorité constatée

`/api/ws` ou HTTP → `Coordinator.rpc()` / `D1Coordinator.rpc()` → `RuntimeStore.request()` → application WSGI/FastAPI → `GameService.command()` → `GameService._execute()` → handler métier.

Pour le runtime persistant, `Coordinator.ticker()` appelle `RuntimeStore.tick()` toutes les 200 ms. Pour D1, le tick est appelé dans chaque transaction avant le traitement de la requête ; il n'existe pas de ticker permanent propre à l'instance serverless.

### Catalogue des mutations

Le catalogue réel de `GameService.command()` comporte les familles suivantes :

- sessions/duel : `create`, `join`, `start`, `attack`, `leave` ;
- aventure : `tutorial`, `enter_zone`, `explore`, `travel`, `move`, `talk`, `story` ;
- combat : `strike`, `skill`, `walk`, `battle_move`, `move_axis`, `stop_move`, `hide`, `harvest`, `leave_battle` ;
- unités tactiques : `control_units`, `unit_order`, `unit_skill` ;
- repos/progression : `rest`, `recovery`, `pace`, `religion`, `endgame_claim` ;
- artisanat/inventaire : `craft`, `upgrade`, `equip`, `unequip`, `discard` ;
- économie : `buy`, `sell`, `bag_upgrade`, `bank`, `trade` ;
- services et monde vivant : `inn`, `lore`, `coach`, `world_help`, `world_buy`, `world_sell`.

Les validations de paramètres et les variantes facultatives sont détaillées dans la checklist. Toute évolution du protocole devra rester alignée sur cette liste source.

### Tick et état

Le tick métier appelle `GameService._advance_world()`, `_expire()`, puis pour chaque aventure active `guard_patrols.attach()`, `tutorial.advance()` et `guard_patrols.commit()`. Le sous-tick aventure avance notamment les ressources, terrains, casts, saignements, tactiques, effets, trajets et rendez-vous. La préparation des vues par joueur peut également être faite par le tick ; elle doit être isolée de la simulation autoritaire lors de l'extraction.

L'état principal de l'aventure est stocké sous forme d'agrégat JSON dans `tutorials.data`. Les sessions, membres, événements et reçus sont des tables distinctes. Les comptes, authentifications, données sociales et audit ont des chemins persistants propres. Les bundles de `state_bundles.py` sont des vues différentielles pour l'interface et ne constituent pas un snapshot complet du moteur.

### Risques qui bloquent une extraction naïve

1. `GameService` dépend directement de SQLite, de l'horloge, d'une source aléatoire, de la présence et des paramètres runtime.
2. Le chemin de simulation par session utilise désormais SimulationRNG SplitMix64 versionné et restaurable ; random_source reste un point d'injection. Les identifiants de requête/chat restent hors simulation.
3. `guard_patrols.attach/commit` et le monde vivant couplent le tick à la persistance.
4. `trade` peut modifier deux agrégats d'aventure et deux révisions : son atomicité doit être préservée.
5. Les comptes, transactions persistantes et données sociales privées ne doivent pas être confiés à l'hôte joueur.
6. La prédiction cliente vérifiée concerne principalement le déplacement continu en combat ; elle ne rend pas les clients autoritaires.
7. `banks.authorize()` place un jeton `uuid.uuid4()` dans `party["bank_permissions"]` : un snapshot pair-à-pair ne doit pas exposer cette autorisation réutilisable ; la validation doit rester backend ou utiliser un mécanisme opaque non répliqué.
8. Les identifiants de repop sont désormais dérivés de l'origine du spawner et du compteur persistant spawn_sequence, avec test de reprise. Le jeton bancaire UUID reste une autorisation privée backend et ne doit pas être répliqué à un pair.
9. Le monde vivant utilise un tirage déterministe dérivé de SHA-256 (`seed`, `identity`), mais son état reste sauvegardé dans SQLite/D1 via `meta` ; il constitue un second agrégat à versionner et répliquer.

### Statut de la phase 0

L'audit structurel est réalisé : routes, runtimes, entrée de commandes, familles d'actions, orchestration du tick, principaux agrégats de persistance, prédiction existante et fichiers de tests de référence sont localisés.

La cartographie statique des champs sérialisés, des structures imbriquées, des accès DB, des horloges et des sources aléatoires est détaillée dans la checklist. Cinq cas de test ont été ajoutés sur quatre fichiers, dont un rollback de trade provoqué sur la seconde sauvegarde. Le RNG versionné, les IDs de repop, le snapshot backend-only v1 et les tests de reprise sont maintenant présents. La phase 0 reste ouverte sur la cartographie des sous-clés indirectement mutées, la couverture complète de la propagation des nouvelles et la mesure d'une persistance distante. Les tests d'élection et de failover sont planifiés aux phases 4/5, pas en phase 0.

Des correctifs ciblés de confidentialité et de persistance ont été ajoutés pendant la caractérisation : la vue partagée exclut maintenant le carnet PNJ personnel et la signature de checkpoint suit ses modifications. Des tests ciblés couvrent aussi le rejeu avec RNG restaurable et le rollback d'un échange entre deux sauvegardes. Ces changements ne constituent pas l'implémentation du P2P.


## 11. Architecture cible retenue — auto-host avec relais de simulation en secours

Le choix fonctionnel demandé est **auto-host** : une partie est normalement simulée par un joueur choisi automatiquement. En cas de perte de l'hôte, la partie bascule vers un runtime relais côté serveur. Il faut distinguer ce relais de simulation du relais réseau TURN.

### 11.1 Trois rôles distincts

| Composant | Responsabilité | Ce qu'il ne fait pas |
| --- | --- | --- |
| Plan de contrôle (API existante / Vercel) | Authentification, création de session, présence, matchmaking, signalisation WebRTC, attribution du bail et de l'epoch, coordination du basculement | Ne fait pas tourner le tick de chaque partie en fonctionnement normal |
| Hôte joueur | Exécute la simulation autoritaire de la session, valide les commandes de jeu, produit les événements confirmés et les snapshots | Ne décide pas seul de l'identité, des droits de compte, des sanctions ou des paiements |
| Relais de simulation | Runtime Python serveur de secours ; restaure le dernier snapshot/journal répliqué et reprend l'autorité après expiration du bail de l'hôte | Ne doit pas accepter simultanément les commandes de l'ancien hôte |
| TURN | Relaye les paquets WebRTC quand une connexion directe entre pairs est impossible | Ne simule pas le monde et ne remplace pas un hôte déconnecté |

**Point critique :** TURN résout un problème de connectivité NAT/firewall. Il ne prend pas en charge la simulation après fermeture du navigateur hôte. Le mode de secours demandé nécessite un véritable runtime de simulation serveur, pas seulement un serveur TURN.

### 11.2 Fonctionnement normal

1. Le client crée ou rejoint une session via le plan de contrôle.
2. Le plan de contrôle sélectionne automatiquement un hôte parmi les joueurs éligibles. La sélection tient compte de la stabilité réseau, du débit montant, de la capacité CPU/mémoire, de la compatibilité runtime et de la disponibilité de l'onglet ; le ping seul ne suffit pas.
3. Le backend accorde à cet hôte un bail temporaire et un `epoch` monotone. Les pairs ne reconnaissent que l'epoch courant.
4. Le backend fournit les paramètres de signalisation et ICE. Les pairs établissent des DataChannels WebRTC directs ; TURN n'est utilisé que si le chemin direct échoue.
5. Les clients envoient des intentions. L'hôte exécute la simulation et renvoie événements confirmés et états de synchronisation. Les clients prédisent l'affichage, mais ne confirment pas les mutations autoritaires.
6. L'hôte réplique au relais les checkpoints et le journal des événements confirmés. Les données de compte et les opérations sensibles restent contrôlées par le backend.

Pour les DataChannels, séparer au minimum le flux fiable et ordonné des commandes/événements du flux de mises à jour transitoires pouvant être remplacées par une séquence plus récente. Les snapshots volumineux doivent être versionnés, compressés, fragmentés et validés avant installation.

### 11.3 Perte de l'hôte : bascule vers le relais

1. Le backend cesse de renouveler le bail et attend l'expiration définie ; une simple perte momentanée de paquet ne doit pas provoquer une bascule immédiate.
2. Le backend attribue au relais un nouvel epoch, strictement supérieur à l'ancien.
3. Le relais restaure le dernier snapshot valide et rejoue uniquement les événements confirmés après ce snapshot.
4. Les clients rejettent tout message provenant de l'ancien epoch et se reconnectent au relais.
5. Les commandes dont l'accusé de réception est ambigu sont réconciliées par identifiant idempotent : une mutation confirmée n'est jamais appliquée deux fois.
6. Si le relais est lui-même indisponible, la session se met en pause et attend la reprise ; ne pas laisser deux autorités continuer en parallèle.

L'ancien hôte peut revenir en ligne, mais il ne récupère pas automatiquement l'autorité. Il doit rejoindre la session comme client ou recevoir un nouveau bail lors d'une transition explicitement coordonnée.

### 11.4 Répartition de la charge Vercel

- Le tick de 200 ms et les calculs continus de simulation sont exécutés par l'hôte joueur pendant le fonctionnement normal.
- Vercel reste utilisé pour l'authentification, le contrôle des sessions, la signalisation, les baux et les checkpoints durables.
- Le relais de simulation devrait être un processus Python persistant basé sur les composants du runtime existant (notamment `host.py` / `Coordinator`), hébergé séparément du cycle serverless Vercel. C'est une cible d'architecture à prototyper, pas un service déjà déployé.
- Le relais n'exécute les ticks que pendant les bascules ou les sessions qui ne peuvent pas disposer d'un hôte joueur.
- TURN est un coût réseau distinct ; il peut transporter beaucoup de trafic et doit être mesuré séparément de Vercel.

### 11.5 Frontière de confiance et persistance

Un hôte est un joueur contrôlé par l'utilisateur : il peut modifier son client, falsifier un snapshot ou omettre des événements. La réplication à plusieurs pairs protège contre la perte accidentelle de l'hôte, pas contre la triche.

- Garder côté backend l'authentification, les comptes, les sanctions, les autorisations bancaires, les transferts de valeur et les reçus idempotents.
- Pour les récompenses persistantes, échanges, achats, ventes et progression qui ont une valeur durable, faire valider les événements par le backend ou permettre leur rejeu déterministe à partir d'un checkpoint fiable avant de les inscrire durablement.
- Ne jamais accepter un solde, une récompense ou un inventaire uniquement parce que l'hôte le déclare.
- Distinguer état transitoire (positions, animations, intentions) et état durable (inventaires, monnaie, quêtes validées, récompenses).
- Définir explicitement la fenêtre de perte acceptable lors d'une panne. Si une mutation est annoncée comme confirmée au joueur, son événement doit déjà être répliqué durablement ou protégé par une règle de validation backend.

### 11.6 Préconditions avant le réseau P2P

L'ordre de migration reste strict :

1. Terminer la phase 0 : matrice des mutations, mesures, tick caractérisé, RNG restaurable, identifiants déterministes et format de snapshot.
2. Extraire le moteur Python sans SQLite ni dépendances serveur dans les règles de simulation.
3. Prouver que le runtime candidat (Pyodide Worker ou Python local) exécute les mêmes commandes et ticks que le runtime actuel.
4. Prototyper un hôte joueur local avec commandes, prédiction cliente et réconciliation, sans WebRTC.
5. Ajouter ensuite la signalisation et WebRTC, puis TURN.
6. Ajouter les baux/epochs et la bascule vers le relais de simulation.
7. Tester les pannes, les partitions réseau, le retour de l'ancien hôte, les doublons et les transactions sensibles avant toute activation générale.

**Recommandation :** ne pas commencer par WebRTC. Le premier prototype utile est un runtime hôte local qui exécute le même moteur Python extrait, avec un deuxième client simulé et un relais capable de restaurer un checkpoint. Si cette étape n'est pas déterministe, le réseau P2P ne fera qu'accélérer les désynchronisations.


## 10.1. État intermédiaire de phase 0 — historique remplacé par 10.2

La révision fonctionnelle auditée est bde8d8f0263dc30eeb8f88bc979ea923c259c730. Les modifications comprennent :

- RNG SplitMix64 versionné, état sauvegardé uniquement après tirage, et reprise du flux après snapshot.
- Horloge de simulation restaurée depuis game_time ; refus des snapshots plus anciens que le tick persisté.
- Identifiants de mobs de repop dérivés d'origin et spawn_sequence.
- Snapshot jeux-rpg-simulation v1, backend_only, avec session, membres, agrégat d'aventure et état du monde.
- Test de rollback transactionnel provoqué pendant la restauration.
- Matrice B2.1 comparée commande par commande aux paramètres déclarés dans GameService.command().
- Confidentialité du carnet via HTTP, WebSocket RPC, bundles différentiels et restauration.
- Benchmark 1/4/16/40 joueurs avec tick, p50/p95, mémoire, snapshot, encode/decode, restauration SQLite en mémoire et persistance SQLite locale.

Cette conclusion est historique et précède la correction du test RNG compact ainsi que les tests de relais observé par caravane. Elle est remplacée par l'état documenté en 10.2, validé par la CI sur le SHA de code indiqué. Les limites concernant la persistance distante et les sous-clés dynamiques restent des portes de phase 1.

Aucune migration WebRTC, TURN, autorité d'hôte joueur, élection ou failover n'est mise en œuvre dans cette phase.


## 10.2 Clôture de la phase 0 — 6 décembre 2026

La phase 0 de préparation et de caractérisation est clôturée sur le code `32e10c14ec8782cbba9ff52664759ef4610be6ec`. La CI complète de ce SHA est verte : suites Python 3.11/3.12/3.13 (2,662 réussites et 21 ignorés chacune), Builder, UI, D1 Worker, lint, installation, client Windows et performance.

Le test compact a été corrigé en injectant explicitement `random_source` et `random`, car le service choisit désormais le RNG injecté sur la présence de `random_source`. Le code de simulation n'a pas été modifié par ce correctif.

Le benchmark multi-tailles donne un tick p95 de 3.0585 / 2.1785 / 20.0967 / 51.0855 ms et un snapshot total de 1,839 / 4,131 / 24,432 / 64,196 octets pour 1 / 4 / 16 / 40 joueurs. Le restore p95 mesuré avec SQLite en mémoire est de 1.5272 / 2.1909 / 2.9722 / 3.1335 ms. Le smoke test localhost (10 utilisateurs, 5.14 s) rapporte 0 erreur et une latence p95 de 161.11 ms.

Les contrats RNG SplitMix64 v1, snapshot backend-only v1, horloge restaurée, rollback atomique, spawn_sequence déterministe, reprise du tick de patrouille, isolation HTTP/WebSocket et transport des nouvelles sont couverts par des tests ciblés. Voir la checklist d'audit, section O.5, pour les détails et les limites.

**Limites conservées :** le benchmark ne mesure pas D1/Turso distant ni la latence réseau. La cartographie de sous-clés imbriquées mutées dynamiquement par chaque helper reste un verrou de phase 1 avant extraction de ces helpers. La phase 0 ne livre ni WebRTC, ni TURN, ni hôte joueur, ni élection, ni failover.
