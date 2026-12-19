# Validation technique de la documentation — 17 décembre 2026

**Dépôt :** `dasbap/jeux_RPG`  
**Branche :** `docs/audit-transversal-20261217`  
**HEAD de départ :** `d9452deb1c5f5d612e6b5104da269142071cee2d`  
**Portée :** procédures et exemples de la documentation Markdown présents dans l'arbre Git courant.

## Inventaire reproductible

L'arbre Git récursif au HEAD de départ contient 1 161 blobs et n'est pas tronqué. Le comptage des chemins terminés par `.md` donne 170 fichiers à cette révision. Le présent rapport ajoute ensuite un nouveau Markdown, ce qui porte le total du nouveau HEAD à 171 :

| Périmètre | Fichiers |
|---|---:|
| Racine | 7 |
| `.agents/` | 52 |
| `docs/` | 104 |
| Autres répertoires | 7 |
| **Total courant** | **170** |

Le relevé antérieur au SHA `d87fba091a4125eca0cb874bceaf67d4552802f6` comptait 172 fichiers. La fusion de `master` dans cette branche a supprimé `docs/CLI.md` et `docs/AUDIT_DOCUMENTATION_20261217.md`. Ces deux fichiers ne font donc pas partie des 170 chemins de l'arbre actuel. L'ancien guide CLI contenait notamment la commande `python -m jeuxRPG.cli`, qui n'est pas un point d'entrée exécutable : le module définit `main()` sans l'appeler sous `__main__`, et `pyproject.toml` ne déclare pas de script console CLI.

La PR #158 couvre des README de répertoires, des docstrings d'API et plusieurs fichiers documentaires associés. Ses fichiers restent hors modification dans cette mission. Les contrôles de cette PR sont consultés en lecture seule lorsqu'ils sont pertinents.

## Matrice des procédures contrôlées

| Procédure / document | Confrontation technique | Statut | Limite / action |
|---|---|---|---|
| Réparation d'une sauvegarde solo — `docs/SAUVEGARDE_SOLO_CACHE.md` | `scripts/repair_solo_save.py` compare les tables `players`, `browser_characters`, `browser_settings` et `tutorials`. | Échouée, correction documentaire intégrée | Le texte indiquait « aventures » ; il indique maintenant « tutoriels ». L'exécution sur une vraie sauvegarde reste non vérifiable ici. |
| Publication Vercel — `docs/VERCEL.md` | `.github/workflows/deploy-vercel.yml` déclare `workflow_dispatch` et limite les jobs à `refs/heads/prod`. Aucun déclencheur `push` n'est déclaré. | Échouée, correction documentaire intégrée | Le texte indique maintenant un déclenchement manuel sur `prod`. Aucune publication réelle n'a été lancée. |
| Prévisualisation Vercel — `docs/VERCEL.md` | `.github/workflows/vercel-preview.yml` utilise `workflow_dispatch` et conditionne le déploiement à `VERCEL_PREVIEW_ENABLED == '1'`. | Vérifiée statiquement | Le déploiement distant exige les secrets de l'environnement Preview ; il n'a pas été lancé. |
| Transactions D1 — `docs/VERCEL.md`, `docs/ARCHITECTURE.md` | `cloudflare/d1-worker.mjs` expose `runtime_snapshot` et `commit_runtime`, avec authentification par `RPG_D1_SERVICE_TOKEN`. | Vérifiée statiquement | Le Worker distant et sa configuration de production n'ont pas été sollicités. |
| Client Windows — `docs/CLIENT_WINDOWS.md` | `build-client.cmd` délègue à `build-distribution.cmd windows` ; `scripts/build-docker.sh` accepte la cible `windows` et requiert Docker. | Vérifiée statiquement | Le build portable complet n'a pas été lancé dans cet environnement. Le job Windows CI a seulement validé l'installation et le point d'entrée serveur documenté dans son scénario. |
| Pack Blender — `docs/BLENDER_MODELS.md` | Les options `--output`, `--only`, `--render` existent dans `scripts/blender_rpg_pack.py` ; `--directory`, `--motion`, `--frames` existent dans `scripts/blender_rpg_preview.py`. | Vérifiée statiquement | Pas d'exécution Blender : runtime portable, catalogue source et rendu nécessaires. |
| Transfert en ligne vers solo — `docs/TRANSFERT_ONLINE_SOLO.md` | La procédure dépend d'une session de compte, du transport API et du runtime Pyodide. | Non vérifiable | Aucun compte de test ni Worker D1 de recette n'a été utilisé pendant cet audit. |
| Sauvegarde / restauration D1 de production — `docs/VERCEL.md` | La procédure dépend des secrets GitHub/Vercel, de la clé age et d'une base D1 cible. | Non vérifiable | Aucune sauvegarde, restauration ni mutation de production n'a été lancée. |
| Point d'entrée CLI — `main.py`, `jeuxRPG/cli.py`, `pyproject.toml` | `main.py --interactive` sélectionne le CLI ; le module `jeuxRPG.cli` seul ne lance pas `main()`. | Correction documentaire et test ajoutés | Le test exécute le parseur via `python main.py --interactive --help` dans la CI du nouveau HEAD. |

