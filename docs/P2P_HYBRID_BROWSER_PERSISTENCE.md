# Étude — persistance navigateur du runtime P2P

État : prototype IDBFS et reprise durable implémentés ; validation CI actuelle documentée dans la section du 17 décembre 2026.  
Date de création : 7 décembre 2026  
Runtime : Pyodide 314.0.7 dans un SharedWorker ; SQLite Python fichier-backed sous `/p2p-data/host.sqlite3`.

## Constat

Le système de fichiers Pyodide est en mémoire par défaut. Les fichiers y sont perdus au rechargement ou à la fermeture du runtime. La documentation Pyodide décrit le montage Emscripten `IDBFS` pour persister un répertoire dans IndexedDB et impose une synchronisation explicite via `FS.syncfs()`. Cette synchronisation est asynchrone.

Source : [Pyodide 314 — File system](https://pyodide.org/en/stable/usage/file-system.html)

## Candidat prioritaire : SQLite Python sur IDBFS

Le prototype conserve le moteur SQLite Python existant et ouvre la base dans un fichier sous un répertoire monté via IDBFS. `P2PHostRuntime` accepte un `database_path` configurable ; le mode mémoire reste le défaut pour les tests unitaires.

Séquence désormais implémentée dans le SharedWorker :
1. Charger Pyodide.
2. Créer le répertoire de données et monter `pyodide.FS.filesystems.IDBFS`.
3. Exécuter `FS.syncfs(true)` avant d'ouvrir la base, pour restaurer les données IndexedDB.
4. Ouvrir SQLite sur un chemin persistant et appliquer les migrations.
5. Sérialiser les commandes comme aujourd'hui.
6. Après chaque commande mutante, attendre `FS.syncfs(false)` avant de confirmer sa durabilité au client.
7. Si la synchronisation échoue, passer le runtime en état dégradé et refuser les nouvelles mutations tant que l'état n'est pas réconcilié.

Limites et vérifications encore nécessaires :
- compatibilité et cohérence SQLite avec IDBFS et le journal `DELETE` (WAL est volontairement évité) ;
- synchronisation des fichiers de base et éventuels fichiers de journal ;
- crash/fermeture brutale pendant une écriture ;
- quotas, refus IndexedDB, mode privé et effacement des données du site ;
- coût de la synchronisation par commande et par lot ;
- restauration/migrations depuis une base de version précédente ;
- comportement des navigateurs ciblés (Chromium, Firefox et Safari).

La documentation Pyodide précise que `syncfs()` est nécessaire pour pousser les changements vers IndexedDB. Une écriture SQLite en mémoire seule ne constitue donc pas une preuve de durabilité.

La reprise durable utilise la table `p2p_clients` dans la même base SQLite : identifiant client, identifiant joueur, empreinte SHA-256 du jeton, expiration et révocation. Le jeton brut n'est jamais stocké. Après validation, la reprise remplace le hash d'authentification interne du joueur et fait tourner le jeton de reprise ; le nouveau jeton n'est renvoyé qu'après la synchronisation IDBFS. La durée de validité est de 30 jours.

## Alternatives examinées

### OPFS via l'API File System Access

OPFS est disponible dans les workers et conçu pour des accès performants. Il est soumis aux quotas du navigateur et les données sont supprimées lorsque l'utilisateur efface les données du site.

Source : [MDN — Origin Private File System](https://developer.mozilla.org/en-US/docs/Web/API/File_System_API/Origin_private_file_system)

La fonction expérimentale `pyodide.mountNativeFS()` expose un répertoire choisi par l'utilisateur et documente actuellement une disponibilité limitée aux navigateurs Chromium. Ce n'est pas un bon socle multiplateforme par défaut pour ce projet.

Source : [Pyodide 314 — File system](https://pyodide.org/en/stable/usage/file-system.html)

### SQLite WASM et VFS OPFS

SQLite WASM fournit plusieurs VFS OPFS. Le VFS doit s'exécuter dans un worker ; le choix dépend notamment des besoins de concurrence et des en-têtes COOP/COEP. Cette solution utiliserait cependant un runtime SQLite WASM distinct de `sqlite3` Python, ce qui augmenterait le coût d'intégration et le risque de divergence.

Source : [SQLite WASM — Persistent Storage Options](https://sqlite.org/wasm/doc/trunk/persistence.md)

## Décision provisoire

Prototyper IDBFS avec SQLite Python, car cela préserve le moteur et l'adaptateur existants. Ne pas adopter définitivement cette option avant les tests de fermeture brutale, de cohérence transactionnelle, de quotas et de compatibilité navigateur.

Si IDBFS ne satisfait pas les exigences de durabilité ou de performance, comparer un backend SQLite WASM OPFS isolé derrière le même port de persistance, sans déplacer les règles métier dans JavaScript.

## Critères de validation

- [x] Le test `verify_p2p_host_worker.cjs` exécute des commandes via le SharedWorker, crée un nouveau contexte worker/Pyodide puis relit la révision de session depuis la base restaurée. Le test navigateur `verify_p2p_host_worker_browser.cjs` couvre désormais deux pages clientes réelles partageant un worker, puis la reprise des deux clients dans un nouveau worker.
- [x] Le test reprend également le client après le redémarrage, renouvelle le jeton et refuse sa réutilisation.
- [x] Le test couvre un échec de `syncfs(false)` et vérifie que le worker refuse ensuite les requêtes.
- [x] La CI complète valide les scénarios automatisés sur le HEAD `2d9b3abcc7f334645e77f5c233d3ce7715ad9001`.
- [x] Une interruption simulée pendant une transaction IndexedDB est refusée ; la restauration ne contient pas la mutation non durable et une reprise idempotente ajoute une seule session.
- [x] Une base SQLite fichier-backed issue de la migration historique 0001 est migrée jusqu'à la version 4, en conservant joueurs, reçus et données attendues.
- [x] Les erreurs de quota sont identifiées et bloquent les mutations non durables ; l'épuisement réel du quota navigateur reste à tester.
- [x] Les tests Playwright couvrent Chromium et Firefox, y compris deux clients simultanés et leur reprise après redémarrage. Safari reste non vérifié.
- [x] La synchronisation est exécutée dans le SharedWorker, hors du thread UI ; les latences de création et de reprise ainsi que l'estimation quota/usage sont journalisées par le test navigateur.

## Traitement des erreurs de quota — 8 décembre 2026

Le SharedWorker identifie désormais `QuotaExceededError` lors de la synchronisation IDBFS et retourne le code `storage_quota_exceeded`, distinct d'une indisponibilité générique. Il ne confirme pas la mutation et bloque les requêtes suivantes dans le runtime dégradé. Le test Node/Pyodide injecte cette erreur et vérifie que le code précis est conservé sur les requêtes suivantes.

Cette simulation valide le traitement de l'erreur, pas le comportement du navigateur lorsqu'un quota réel est atteint. Une validation réelle reste nécessaire pour les quotas, le mode privé et l'éviction.

## Sources complémentaires

- [Pyodide — Accessing Files Quick Reference](https://pyodide.org/en/stable/usage/accessing-files.html)
- [MDN — Storage quotas and eviction criteria](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria)


## Portée de la preuve actuelle

Le test Node utilise Pyodide réel et `fake-indexeddb` pour simuler la persistance IndexedDB entre deux contextes Pyodide indépendants. Il prouve le cycle de restauration et la reprise authentifiée au niveau du worker, mais ne remplace pas un test navigateur réel. Les scénarios de quota, mode privé, effacement des données du site, interruption pendant `syncfs` et compatibilité Firefox/Safari restent ouverts. Tant que ces contrôles ne sont pas exécutés, IDBFS demeure un choix de prototype et non une garantie de stockage durable universelle.


## Mise à jour — 8 décembre 2026

Le scénario navigateur réel couvre deux pages et deux joueurs sur le même SharedWorker. Il vérifie l'état partagé, les événements, la fermeture des ports, le redémarrage du worker et la reprise durable des deux clients avec rotation de leurs jetons. Il est exécuté par Playwright sous Chromium et Firefox. Les latences de création et de reprise ainsi que les estimations de stockage IndexedDB sont émises dans les logs du job UI.

Le test ne simule pas encore l'épuisement réel du quota du navigateur, une fermeture brutale au milieu d'une écriture SQLite, ni les migrations depuis plusieurs versions historiques. Safari n'est pas encore validé. Ces points restent des limites explicites du prototype.

## Mise à jour — 8 décembre 2026, couverture WebKit

Le parcours Playwright de persistance du SharedWorker est maintenant configuré pour Chromium, Firefox et WebKit. Pour chaque moteur, il utilise deux pages clientes, crée et rejoint une session, vérifie les événements et la révision partagés, ferme les ports, redémarre le worker et reprend les deux identités avec rotation des jetons. Il relève aussi `navigator.storage.estimate()` et, lorsque disponible, `navigator.storage.persisted()`.

WebKit constitue une vérification du moteur de rendu WebKit en CI Linux. Ce n'est pas une certification Safari sur macOS ou iOS. Le test ne force pas l'épuisement réel du quota : l'erreur `QuotaExceededError` reste injectée dans le test Node/Pyodide.


## Sortie d'implémentation — 9 décembre 2026

L'adaptateur IDBFS, le cycle d'ouverture/restauration, la synchronisation après mutation, la reprise durable, la rotation des jetons, les erreurs de stockage et le passage en mode dégradé sont implémentés. Le parcours de deux clients et de reprise après redémarrage est exécuté par les tests navigateur Chromium, Firefox et WebKit de la CI.

Il ne reste que les validations complémentaires : campagne complète sur le HEAD final, vérification des scénarios de quota et d'interruption, migrations sur des bases historiques et validation Safari natif si cet environnement est disponible. L'épuisement réel du quota et la coupure physique arbitraire ne doivent pas être annoncés comme prouvés par les simulations d'erreur.


## Validation CI — 10 décembre 2026

La CI complète est verte sur le HEAD `2d9b3abcc7f334645e77f5c233d3ce7715ad9001`. Le test Node/Pyodide interrompt une transaction IndexedDB pendant `syncfs`, vérifie le refus de la mutation, restaure le stockage dans un nouveau runtime et confirme que la reprise idempotente ne crée qu'une seule session. Un test SQLite fichier-backed part d'une base historique en version 1 et vérifie la migration jusqu'à la version 4 avec conservation des données. Ces scénarios ne démontrent ni une saturation réelle du quota ni Safari natif.


## État vérifié sur la branche P2P — 16 décembre 2026

Le workflow `Tests du moteur et du POC` du HEAD `a4e58265f48e446ec4fa7db0f77adc31c07ba5a2` a exécuté avec succès la suite UI `p2p`, qui lance les scénarios Node/Pyodide et le parcours navigateur sous Chromium, Firefox et WebKit. Le workflow `Performance du moteur` a également réussi le benchmark Pyodide/SharedWorker et la comparaison avec le runtime Python natif.

Cette validation confirme le comportement automatisé sur les navigateurs de CI ; elle ne transforme pas les simulations en preuve d'une conservation garantie des données sur un appareil réel.

### Limite explicite sur la persistance du navigateur

Le test relève `navigator.storage.persisted()` et `navigator.storage.estimate()`, mais ne demande pas l'octroi de persistance avec `navigator.storage.persist()`. Le rapport du benchmark observé indique `storagePersistenceGranted: false`. Le runtime ne doit donc pas présenter IDBFS comme protégé contre l'éviction du navigateur.

L'appel à `StorageManager.persist()` doit être conçu comme une demande explicite depuis le contexte de page, avec une explication à l'utilisateur et un résultat observable ; il ne doit pas être ajouté automatiquement au démarrage du SharedWorker ni être traité comme une garantie universelle. Il faut encore décider du parcours produit et vérifier le comportement dans les navigateurs cibles.

Restent non démontrés : saturation réelle du quota, éviction effective, effacement des données du site, mode privé, coupure physique arbitraire pendant une synchronisation, et Safari natif sur macOS/iOS. IDBFS reste donc un prototype persistant soumis aux politiques du navigateur, pas une sauvegarde durable garantie.


## Demande explicite de protection du stockage — 16 décembre 2026

Le menu Options expose maintenant une action utilisateur « Demander la protection du stockage ». L'action appelle `navigator.storage.persist()` directement depuis le clic, puis lit `persisted()` et `estimate()`. Le résultat distingue API indisponible, autorisation refusée et autorisation accordée ; l'interface ne présente pas l'autorisation comme une sauvegarde et recommande toujours l'export régulier.

Le test Node `test/e2e/node/verify_browser_storage.cjs` couvre l'octroi, le refus, l'absence d'API et les informations de quota. Il est ajouté à la suite UI de la CI.

**Limite :** l'octroi réel dépend du navigateur, de l'origine et de sa politique. Il ne peut pas être forcé par un test automatisé sans simuler l'API ; le résultat réel doit être vérifié après clic dans chaque navigateur cible. L'autorisation ne protège pas contre l'effacement volontaire des données du site, la panne matérielle ou la corruption.


## État actuel — 17 décembre 2026

La demande explicite de protection navigateur décrite ci-dessus est désormais implémentée dans Options. Les sections antérieures qui indiquent que `navigator.storage.persist()` n'est pas encore demandé décrivent l'état historique du 16 décembre avant ce changement ; elles sont remplacées par cette section.

### Validation de référence

Le workflow « Performance du moteur », run [50056909480](https://github.com/dasbap/jeux_RPG/actions/runs/50056909480), a terminé avec succès les comparaisons Python natif / Pyodide SharedWorker pour 2, 4 et 8 clients. Chaque comparaison valide 12 ticks, la même graine et les mêmes actions, les mêmes comptes de sessions/entités et la révision 4 → 16. Le p95 CPU Pyodide par session est respectivement de 19,2 ms, 20,5 ms et 18,45 ms, sous le budget de 100 ms/session/tick. Les reprises après redémarrage du worker et la restauration des révisions sont vérifiées pour les clients du scénario.

Le workflow « Tests du moteur et du POC » du HEAD code `f4177304601517ab0f4d6159193d07d914d5e947` passe les scénarios P2P sur Chromium, Firefox et WebKit, ainsi que les tests Node/Pyodide. Le test de stockage navigateur couvre explicitement l'octroi, le refus, l'absence d'API et les informations de quota. Le test de panne injectée couvre `QuotaExceededError` et le refus des mutations suivantes en état dégradé.

### Résultat de persistance du runner

Le rapport Chromium de CI indique `storagePersistenceGranted: false`. Cela signifie que le navigateur n'a pas accordé la protection contre l'éviction dans cet environnement. L'application doit donc conserver le message de refus et recommander l'export ; elle ne doit pas présenter IDBFS comme une sauvegarde durable garantie.

### Limites terrain non couvertes par la clôture du prototype

L'épuisement réel du quota, l'éviction effective, le mode privé, l'effacement volontaire des données du site, une coupure physique arbitraire pendant une synchronisation et Safari natif macOS/iOS exigent un environnement réel. WebKit sous Linux et les API simulées ne sont pas une preuve de ces comportements. Le runtime serveur reste le chemin de repli ; aucun déploiement ni activation en production n'est autorisé par cette validation.


## Validation sur le HEAD final de la PR #131 — 17 décembre 2026

**HEAD :** `70fc3be05b2bb13778fa69f25a8bcd51c9cb5931`. **Workflow Performance :** [run 50061376453](https://github.com/dasbap/jeux_RPG/actions/runs/50061376453), artefact `performance`.

Les cinq workflows du HEAD sont verts : Lint, Installation, Client Windows, Tests moteur/POC et Performance. Les rapports natif/Pyodide couvrent 2, 4 et 8 clients, avec 1, 2 et 4 sessions, 5, 10 et 20 entités, 12 ticks et révisions 4 → 16. Le p95 CPU Pyodide par session est de 24,80 / 21,20 / 18,85 ms ; le p95 mural est de 30,30 / 48,40 / 80,20 ms. Tous respectent le budget de 100 ms CPU par session/tick. Les horloges CPU natives et Pyodide étant différentes, les comparaisons CPU restent indicatives.

Les tests automatisés couvrent la fermeture des ports/pages, la reprise après redémarrage du SharedWorker, la rotation et la réutilisation refusée des jetons, les échecs de synchronisation, le quota injecté et l'indisponibilité de restauration simulée. La restauration depuis un nouveau runtime confirme que l'inscription refusée n'a pas été persistée.

**Limites terrain :** aucun test n'a provoqué une saturation physique du quota IndexedDB ni une éviction réelle. Le mode privé, l'effacement des données du site et Safari natif macOS/iOS restent à vérifier sur appareils réels. WebKit CI ne vaut pas validation Safari. La demande de persistance navigateur peut être refusée ; l'export et le runtime serveur restent nécessaires comme solutions de repli.

Les validations du HEAD `f417730` mentionnées plus haut sont historiques ; cette section est la référence pour `70fc3be05b2bb13778fa69f25a8bcd51c9cb5931`. Aucun déploiement ni activation en production n'a été effectué.


## Validation des restaurations P2P — 17 décembre 2026

Le schéma SQLite commun reste en version 4. La table `tutorials` reste inchangée ; le runtime P2P initialise séparément la table latérale `p2p_tutorial_versions` et la table de clients `p2p_clients`. Le format de snapshot courant est la version 1. Les lignes historiques non versionnées sont traitées comme version 0 : elles ne sont promues en version 1 qu'après validation complète, dans une transaction qui ne réécrit pas le JSON. Les versions inconnues, les données mal formées, les champs fondamentaux manquants et les valeurs numériques non finies sont refusés sans écrasement.

La validation stricte est activée uniquement dans `P2PHostRuntime`. Le `SQLiteSimulationStore` du `GameService` ordinaire conserve le mode historique par défaut afin de ne pas modifier la restauration du mode solo.

Les enregistrements de reprise P2P sont contrôlés à la lecture. Une corruption entraîne une réponse `503 host_storage_unavailable`. Le chargement du snapshot et la rotation du jeton de reprise restent dans la même transaction : un refus de restauration annule la rotation et conserve les données originales.

La spécification et les limites sont détaillées dans [P2P_PERSISTED_RESTORE_VALIDATION.md](P2P_PERSISTED_RESTORE_VALIDATION.md). Les tests automatisés prouvent les refus et les rollbacks SQLite ; ils ne fournissent pas de mécanisme de réparation des données déjà corrompues. Une copie de sauvegarde préalable reste nécessaire pour toute intervention manuelle.


## Versionnement isolé des snapshots P2P — 17 décembre 2026

Le versionnement des snapshots est stocké dans la table latérale `p2p_tutorial_versions`, initialisée par `SQLiteSimulationStore.ensure_schema()`. La table historique `tutorials` reste strictement inchangée : les imports/exports de sauvegardes solo qui utilisent son schéma à deux colonnes conservent leur compatibilité. Le chemin `GameService` ordinaire ne crée ni ne consulte la table latérale ; seul `P2PHostRuntime` active la validation stricte.
