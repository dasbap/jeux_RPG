# Étude — persistance navigateur du runtime P2P

État : étude préparatoire, aucun changement de stockage activé à ce stade.  
Date : 7 décembre 2026  
Runtime actuel : Pyodide 314.0.7 dans un SharedWorker ; SQLite Python `:memory:`.

## Constat

Le système de fichiers Pyodide est en mémoire par défaut. Les fichiers y sont perdus au rechargement ou à la fermeture du runtime. La documentation Pyodide décrit le montage Emscripten `IDBFS` pour persister un répertoire dans IndexedDB et impose une synchronisation explicite via `FS.syncfs()`. Cette synchronisation est asynchrone.

Source : [Pyodide 314 — File system](https://pyodide.org/en/stable/usage/file-system.html)

## Candidat prioritaire : SQLite Python sur IDBFS

Le candidat le moins intrusif est de conserver le moteur SQLite Python existant et de remplacer la base `:memory:` par un fichier dans un répertoire monté via IDBFS.

Séquence envisagée dans le SharedWorker :
1. Charger Pyodide.
2. Créer le répertoire de données et monter `pyodide.FS.filesystems.IDBFS`.
3. Exécuter `FS.syncfs(true)` avant d'ouvrir la base, pour restaurer les données IndexedDB.
4. Ouvrir SQLite sur un chemin persistant et appliquer les migrations.
5. Sérialiser les commandes comme aujourd'hui.
6. Après chaque commande mutante, attendre `FS.syncfs(false)` avant de confirmer sa durabilité au client.
7. Si la synchronisation échoue, passer le runtime en état dégradé et refuser les nouvelles mutations tant que l'état n'est pas réconcilié.

Points à vérifier expérimentalement :
- comportement SQLite avec IDBFS et le journal transactionnel ;
- synchronisation des fichiers de base et éventuels fichiers de journal ;
- crash/fermeture brutale pendant une écriture ;
- quotas, refus IndexedDB, mode privé et effacement des données du site ;
- coût de la synchronisation par commande et par lot ;
- restauration/migrations depuis une base de version précédente ;
- comportement des navigateurs ciblés (Chromium, Firefox et Safari).

La documentation Pyodide précise que `syncfs()` est nécessaire pour pousser les changements vers IndexedDB. Une écriture SQLite en mémoire seule ne constitue donc pas une preuve de durabilité.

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

- [ ] Le test ferme complètement le SharedWorker puis en crée un nouveau.
- [ ] Une session et sa révision sont restaurées sans perte.
- [ ] Une interruption simulée pendant la synchronisation ne produit pas de base partiellement acceptée.
- [ ] Les migrations sont exécutées avant l'ouverture aux clients.
- [ ] Les erreurs/quota de stockage sont visibles et bloquent les mutations non durables.
- [ ] Les tests couvrent au minimum Chromium et Firefox ; Safari est vérifié ou explicitement déclaré non pris en charge.
- [ ] La synchronisation ne bloque pas le thread UI et sa latence est mesurée.

## Sources complémentaires

- [Pyodide — Accessing Files Quick Reference](https://pyodide.org/en/stable/usage/accessing-files.html)
- [MDN — Storage quotas and eviction criteria](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria)
