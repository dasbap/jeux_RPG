# Cloudflare D1 — production et outils de recette

La production utilise **Cloudflare D1 en UE depuis le 6 novembre 2026**.
Le [rapport de bascule](../docs/D1_PRODUCTION.md) conserve les preuves du
transfert et de la restauration. L’[architecture actuelle](../docs/ARCHITECTURE.md)
distingue production D1, serveur local SQLite et solo hors ligne.

## Fichiers et protocole

- `d1-worker.mjs` : Worker privé, authentification serveur par jeton, lectures
  cohérentes et sauvegardes atomiques via D1 `batch()`.
- `0004_fence_guard.sql` : triggers obligatoires contre les générations de
  moteur périmées.
- `../jeuxRPG/multiplayer/migrations/0005_p2p_signals.sql` : file persistante
  de signalisation WebRTC, incluse dans les snapshots et transactions runtime.
- `wrangler.production.json` et `wrangler.preview.json` : bindings et cibles
  distinctes. Ne pas confondre une recette et la base des joueurs.
- `wrangler.oracle-test.json` : Worker dédié au moteur mono-instance, lié à
  l'ancienne base fictive vide `jeux-rpg-preview`. La cible `preview` ci-dessus
  contient des comptes importés et ne doit pas servir aux tests de charge.
- `../jeuxRPG/multiplayer/d1_client.py` : adaptateur HTTP Python appelé par le
  moteur pour charger et persister ses lots.

Les opérations sont `health`, `read_snapshot`, `load_snapshot`, `claim_snapshot` et
`persist_checkpoint`. Le Worker n’expose ni migration de schéma ni SQL
arbitraire. Les sauvegardes sont bornées à 1000 changements par lot et la
taille de la requête est contrôlée par le Worker (seuil de 2 000 000 pour
le Content-Length et la longueur du texte reçu). Un refus
ne déclenche aucun retour automatique vers Turso.

## Configuration

```text
RPG_DATABASE_BACKEND=d1
RPG_D1_WORKER_URL=https://<worker-prive>.workers.dev
RPG_D1_SERVICE_TOKEN=<secret-identique-au-Worker>
```

Ces paramètres sont côté serveur, avec Redis et les autres variables décrites
dans [VERCEL.md](../docs/VERCEL.md). L’absence de sélection explicite garde
encore le défaut historique Turso dans le code ; toujours définir `d1` pour
un environnement D1. Le client du joueur ne reçoit aucun secret de service.

## Recette sur une base isolée

Les outils sont disponibles dans `master` ; aucune branche de migration
supplémentaire n’est nécessaire. La procédure et les résultats datés sont
dans [D1_PREPRODUCTION.md](../docs/D1_PREPRODUCTION.md).

`python -m scripts.deploy_d1_preview` utilise la connexion Wrangler locale
pour préparer une préproduction. L’initialisation applique les cinq migrations
du jeu, la version de schéma 5 et les triggers de génération. Le Worker de cette
branche exige le schéma version 5. Le script de préproduction ne migre pas une
base D1 existante ni la production : une base existante doit être sauvegardée,
inspectée et migrée de façon contrôlée avant tout déploiement du Worker mis à jour.
Aucun déploiement ni changement de schéma distant n'est exécuté par la PR #159.

`python test/checks/verify_d1_preview.py --env-file .data/d1-migration/preview.env`
crée des données fictives et exige une base ne contenant que des métadonnées.
Ne pas l’exécuter sur la production ni sur une cible contenant des comptes
importés. Pour comparer un import existant en lecture seule :

```powershell
python test/checks/verify_d1_import.py SOURCE --env-file ENV_D1
```

Les fichiers d’environnement, SQL privés, exports et clés de chiffrement
restent hors Git. Un export ponctuel n’est pas une synchronisation continue.

## Tests locaux sans accès Cloudflare

```powershell
python -m pytest test/persistence/test_d1_client.py test/persistence/test_d1_import.py -q
node test/e2e/node/verify_d1_worker.mjs
```

Le test du Worker utilise Node 24, SQLite local et un binding D1 simulé.
Il couvre notamment les clés étrangères, le rejet d’une génération périmée
et le rollback des lots invalides. Il ne certifie ni le service distant ni
les quotas réels.

## Charge du moteur transactionnel

`test/checks/verify_d1_load.py` utilise plusieurs coordinateurs Python indépendants
et un vrai Worker/D1 dédié, nommé `jeux-rpg-load-test-AAAAMMJJ`. Il refuse les
cibles de production, les préproductions historiques et toute base contenant
déjà des données. Les comptes sont fictifs, la préparation est exclue des
mesures et le nettoyage des tables est vérifié après l'essai.

```powershell
python test/checks/verify_d1_load.py --env-file .data/d1-load/runtime.env --users 40 --instances 4 --rounds 3 --output .data/d1-load/report.json
```

Le test mesure une rafale de lectures d'état et de commandes `stop_move`. Il
s'arrête au délai client de 30 secondes, attend les transactions déjà envoyées
avant le nettoyage, puis vérifie la reprise depuis les données D1 confirmées.
Les volumes correspondent au JSON UTF-8 des réponses, hors en-têtes HTTP.

Les [mesures du 25 novembre 2026](../docs/audit-20261125/d1-load.json)
comparent une aventure à quarante sur quatre coordinateurs. Elles incluent le
réseau du poste local et son environnement de test partagé ; elles ne mesurent
pas les WebSockets Vercel ni l'affichage chez les autres clients. La rafale à
40 dépasse le délai client : cette capacité reste à valider après réduction
du volume des snapshots globaux.

## Sauvegardes et ancien export Turso

La publication `prod` sauvegarde le backend configuré, actuellement D1,
vérifie sa restauration et conserve l’archive chiffrée trente jours dans
GitHub Actions. Le Worker doit être déployé séparément avec le binding et le
secret correspondant à la cible choisie.

`export-turso-d1.yml` est un outil historique manuel sur `master`, pas le
workflow de sauvegarde courant de D1. Sans option de gel ou de restauration
de génération, l’export de la source Turso est en lecture seule puis chiffré
avec age ; l’artefact est conservé sept jours. Les options `freeze_writes`
et `restore_fence` modifient le verrou de la source : le workflow entier ne
doit donc pas être présenté comme toujours sans écriture.

Turso reste une source verrouillée. Après les écritures de joueurs sur D1,
ne pas utiliser `restore_fence` pour réactiver l’ancienne base : la progression
D1 doit d’abord être préservée. Voir la [procédure de récupération](../docs/D1_PRODUCTION.md#exploitation-et-récupération).