« Vérifiée statiquement » signifie que le texte a été confronté aux signatures, options, chemins ou workflows présents au HEAD ; cela ne signifie pas que la procédure complète a été exécutée.

## Corrections et tests ajoutés

- Correction de la liste des données comparées par la réparation de sauvegarde.
- Correction du déclencheur de publication Vercel : lancement manuel seulement.
- Ajout du mode CLI au tableau des modes de `docs/ARCHITECTURE.md`, avec son vrai point d'entrée et ses limites de dispatch.
- Ajout de `test/docs/test_documentation_contracts.py` pour faire échouer la suite si les deux affirmations corrigées divergent de nouveau du script ou du workflow, et pour exécuter le parseur CLI par le répartiteur racine.

Aucun comportement applicatif n'a été modifié. Aucun test n'a été ignoré, désactivé ou assoupli. Aucun README de répertoire ni docstring d'API de la PR #158 n'a été modifié.

## Commandes réellement exécutées et preuves disponibles

Les commandes ci-dessous proviennent des journaux GitHub Actions associés au contrôle de la PR #157 lancé sur le commit de fusion de test `b38f73c1816925e0349735210db8249942eace26`, dont l'arbre correspond au HEAD de branche `d9452deb1c5f5d612e6b5104da269142071cee2d` :

| Commande CI observée | Résultat |
|---|---|
| `python -m compileall -q jeuxRPG main.py app.py scripts` | Réussie |
| `python -m ruff check jeuxRPG scripts test` | Réussie |
| `python -m ruff format --check jeuxRPG scripts test` | Réussie |
| `python -m pip install -c constraints.txt '.[test]'` | Réussie |
| `python -m pytest -m performance --junitxml=performance.xml -o junit_family=legacy` | Réussie |
| `python -m build` puis installation de la wheel dans un venv temporaire | Réussies |
| `/tmp/rpg-install/bin/jeux-rpg --help` et test de création d'une session `GameService` | Réussis |
| `python -m venv venv` sur Windows | Réussie |
| `.\venv\Scripts\python.exe -m pip install -c constraints.txt -r requirements.txt` | Réussie |
| `.\venv\Scripts\python.exe main.py --help` | Réussie |

Exécutions associées au HEAD de référence :

