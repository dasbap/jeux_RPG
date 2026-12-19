# P2P hybride — progression de la phase 2

Dernière mise à jour : 17 décembre 2026.

Issue suivie : [#120 — Prototype du runtime hôte](https://github.com/dasbap/jeux_RPG/issues/120).

## Travaux présents sur la branche

- Le tick autoritaire est séparé de la préparation des projections UI.
- La sélection des sessions actives est portée par le store de persistance.
- La maintenance d'horloge, l'avancement du monde et l'expiration sont isolés dans la préparation du tick.
- Le ticker serveur orchestre explicitement maintenance, transition autoritaire et projections.
- `PersistencePort` expose la sélection des sessions et l'enregistrement atomique d'une transition.
- `SQLiteSimulationStore.save_transition()` enregistre l'état et les événements dans une même transaction.
- L'horloge est échantillonnée une seule fois pour l'ensemble des sessions d'un tick.
- Les tests vérifient notamment l'absence de projection dans la transaction autoritaire et le rollback intégral lorsqu'un événement est invalide.
- La persistance des clients P2P est isolée derrière `P2PHostPersistencePort`; le runtime ne réalise plus de requêtes SQL sur les identités clientes.
- L'adaptateur SQLite conserve la création de schéma, la rotation des jetons, la révocation et les mises à jour du jeton interne. Ces opérations restent dans la transaction orchestrée par l'hôte.
- La présence est isolée derrière `PresencePersistencePort` et `SQLitePresenceStore` : rafraîchissement du dernier passage et liste des joueurs récents dans le même périmètre. La révocation de présence lors d'une déconnexion ou d'un changement de personnage passe également par cet adaptateur.
- Les lectures du cycle de vie des sessions passent maintenant par `PersistencePort` : recherche d'une invitation active, comptage des membres, détection d'un tutoriel et chargement des participants d'un duel.
- Les règles d'autorisation, de capacité, de cooldown et de victoire restent dans `GameService`; le store ne fait que lire les enregistrements.
- La création du tutoriel et le chargement des participants d'une session sont délégués au store. Les données de tutoriel utilisées pour les échanges entre personnages sont chargées et sauvegardées par le même port, avec incrément atomique des révisions concernées. Un test force l'échec de la mise à jour des révisions et vérifie le rollback des deux personnages.
- Les écritures du cycle de vie des sessions sont également déléguées : création, ajout d'un membre, incrément de révision, démarrage, fin, points de vie et cooldown. Le contrôle de capacité des salons est lui aussi porté par le store.
- La persistance du chat de groupe est isolée derrière `ChatPersistencePort` et `SQLiteChatStore` : historique limité, rétention, dernier message pour la limitation de débit et migration des anciennes lignes globales.
- Le journal d'idempotence des commandes est isolé derrière `CommandJournalPersistencePort` et `SQLiteCommandJournalStore` : expiration, lecture, écriture et compactage des reçus. Le runtime solo réutilise le même adaptateur.
- Les transactions et savepoints sont orchestrés par `SQLiteUnitOfWork`. `GameService` ne réalise plus de requête SQL métier directe : les seuls appels SQLite restants dans ce module concernent l'ouverture/configuration de la connexion, l'initialisation du schéma et la fermeture de la ressource.
- Les lectures et écritures du cycle de vie des comptes passent par `AccountPersistencePort` et `SQLiteAccountStore` : identité, personnages, hash de mot de passe, création de compte, sessions, révocations et sélection du personnage. La validation des identifiants, le hachage, les autorisations et les transactions restent dans `AccountMixin`. Les opérations d'amitié, d'équipe et de guilde (membres, invitations, rôles et transfert de propriété) passent également par ce store ; les règles métier restent dans `AccountMixin`.
- La localisation d'un personnage charge désormais le dernier tutoriel via `PersistencePort.load_latest_tutorial_for_player()` au lieu d'interroger directement les tables `tutorials`, `members` et `sessions` depuis `AccountMixin`.
- Les actions de déplacement/ralliement social chargent et sauvegardent désormais les tutoriels via `PersistencePort`, avec contrôle optimiste de la révision pour éviter d'écraser une transition concurrente.
- Les lectures de rattachement joueur-compte, de membres d'équipe actifs et de visibilité des personnages en ligne passent désormais par `AccountPersistencePort`.
- Les lectures de vue sociale (équipes, guildes, amitiés, invitations et membres) sont déléguées au store de comptes ; le calcul de présence en ligne reste dans le runtime. Les opérations d'ajout, d'acceptation et de retrait d'amitié ainsi que le contrôle de capacité sont également délégués.
- Les identités joueur sont progressivement sorties de `GameService` derrière `SQLitePlayerStore` : création, comptage, authentification legacy, recherche de session de compte, résolution Discord et rotation du jeton. Les liaisons personnage-compte utilisées par le service sont également déléguées. Un test couvre l'injection du port dans `GameService`.
- Les patrouilles de gardes ne reçoivent plus `GameService` directement : elles reçoivent explicitement le runtime du monde et le registre de présence. Leur accès au service d'orchestration est réduit. Les règles de validation, de débit et la diffusion du chat global restent dans le service ; les écritures restent dans sa transaction.
- Le store conserve la différence historique de révision : quitter incrémente la révision, tandis que la victoire par mise à zéro des PV s'appuie sur l'incrément déjà réalisé par l'attaque.

## Validation CI — 16 décembre 2026

**HEAD validé :** `b436dbcd92a4172b4cf447f18e13641a874c55e2` (branche `rpg/p2p-phase2-hardening`, PR #131).

- 30 contrôles GitHub Actions sur 30 sont terminés avec succès.
- Le workflow moteur/POC a validé les suites Python 3.11, 3.12 et 3.13, les shards serveur, persistance, combat, monde, économie, assets, audio, builder, story et déploiement, ainsi que les suites UI core, persistance, combat, monde et P2P.
- Le Builder Windows et son job de vérification sont verts ; le problème antérieur d'environnement Tcl n'est pas reproduit sur ce HEAD.
- Lint/syntaxe, installation/lancement et performance sont verts.
- Aucun test n'a été supprimé, ignoré ou rendu non bloquant.

### Sécurité des projections et confidentialité des notes PNJ

- `P2PHostRuntime._sanitize_projection` reconstruit récursivement les dictionnaires et listes au lieu de supprimer les champs dans les objets d'origine.
- Le test `test_projection_sanitizes_private_fields_at_every_nested_level` couvre les champs privés imbriqués et vérifie que la projection source n'est pas mutée.
- `test_p2p_host_transport_keeps_npc_notebooks_private_between_players` passe dans le shard serveur. Il exerce le protocole JSON de l'hôte avec deux clients et vérifie qu'un joueur ne reçoit pas les notes personnelles de l'autre.

### Benchmark comparatif validé

**Source :** workflow « Performance du moteur », run `49651493543`, artefact `performance`, HEAD ci-dessus. Scénario `p2p-two-clients-field-simulation-12-manual-ticks-v3`.

| Mesure | Python natif | Pyodide / SharedWorker |
| --- | ---: | ---: |
| Clients / sessions / entités | 2 / 1 / 5 | 2 / 1 / 5 |
| Révision | 4 → 16 | 4 → 16 |
| Inscription | 28,27 ms | 2 036,12 ms |
| Création de session | 1,37 ms | 7,13 ms |
| Reprise | 16,66 ms | 1 983,24 ms |
| p95 CPU par tick | 47,35 ms | 25,50 ms |
| p95 mural par tick | 48,32 ms | 29,80 ms |
| Pic mémoire Python | 833 105 octets | 511 484 octets |
| Tas WebAssembly | — | 37 748 736 octets |

Le comparateur confirme `same_scenario: true`. Ratios Pyodide / natif publiés : CPU p95 0,5385 ; temps mural p95 0,6167 ; mémoire Python maximale 0,6139. Les limites du scénario sont création ≤ 200 ms, CPU par tick ≤ 100 ms, démarrage/reprise ≤ 8 000 ms, mémoire Python ≤ 256 MiB et tas WebAssembly ≤ 256 MiB ; les mesures de ce run respectent ces budgets.

**Limites d'interprétation :** le benchmark couvre deux clients, une session, cinq entités et douze ticks sur Chromium. Les horloges CPU diffèrent (`thread_time` en natif, `process_time` dans Pyodide) ; les ratios CPU sont donc indicatifs et ne prouvent pas une supériorité générale. L'inscription et la reprise navigateur sont nettement plus lentes que le natif, même si elles restent sous le budget de 8 secondes. Ce résultat ne remplace pas un benchmark multi-échelle ni un test de charge réseau/production.

### Mesure synthétique Phase 0

Le même artefact contient les mesures moteur pour 1, 4, 16 et 40 joueurs, avec respectivement 1, 4, 20 et 51 entités et des p95 CPU par tick de 3,0163 ms, 2,0613 ms, 19,1868 ms et 48,9248 ms. Ce benchmark est synthétique, sans clients réseau ni base distante ; les mesures de restauration et de SQLite local sont explicitement séparées et ne doivent pas être présentées comme des latences réseau ou D1/Turso.

## Durcissement de la reprise P2P — 15 décembre 2026

- La rotation d'un jeton de reprise utilise maintenant un compare-and-swap : l'adaptateur ne remplace le hash que si le hash attendu est encore celui stocké et que le client n'est pas révoqué.
- `P2PHostRuntime.resume()` transmet le hash lu dans la transaction. Une reprise concurrente basée sur un jeton périmé est rejetée ; la mise à jour du jeton interne est annulée avec la transaction si la rotation échoue.
- Tests ajoutés : deux instances indépendantes de `P2PHostRuntime` partagent la même base et tentent simultanément une reprise avec le même jeton ; une seule doit réussir. Un test dédié refuse aussi une rotation dont le hash attendu est obsolète.
- Audit ciblé : `WorldSimulation` ne dépend pas de SQLite ; `LivingWorld` passe par `WorldPersistencePort` et `SQLiteWorldStore.save()` exige une transaction ouverte. `P2PHostRuntime` délègue désormais l'ouverture et la configuration SQLite à `open_p2p_host_database()` dans `p2p_host_persistence.py`; le runtime n'importe plus SQLite et ne contient aucune requête SQL. Les opérations de stockage client restent derrière `P2PHostPersistencePort`.
- Validation de référence : tous les jobs CI du HEAD `6e9cc360782c364256490a59180606e1389e1cf6` sont verts (lint/syntaxe, installation, Windows, moteur/POC, performance). Les changements de reprise ajoutés ensuite culminent au HEAD `7c97bf898194fc60ab99652314dfbf7b7f4dd897` ; aucun workflow CI associé à ce nouveau HEAD n'est encore remonté. Ils ne sont donc pas déclarés validés.

## Accélération de la diffusion temps réel — 15 décembre 2026

- Les abonnements WebSocket ne dépendent plus uniquement d'un polling fixe : une commande autoritaire réussie notifie immédiatement les sockets abonnés du même runtime ; le ticker notifie également après chaque tick.
- Les notifications sont coalescées dans une file bornée à un élément : plusieurs mutations rapprochées ne créent pas de backlog et la dernière lecture d'état reste prioritaire.
- Un polling de secours reste actif pour les changements provenant d'autres instances : 250 ms pour le runtime persistant et 150 ms pour D1. Les onglets masqués conservent leur rafraîchissement réduit.
- Cette modification supprime l'attente du prochain intervalle pour les mutations locales au runtime. Le facteur réel d'accélération bout en bout reste à mesurer sous charge et sur le backend de déploiement ; il n'est pas déclaré ×3/×4 avant benchmark.

### Atomicité du monde vivant

- Un test d'intégration force l'échec du checkpoint du personnage après la sauvegarde du monde partagé. Il vérifie que la transaction restaure intégralement le monde et le personnage, puis qu'une nouvelle tentative avec le même identifiant de commande peut aboutir.

## Points encore ouverts

- Terminer l'audit transitif des dépendances SQLite et services hors de `GameService`, en particulier les chemins de reprise et les helpers de simulation qui peuvent encore traverser les frontières.
- Vérifier les frontières de chargement/sauvegarde des événements, patrouilles et localisations sans dupliquer les règles métier ; compléter les tests de panne et de reprise à chaque frontière.
- Étendre le benchmark P2P comparatif à plusieurs tailles de sessions et de populations. Le comparatif strictement identique actuel ne couvre que deux clients, une session et cinq entités ; le benchmark Phase 0 multi-échelle reste synthétique et ne remplace pas ce test.
- Traiter la persistance navigateur : l'artefact du benchmark indique `storagePersistenceGranted: false`. Vérifier les scénarios de quota, rechargement, restauration et perte de stockage avant toute activation navigateur réelle.
- Définir les critères opérationnels de déploiement et de bascule entre runtime navigateur et serveur, sans activer WebRTC avant validation de la Phase 2.

## Validation CI actualisée — 16 décembre 2026

**HEAD validé :** `a4e58265f48e446ec4fa7db0f77adc31c07ba5a2` (PR #131).

- Les cinq workflows associés à ce HEAD sont terminés avec succès : lint/syntaxe, tests moteur et POC, client Windows, installation/lancement et performance.
- Le workflow moteur/POC confirme Python 3.11, 3.12 et 3.13, les shards serveur et persistance, ainsi que les cinq suites UI. Le job `ui-suites (p2p)` a exécuté avec succès les tests P2P Node/Pyodide et Playwright Chromium, Firefox et WebKit.
- Le workflow performance a terminé avec succès le benchmark Python natif, le benchmark Pyodide/SharedWorker, la comparaison sur scénario commun et le test de transport WebRTC direct/TURN entre deux navigateurs.
- Le job Windows a construit puis vérifié le portable ; les contrôles d'installation et d'audit des dépendances sont également verts.
- Aucun test n'a été supprimé, ignoré ou rendu non bloquant. Aucun déploiement Vercel n'a été déclenché.

La Phase 2 reste ouverte : le benchmark comparatif ne couvre encore qu'une petite session, les scénarios de perte réelle du stockage navigateur ne sont pas prouvés, et l'audit des frontières de persistance ainsi que les critères opérationnels de bascule restent à terminer. WebRTC/ICE/DataChannel et l'élection d'hôte joueur restent hors périmètre tant que ces critères ne sont pas validés.


## Durcissement complémentaire — 16 décembre 2026

- L'ouverture de la base P2P et ses réglages de durabilité (`foreign_keys`, journal `DELETE`, `synchronous=FULL`) sont déplacés dans l'adaptateur de persistance. `P2PHostRuntime` ne dépend plus de `sqlite3` et n'exécute plus de SQL ; il orchestre les transactions via `GameService` et les ports.
- Un test AST verrouille l'absence d'import SQLite et d'appels SQL dans l'orchestrateur. Un test vérifie les trois réglages effectifs de la connexion créée par l'adaptateur.
- Un test injecte un échec d'enregistrement de l'identité P2P après la création du joueur. Il vérifie le rollback du joueur, l'absence d'identité client en mémoire et la possibilité de retenter l'inscription.
- Le brouillard 3D prédit maintenant la visibilité locale même avant la première liste autoritaire du serveur. Le shader utilise cette visibilité de rendu prédictive ; le filtrage des acteurs continue d'utiliser exclusivement la visibilité autoritaire pour éviter de révéler des entités.
- Le worker IDBFS identifie déjà `QuotaExceededError`, ne confirme pas une mutation non durable et passe en état dégradé. Les tests injectent ce scénario ; ils ne prouvent pas l'épuisement réel du quota d'un navigateur.
- La persistance navigateur reste soumise à l'éviction : `navigator.storage.persist()` n'est pas encore intégré à un parcours explicite d'autorisation utilisateur. Le prototype relève l'estimation quota/usage et l'état `persisted()`, sans promettre une protection contre l'éviction.
- Les benchmarks comparatifs strictement identiques natif/Pyodide couvrent encore deux clients, une session et cinq entités. Le benchmark multi-échelle comparatif reste ouvert ; les résultats Phase 0 multi-échelle sont synthétiques et ne peuvent pas le remplacer.

### État de preuve

Les modifications de cette section sont poussées sur la branche, mais aucune exécution de tests, de lint ou de CI n'est revendiquée sur ces nouveaux commits. La validation navigateur réelle des quotas, l'autorisation de persistance par l'utilisateur, le benchmark comparatif multi-échelle et la campagne réelle des interactions optimistes/brouillard restent à effectuer.


## Autorisation de persistance navigateur — 16 décembre 2026

- Le menu Options propose une demande explicite via clic utilisateur à `navigator.storage.persist()`.
- L'interface affiche le résultat réel de `persisted()`, l'usage et le quota lorsque disponibles, et recommande l'export de sauvegarde si le navigateur refuse.
- `browser_storage.js` isole l'appel et `verify_browser_storage.cjs` couvre accord, refus et API indisponible. Le test est inclus dans le workflow UI.
- Cette intégration ne permet pas de forcer l'autorisation ; son octroi réel doit être constaté dans le navigateur cible après interaction utilisateur.

**Restent ouverts :** le benchmark comparatif multi-échelle natif/Pyodide (le comparatif strictement identique reste à deux clients, une session et cinq entités) et la validation terrain des dialogues/brouillard. Les tests existants de dialogue navigateur, de prédiction du brouillard et de torches sont des preuves automatisées ciblées, pas une validation d'une session réelle sur les navigateurs et appareils finaux.



## Audit transversal des accès SQLite — 16 décembre 2026

- Un test AST étend le garde-fou au runtime hôte, au serveur HTTP, au monde vivant, au moteur/contrats RNG et au signaling : ces modules d'orchestration ne doivent importer SQLite ni exécuter de primitives de transaction.
- Le même test limite les appels SQLite résiduels de `GameService` à l'initialisation de la connexion dans son constructeur. Les requêtes métier restent derrière les adaptateurs de persistance.
- Ce garde-fou complète les tests ciblés de `P2PHostRuntime` et doit être confirmé par la CI du HEAD qui le contient.

**La Phase 2 n'est pas déclarée terminée sur cette seule base.** Le benchmark comparatif natif/Pyodide à plusieurs tailles, les scénarios réels d'éviction/quota et la validation terrain du parcours navigateur restent des critères de sortie. Les tests de rollback des événements, du monde vivant, des checkpoints et de reprise couvrent les pannes injectées ; ils ne remplacent pas une campagne de charge sur une infrastructure distante.



## Compléments de sortie Phase 2 — 16 décembre 2026

### Frontières SQLite du transport

L'audit du serveur HTTP a révélé trois accès directs à `GameService.db` dans le transport : lecture de l'état de combat, vérification de l'appartenance à une session lors du signaling, et seconde lecture de l'état de combat pour les commandes différées. Ils ont été déplacés derrière les méthodes `GameService.session_has_active_combat()` et `GameService.session_contains_player()`, qui délèguent à `SQLiteSimulationStore`. Le serveur HTTP n'a donc plus besoin de connaître les tables `tutorials` et `members`.

Le test AST vérifie maintenant les récepteurs de connexion SQL plutôt que d'interdire tout appel nommé `execute` (ce qui confondait les requêtes SQL et le bus de commandes). Des assertions fonctionnelles couvrent l'appartenance et l'absence de combat. Le contrôle CI doit encore confirmer le dernier HEAD.

### Benchmark comparatif multi-échelle

Le benchmark strictement identique Python natif / Pyodide SharedWorker est étendu à 2, 4 et 8 clients dans une session partagée. Pour chaque taille, il mesure inscription, création, tick mural/CPU, mémoire, reprise après fermeture des ports et restauration de la révision. La CI compare les deux runtimes taille par taille, avec les mêmes graines, actions, nombres de ticks et budgets. Les rapports sont séparés pour éviter qu'une moyenne masque une régression à une taille donnée.

Les populations de 2/4/8 clients ne remplacent pas un test de charge de production avec plusieurs appareils et réseau distant. Les ratios CPU restent indicatifs, les horloges natives et Pyodide étant différentes.

### Conditions opérationnelles de bascule

- **Runtime navigateur prêt :** le SharedWorker démarre, restaure IDBFS avant d'ouvrir SQLite et les deux clients retrouvent la même révision après redémarrage.
- **Écriture confirmable :** une mutation n'est acquittée qu'après la synchronisation IDBFS. Une erreur de synchronisation ou de quota place le runtime en état dégradé et les mutations suivantes sont refusées.
- **Protection navigateur :** `navigator.storage.persist()` est demandé uniquement après action explicite dans Options. Un refus ne doit jamais être interprété comme une garantie de durabilité ; l'interface recommande l'export.
- **Reprise serveur :** un client ne doit pas rejouer automatiquement une commande dont l'acquittement est incertain. La reprise utilise le jeton à usage unique et l'état autoritaire du serveur ; une collision de révision doit être résolue par une nouvelle lecture d'état.
- **Bascule :** en cas d'indisponibilité du worker ou de stockage dégradé, le client doit signaler l'état et utiliser uniquement le chemin serveur déjà pris en charge. Aucune promotion d'un pair joueur au rôle d'hôte n'est autorisée en Phase 2.

### Limites qui nécessitent un environnement réel

L'épuisement réel du quota, l'éviction effective par le navigateur, la suppression des données du site, le mode privé et Safari natif sur macOS/iOS ne peuvent pas être prouvés par les mocks ou par WebKit sous Linux. Ces vérifications doivent être exécutées sur les appareils/navigateurs cibles avant de qualifier IDBFS de stockage durable garanti. Le prototype doit rester explicitement soumis aux politiques de stockage du navigateur.

**Critère de clôture :** tous les workflows CI du HEAD final doivent être verts ; les rapports 2/4/8 doivent tous exister et satisfaire les budgets ; les tests de confidentialité, de reprise et de dégradation doivent passer. La validation quota/éviction réelle et Safari natif reste une validation terrain distincte et ne doit pas être déclarée accomplie par la CI.


## Clôture technique de la Phase 2 — 17 décembre 2026

**HEAD de référence avant cette mise à jour documentaire :** `f4177304601517ab0f4d6159193d07d914d5e947`.
**PR :** [#131](https://github.com/dasbap/jeux_RPG/pull/131), maintenue ouverte et en brouillon.

### Critères fonctionnels de l'issue #120

- Le runtime Pyodide dédié au multijoueur tourne dans un SharedWorker ; son pont de messages, son ticker et la sérialisation des commandes sont couverts par les tests Node/Pyodide et Playwright.
- Le runtime candidat exécute les commandes et ticks de simulation localement, sans appel de simulation à Vercel. Le runtime serveur reste disponible.
- La simulation, les contrats RNG, le monde vivant, le transport HTTP et le runtime hôte ne portent pas de requêtes SQLite métier directes. Les accès persistants sont concentrés dans les adaptateurs ; un test AST verrouille les frontières du runtime, du serveur, du monde, du moteur et du signaling, ainsi que les accès résiduels de connexion de `GameService` à son initialisation.
- Les projections restent séparées des mutations autoritaires. Les tests de rollback couvrent les transitions, événements, checkpoints du monde, inscriptions, reprises et révocations.
- La persistance IDBFS restaure la base avant l'ouverture de SQLite et synchronise les mutations avant acquittement. Un échec de synchronisation ou de quota place le worker en état dégradé et bloque les mutations suivantes. L'interface propose explicitement la demande `navigator.storage.persist()` et recommande l'export si le navigateur refuse.
- La reprise utilise des jetons tournants à usage unique, avec contrôle du hash attendu et révocation partagée entre instances. Les tests couvrent les reprises concurrentes, les révocations inter-hôtes et le rollback en cas d'échec de persistance.

### Benchmark comparatif 2 / 4 / 8 clients

**Source :** workflow « Performance du moteur », run [50056909480](https://github.com/dasbap/jeux_RPG/actions/runs/50056909480), job [benchmark](https://github.com/dasbap/jeux_RPG/actions/runs/50056909480). Trois rapports natifs et trois rapports Pyodide ont été produits, puis comparés séparément. Chaque paire confirme `same_scenario: true`, 12 échantillons de ticks, les mêmes actions, graines, nombres de clients, sessions et entités, ainsi qu'une progression de révision 4 → 16.

| Clients | Sessions / entités | p95 CPU par session — natif | p95 CPU par session — Pyodide | p95 mural Pyodide |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 1 / 5 | 17,6638 ms | 19,2 ms | 23,4 ms |
| 4 | 2 / 10 | 11,522 ms | 20,5 ms | 46,2 ms |
| 8 | 4 / 20 | 5,5524 ms | 18,45 ms | 78,5 ms |

Les trois tailles respectent le budget CPU de 100 ms par session et par tick. Les temps de création restent entre 1,24 et 7,71 ms, le démarrage/reprise Pyodide entre environ 1,96 et 2,03 s, le pic mémoire Python sous 0,7 Mio et le tas WebAssembly à 36 Mio. Les nombres de ticks sont identiques ; aucun tick supplémentaire n'est utilisé pour la mesure mémoire.

Les horloges CPU ne sont pas identiques (`thread_time` en natif, `process_time` dans Pyodide) : les valeurs CPU servent à contrôler séparément les budgets, pas à affirmer une supériorité comparative. Ce benchmark est une mesure CI locale, pas une preuve de charge réseau distribuée ou de production.

### Contrôles de charge et CI du HEAD

Le même run Performance rapporte un smoke test HTTP de 10 utilisateurs, dont 5 en combat : 50 requêtes d'état, 10 déplacements réussis, aucune erreur, ticker et serveur actifs, p95 HTTP 216,93 ms pour une cible de 500 ms. Cette mesure est réalisée sur localhost.

Sur le HEAD `f4177304601517ab0f4d6159193d07d914d5e947`, les cinq workflows sont terminés avec succès : Lint et syntaxe, Installation et lancement, Client Windows, Tests du moteur et du POC (tous les shards et versions Python 3.11/3.12/3.13), Performance du moteur. Le shard serveur et les contrôles de concurrence SQLite sont verts. Aucun test n'a été supprimé, ignoré ou rendu non bloquant.

### Limites opérationnelles qui restent explicites

- Le runner Chromium a renvoyé `storagePersistenceGranted: false`. Le parcours de demande explicite est implémenté et testé pour accord/refus/API absente, mais le navigateur ne garantit pas l'octroi.
- L'épuisement réel du quota, l'éviction effective, le mode privé, l'effacement volontaire des données et Safari natif sur macOS/iOS exigent des essais sur appareils/navigateurs réels. Ils ne sont pas déclarés validés par les mocks ou par WebKit sous Linux.
- Le test de charge est local et ne remplace pas un test multi-appareils sur réseau distant. Les scénarios de partition réseau, de double autorité et de bascule TURN relèvent de la matrice transversale #125 et des phases suivantes.
- En cas de stockage navigateur refusé ou dégradé, IDBFS reste un stockage de prototype soumis aux politiques du navigateur ; l'application doit conserver le chemin serveur et l'export de sauvegarde. Aucun hôte joueur, WebRTC de production ni déploiement n'est activé par cette clôture.

**Décision :** les critères de sortie de la Phase 2 définis dans l'issue #120 sont satisfaits par le code, les tests et les rapports CI disponibles. La Phase 2 du prototype hôte est clôturable. Les limites terrain ci-dessus restent des conditions avant activation/production, pas des preuves que la persistance navigateur serait garantie. L'issue #125 reste ouverte pour la campagne transversale des phases 2 à 6. La PR #131 reste ouverte en brouillon et ne doit pas être fusionnée sans autorisation explicite.


## Mise à jour de validation — HEAD 70fc3be — 17 décembre 2026

**HEAD courant de la PR #131 :** `70fc3be05b2bb13778fa69f25a8bcd51c9cb5931`.

Les cinq workflows CI du HEAD sont terminés avec succès :
- [Lint et syntaxe](https://github.com/dasbap/jeux_RPG/actions/runs/50061376408)
- [Installation et lancement](https://github.com/dasbap/jeux_RPG/actions/runs/50061376414)
- [Client Windows](https://github.com/dasbap/jeux_RPG/actions/runs/50061376661)
- [Tests du moteur et du POC](https://github.com/dasbap/jeux_RPG/actions/runs/50061376290)
- [Performance du moteur](https://github.com/dasbap/jeux_RPG/actions/runs/50061376453)

L'artefact du workflow Performance produit trois comparaisons natives/Pyodide pour 2, 4 et 8 clients (1, 2 et 4 sessions ; 5, 10 et 20 entités). Les trois rapports confirment le même scénario, 12 ticks et la révision 4 → 16. Le p95 CPU Pyodide par session est de 24,80 ms, 21,20 ms et 18,85 ms, sous le budget de 100 ms/session/tick. Le p95 mural Pyodide est de 30,30 ms, 48,40 ms et 80,20 ms. Le tas WebAssembly est de 37 748 736 octets. Les horloges CPU native et Pyodide diffèrent ; les budgets sont donc contrôlés séparément et les ratios CPU restent indicatifs.

Le smoke test HTTP du même run rapporte 50 requêtes d'état, 10 déplacements réussis, aucune erreur et un p95 de 169,60 ms sur localhost. Ce résultat n'est pas un test de charge réseau distribué.

Les tests couvrent également la fermeture des ports et pages, le redémarrage du SharedWorker, la reprise des clients, la rotation des jetons, le refus de réutilisation, les erreurs de synchronisation, le quota injecté, l'indisponibilité du stockage injectée et la reprise depuis un nouveau runtime. La demande `navigator.storage.persist()` est exposée après action explicite et son comportement accord/refus/API absente est testé.

**Limites non validées sur appareil réel :** quota physiquement épuisé, éviction réelle, mode privé, effacement des données du site et Safari natif macOS/iOS. WebKit CI et les erreurs injectées ne prouvent pas ces comportements. Le runtime serveur et l'export restent les voies de repli ; IDBFS ne doit pas être présenté comme une sauvegarde durable garantie.

Cette mise à jour remplace les références de validation précédentes au SHA `f417730` pour l'état courant de la PR. Aucun merge, déploiement ou activation production n'est autorisé.
