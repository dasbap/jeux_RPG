# P2P hybride — progression de la phase 2

Dernière mise à jour : 15 décembre 2026.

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

## Validation et correction en cours

Les tests ajoutés contrôlent également l'injection du port du journal de commandes, le cycle de vie des reçus et l'absence de requêtes SQL métier dans les méthodes d'orchestration de `GameService`. La campagne CI du HEAD `3e36ace51b4c3a6603a35cea5b6d3da08293323b` est en cours : lint, formatage, diagnostic AST et budget qualité sont verts ; installation/package est vert ; tests, Builder Windows et benchmarks restent à confirmer.

## Durcissement de la reprise P2P — 15 décembre 2026

- La rotation d'un jeton de reprise utilise maintenant un compare-and-swap : l'adaptateur ne remplace le hash que si le hash attendu est encore celui stocké et que le client n'est pas révoqué.
- `P2PHostRuntime.resume()` transmet le hash lu dans la transaction. Une reprise concurrente basée sur un jeton périmé est rejetée ; la mise à jour du jeton interne est annulée avec la transaction si la rotation échoue.
- Tests ajoutés : deux instances indépendantes de `P2PHostRuntime` partagent la même base et tentent simultanément une reprise avec le même jeton ; une seule doit réussir. Un test dédié refuse aussi une rotation dont le hash attendu est obsolète.
- Audit ciblé : `WorldSimulation` ne dépend pas de SQLite ; `LivingWorld` passe par `WorldPersistencePort` et `SQLiteWorldStore.save()` exige une transaction ouverte. `P2PHostRuntime` conserve uniquement ses trois réglages `PRAGMA` directs ; les opérations de stockage client passent par `P2PHostPersistencePort`.
- Validation de référence : tous les jobs CI du HEAD `6e9cc360782c364256490a59180606e1389e1cf6` sont verts (lint/syntaxe, installation, Windows, moteur/POC, performance). Les changements de reprise ajoutés ensuite culminent au HEAD `7c97bf898194fc60ab99652314dfbf7b7f4dd897` ; aucun workflow CI associé à ce nouveau HEAD n'est encore remonté. Ils ne sont donc pas déclarés validés.

## Accélération de la diffusion temps réel — 15 décembre 2026

- Les abonnements WebSocket ne dépendent plus uniquement d'un polling fixe : une commande autoritaire réussie notifie immédiatement les sockets abonnés du même runtime ; le ticker notifie également après chaque tick.
- Les notifications sont coalescées dans une file bornée à un élément : plusieurs mutations rapprochées ne créent pas de backlog et la dernière lecture d'état reste prioritaire.
- Un polling de secours reste actif pour les changements provenant d'autres instances : 250 ms pour le runtime persistant et 150 ms pour D1. Les onglets masqués conservent leur rafraîchissement réduit.
- Cette modification supprime l'attente du prochain intervalle pour les mutations locales au runtime. Le facteur réel d'accélération bout en bout reste à mesurer sous charge et sur le backend de déploiement ; il n'est pas déclaré ×3/×4 avant benchmark.

## Points encore ouverts

- Terminer l'audit des dépendances SQLite hors de `GameService`, notamment les adaptateurs du monde vivant et les chemins de reprise runtime.
- Vérifier les frontières de chargement/sauvegarde des événements, patrouilles et localisations sans dupliquer les règles métier.
- Mesurer CPU et mémoire par tick/session et par nombre d'entités.
- Comparer Pyodide/SharedWorker et Python local sur des scénarios strictement identiques, avec le même nombre de sessions, joueurs et entités.
- Valider les tests complets sur Python 3.11, 3.12 et 3.13, le Builder Windows et les suites navigateur.

Aucun test n'est supprimé, ignoré ou rendu non bloquant. Aucun déploiement Vercel n'est déclenché par cette progression.