- Lint et syntaxe : [50100261580](https://github.com/dasbap/jeux_RPG/actions/runs/50100261580)
- Installation et lancement : [50100261688](https://github.com/dasbap/jeux_RPG/actions/runs/50100261688)
- Performance du moteur : [50100261592](https://github.com/dasbap/jeux_RPG/actions/runs/50100261592)
- Tests du moteur et du POC : [50100261579](https://github.com/dasbap/jeux_RPG/actions/runs/50100261579)

Les quatre workflows sont verts sur ce contrôle antérieur aux corrections de cette mission. Ils ne valident pas encore les nouveaux tests et les nouveaux textes.

## Éléments non exécutés / non vérifiables

- La commande `python -m scripts.repair_solo_save source.sqlite3 copie-reparee.sqlite3` n'a pas été lancée : aucun fichier source de sauvegarde solo de test n'est disponible ici.
- Les commandes Blender n'ont pas été lancées : aucun runtime Blender portable ni catalogue complet n'est installé dans l'environnement courant.
- Le build Windows Docker n'a pas été lancé : Docker Desktop et l'environnement de construction requis ne sont pas disponibles ici.
- Les déploiements Vercel Preview/Production et les procédures de sauvegarde/restauration D1 n'ont pas été lancés : aucun secret ni accès de mutation n'a été utilisé.
- Le transfert en ligne vers solo n'a pas été rejoué sur un compte et un Worker de recette.
- L'environnement de travail local ne dispose pas d'un checkout du dépôt ni d'un accès réseau GitHub. Les commandes de projet listées ci-dessus sont prouvées par les logs CI, pas par une exécution locale de cette session.

## État de l'audit

L'inventaire des chemins est vérifié. Les écarts documentaires confirmés ci-dessus sont corrigés et couverts par des tests. La revue technique exhaustive des 170 fichiers, de chaque bloc de code, de chaque import/signature, de tous les liens et de toutes les procédures n'est pas terminée. Les éléments marqués non vérifiables restent explicitement ouverts. La validation CI du nouveau HEAD est requise avant de conclure.


## État après corrections — nouveau HEAD

Nouveau HEAD après le commit documentaire initial : `5ff60b04ce27438c4eb6dbce4d6144b80a40aacf`. Un commit de suivi corrige l'assertion du test de déclenchement YAML et finalise son formatage. Aucun run CI n'est encore associé au HEAD courant au moment de la rédaction. Les quatre workflows verts listés plus haut valident uniquement l'arbre précédent, identique à l'arbre du commit de fusion de test ; ils ne valident pas les changements de cette mission. Le test `test/docs/test_documentation_contracts.py` doit encore être exécuté par la CI du HEAD courant.


## Correction du premier contrôle CI — 17 décembre 2026

Le contrôle Lint du HEAD `36516ffd7ada0abaa6737862ae751dad67b18534` a détecté uniquement un ordre d'import non conforme dans le nouveau test documentaire (`I001`). Le contrôle de formatage avait déjà été corrigé dans les commits précédents. Le groupe d'import a été réorganisé selon Ruff, sans correction automatique, sans suppression de règle et sans neutralisation de test. La CI doit être relue sur le HEAD suivant avant de conclure.


## Recontrôle du lint — HEAD `85722c90a1960c353dce308efab5a6098d639185`

Le journal Lint du HEAD précédent signalait l'ordre des imports du nouveau test. Le test a été réordonné et le rapport de suivi mis à jour. Aucun run n'est encore remonté pour ce HEAD au moment de ce relevé ; le résultat du correctif reste donc à confirmer par une nouvelle exécution CI.


Le contrôle Lint du HEAD `85722c90a1960c353dce308efab5a6098d639185` a encore signalé `I001` sur le groupe d'import du test. Pour supprimer toute ambiguïté de tri entre imports directs et imports `from`, le test utilise désormais uniquement des imports de modules, triés alphabétiquement. Cette correction reste à confirmer par la CI du HEAD qui la contient.


## Dernière correction du contrôle Ruff — HEAD `8ec2522d2ad9ff6cff690624af71ddd000dd6e10`

Le test documentaire utilise maintenant uniquement des imports de modules standard, triés alphabétiquement, afin d'éviter l'ambiguïté d'ordre entre imports directs et imports `from`. Ce commit n'a pas encore de résultat CI associé au moment du relevé. La vérification Lint et la suite de tests doivent confirmer ce dernier état.


Le contrôle Lint du HEAD `c1f302d4276e39ec77e912fe984d7a8c4c876059` a ensuite précisé que le groupe d'import conservait une ligne vide excédentaire avant la constante de module. Le fichier est ramené à une seule ligne vide après les imports. Ce correctif doit encore passer le contrôle Lint du HEAD qui le contient.



## Synchronisation et correction du contrat YAML — 18 décembre 2026

### Synchronisation

La branche a été synchronisée avec `master` par un commit de fusion. Les deux commits intégrés depuis la base précédente sont :

- `936aab83bbac21b35503a2e99afea83f76f59a9b` — Builder IA (#141), code, tests et documentation.
- `85531c9a57bccf1b15f22f3b782904a3bb2697b6` — instrumentation et contrôles de performance (#161).

Aucun conflit n'a été détecté dans les cinq chemins propres à cette PR. La comparaison après synchronisation indique 32 commits en avance et aucun en retard sur `master`. Les changements fonctionnels déjà présents dans ces commits de `master` sont intégrés tels quels ; cette PR n'ajoute aucune modification fonctionnelle au jeu.

### Contrat de publication Vercel

Le test précédent comparait des lignes exactes et omettait le caractère `:` de la clé YAML `workflow_dispatch:`. Il a été remplacé par une vérification des clés d'événement de la section supérieure `on:` : le test exige exactement `workflow_dispatch` et échoue si un déclencheur supplémentaire tel que `push` est ajouté. Les assertions documentaires sur le lancement manuel et l'absence de publication à chaque push sont conservées.

Le workflow contrôlé au HEAD de synchronisation contient `on:` puis `workflow_dispatch:`, et ses deux jobs sont conditionnés à `refs/heads/prod`. Le test ne modifie pas le workflow de production et ne déclenche aucun déploiement.

### Inventaire Git après synchronisation

Au HEAD de code `d2f44cc522a9b70abe00ad6d5d0c1bedc4944ce0`, l'arbre récursif contient 1 341 entrées et n'est pas tronqué. Le comptage exact est de **172 fichiers Markdown** :

| Périmètre | Fichiers |
|---|---:|
| Racine | 7 |
| `.agents/` | 52 |
| `docs/` | 106 |
| Autres répertoires | 7 |
| **Total** | **172** |

L'écart avec le relevé précédent de 171 correspond à l'intégration de la documentation Builder IA de `master`. Aucun doublon exact de contenu Markdown (même blob Git) n'a été trouvé dans cet inventaire. Ce contrôle de doublons exacts ne détecte pas les répétitions sémantiques entre documents.

### Contrôles documentaires réalisés

- README, architecture, état documentaire, procédures Vercel/D1, client Windows, distribution, tests et nouveau guide Builder IA confrontés aux workflows et fichiers référencés.
- Concordance des tables de réparation de sauvegarde vérifiée contre `scripts/repair_solo_save.py`.
- Point d'entrée CLI confronté à `main.py`, `jeuxRPG/cli.py` et `pyproject.toml`.
- Contrat de déclenchement de production vérifié contre `.github/workflows/deploy-vercel.yml`.
- Les workflows Installation, Lint, Performance et Tests moteur/POC sont déclenchés sur le SHA de validation ; leurs résultats doivent être lus sur le SHA final, pas repris depuis un ancien commit.

### Limites maintenues

L'inventaire des 172 chemins est exhaustif au sens de l'arbre Git, mais la revue sémantique complète de chacun des 172 fichiers, la vérification de chaque URL externe et de chaque référence à une issue/PR, ainsi que l'élimination de tous les doublons conceptuels ne sont pas certifiées. Les procédures Blender, build Docker multi-plateforme, déploiement Vercel, sauvegarde/restauration D1 et transfert avec compte de recette nécessitent leurs environnements, secrets ou données dédiés ; elles ne sont pas exécutées ici. Aucun déploiement ni changement de données de production n'a été lancé.

Les anciennes sections ci-dessus restent des traces datées de leurs HEAD respectifs. Le présent relevé les complète et ne transforme pas leurs résultats historiques en résultats du HEAD courant.


## Contrôle documentaire complémentaire — 19 décembre 2026

**Révision de départ contrôlée :** `4a3f0526d69418dfdbda7e6ea4973f9f2966af15`  
**Arbre Git :** 1 341 entrées, non tronqué. **172 fichiers Markdown** : 7 à la racine, 52 sous `.agents/`, 106 sous `docs/` et 7 dans les autres répertoires.

### Liens locaux et références GitHub

Les contenus des 172 Markdown ont été récupérés depuis leurs blobs Git et passés dans un contrôle des liens Markdown relatifs. Les blocs de code et le code inline ont été exclus pour ne pas interpréter les exemples comme des liens actifs.

Corrections effectuées dans cette passe :

- `docs/BUILDER_GUIDE.md` : le lien du catalogue de cartes pointe maintenant vers `jeuxRPG/maps/README.md`.
- `jeuxRPG/maps/README.md` : le lien vers le guide du Builder pointe maintenant vers `docs/BUILDER_GUIDE.md`.
- `docs/ORACLE_MIGRATION.md` et `docs/ORACLE_OPERATIONS.md` : les liens vers les deux exemples de secrets supprimés avec `deploy/oracle` ont été remplacés par des avis d'archive.
- `docs/audit-20261128/RECHECK_NORMALISATION.md` : la référence au skill absent `rpg-normalisation` a été remplacée par une explication historique et un lien vers le skill documentaire actuellement versionné.
- `docs/audit-20261009/DEPLOYMENT_SETUP.md` : l'URI `skill://` non navigable a été décrite comme une compétence externe à l'arbre Git.

Les références GitHub relevées dans les documents ont été vérifiées par lecture des ressources correspondantes : les PR historiques citées existent, et les issues P2P citées existent. Les états ouverts/fermés restent ceux observés lors du contrôle, pas des statuts figés dans les archives.

Un test de régression `test_all_markdown_local_links_resolve` a été ajouté à `test/docs/test_documentation_contracts.py`. Il contrôle les chemins locaux de tous les Markdown suivis, ignore les blocs et spans de code, refuse les chemins sortant du dépôt et sera exécuté par la CI du HEAD final.

### Contradictions de procédures corrigées

La confrontation de `docs/VERCEL.md` avec les workflows et le script de contrôle a révélé trois affirmations obsolètes :

- Le workflow Preview ne se déclenche pas sur chaque PR : `.github/workflows/vercel-preview.yml` déclare uniquement `workflow_dispatch`.
- Le workflow de production présent sur `master` déclare uniquement `workflow_dispatch` ; une fusion de `master` vers `prod` ne le lance pas automatiquement.
- Le contrôle de publication attend neuf contextes, dont les trois versions Python, et non « huit contrôles et d1-worker ».

La documentation a été corrigée. La PR #171, encore en Draft au contrôle du 19 décembre, propose de restaurer le déclencheur `push` sur `prod`. L'issue #172 reste ouverte, car le test contrôlé du déclenchement et la vérification des paramètres externes Vercel ne sont pas démontrés. Le présent audit ne lance aucun workflow de production, déploiement ou promotion.

### Limites

Ce contrôle vérifie les destinations locales des liens Markdown et l'existence des références GitHub relevées ; il ne valide pas le contenu de chaque URL externe ni tous les fragments d'ancre. Les commandes historiques Oracle ne sont pas rejouées : le kit a été supprimé et la procédure est explicitement archivée. Les déploiements Vercel, secrets, données D1 et comptes de recette ne sont pas modifiés.

La revue sémantique complète de chaque affirmation dans les 172 fichiers, la vérification exhaustive des URL externes, des fragments d'ancre, des signatures/imports et le rejeu de toutes les procédures dépendant d'environnements restent à faire. Le présent rapport ne déclare donc pas l'audit exhaustif terminé.


## État Vercel constaté en lecture seule — 19 décembre 2026

L'inventaire du projet Vercel `jeux-rpg` a été interrogé directement, sans mutation :

- 5 déploiements ciblés `production` sont en état `READY`.
- 1 ancien déploiement ciblé `production` est en état `BLOCKED`.
- Au moins 100 déploiements Preview sont en état `READY` ; la pagination indique qu'il en existe potentiellement davantage.
- Le domaine `jeux-rpg.vercel.app` est attaché au déploiement `dpl_BypY3cva1QR94o7e8D7sjo1VBKSP`, ciblé `production`, depuis `master`, SHA `7da66370ae9d0211c014efb072a8bd1f8c81bf3d`.
- Les alias de ce déploiement comprennent `jeux-rpg.vercel.app`, `jeux-rpg-dasbaps-projects.vercel.app` et `jeux-rpg-git-master-dasbaps-projects.vercel.app`.

Ce constat contredit un état « aucun déploiement actif ». La demande antérieure de purge des déploiements n'est donc pas satisfaite dans l'état Vercel observé. Cette mission documentaire n'a supprimé aucun déploiement et n'a modifié ni alias, ni journaux, ni variables d'environnement. Le nettoyage Vercel est une opération distincte, destructive et non incluse dans cette PR ; il doit être traité explicitement avant de prétendre que le projet est vierge.
