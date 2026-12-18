# Rapport de validation documentaire — PR #158

Date du contrôle initial : 18 décembre 2026  
HEAD du contrôle statique du code : `4cbc304230762310aee15b24a008150c5e03ad31`  
HEAD final de la PR et du présent rapport : `9cc7e4d62ee5c9290cb7a909a2b98058413e5eba`  
Branche : `docs/readmes-docstrings-20261217`  
Issue associée : [#164 — Décrire les répertoires et contrats des API internes](https://github.com/dasbap/jeux_RPG/issues/164)

## Résultat CI

Les cinq workflows GitHub Actions sont terminés avec succès sur le HEAD audité :

| Workflow | Run | Résultat |
| --- | ---: | --- |
| Tests du moteur et du POC | 50256406383 | Réussi |
| Installation et lancement | 50256406276 | Réussi |
| Lint et syntaxe | 50256406308 | Réussi |
| Performance du moteur | 50256406325 | Réussi |
| Client Windows | 50256406426 | Réussi |

Les jobs détaillés des cinq runs sont également terminés avec la conclusion `success`, dont le shard `test-shards (documentation)`. Cela valide la CI de ce SHA ; cela ne prouve pas l'exécution des commandes décrites dans les guides.

## Audit des docstrings ajoutées ou modifiées

Relecture des docstrings des modules Python modifiés, en confrontant leur texte aux signatures et aux branches d'implémentation :

- `jeuxRPG/_core/game_controller.py` et `jeuxRPG/_core/object_creation.py` : création/lecture/suppression de sauvegardes, gestion des factories, retours booléens, erreurs en cas de factory absente, mutations de configuration et absorption d'erreurs de construction.
- `jeuxRPG/adventure/catalog.py` : validation des références, des mondes/zones/chemins, des recettes et des données de frontière ; résolution des identifiants ; fusion et validation des fichiers JSON.
- `jeuxRPG/adventure/coordination.py` : création et conservation du fichier `.lock`, verrouillage exclusif POSIX/Windows et libération en sortie de contexte.
- `jeuxRPG/adventure/equipment.py` : résolution des définitions, calcul des niveaux/bonus/ingrédients, validation des quantités, mutation de l'inventaire, fabrication et équipement.
- `jeuxRPG/cli.py` : format de sortie, validation des arguments et dispatch des commandes interactives.
- `jeuxRPG/multiplayer/server.py` : validation de l'origine publique, démarrage/arrêt du ticker, fermeture des composants et traitement HTTP.
- `jeuxRPG/multiplayer/service.py` : cycle de simulation, préparation des vues, isolation des erreurs par session, transactions, présence et commandes authentifiées.

Aucune contradiction manifeste n'a été relevée dans ces contrats pendant cette relecture. Points particulièrement contrôlés : `Inventory.add_materials` valide toutes les entrées avant la première mutation ; `tick_authoritative` absorbe et journalise les erreurs dans le bloc de simulation/patrouille, mais pas les erreurs des opérations de persistance et d'enregistrement qui suivent ; `world_lock` conserve le fichier de verrouillage après libération.

Cette relecture est une comparaison statique du code au HEAD indiqué. Elle ne remplace pas des tests dédiés à chaque exception et invariant. La correction `GameController.update_factory_target` reste couverte par les deux tests de régression ajoutés dans `test/server/test_factory_controller.py`.

## Ressources et chargement

Contrôles statiques effectués au HEAD audité :

- `pyproject.toml` déclare les données de package `jeuxRPG/maps/*.json`, `jeuxRPG/resources/**/*.json` et les autres familles de ressources listées.
- `load_catalog()` charge par défaut les JSON de `jeuxRPG/resources/`, fusionne les sections prévues puis valide le résultat avec `Catalog.model_validate`.
- Le répertoire `jeuxRPG/resources/` contient bien `catalog.json`, `frontier.json`, `worlds.json` et `examples/`, conformément à son README.
- `jeuxRPG/maps/world.json`, `encounters.json` et `mobs.json` sont présents. Le manifeste `encounters.json` déclare `kind: encounters` et contient 15 entrées ; `world.json` contient 80 entrées de carte au niveau racine ; `mobs.json` est un catalogue distinct de type `mobs`.
- Le README des cartes distingue les cartes fixes, les terrains de rencontre et le catalogue des créatures. Le paramètre `RPG_MAPS_FILE` documenté pointe vers `jeuxRPG/maps/`.
- Les commandes de l'Atelier et de l'éditeur de cartes ont été comparées à leurs parseurs : le contrôleur accepte un répertoire de projet optionnel ; l'éditeur autonome accepte un chemin optionnel. Les commandes de compilation 3D ne sont pas déclarées exécutées.

Ces vérifications établissent la cohérence des chemins et des chargeurs examinés ; elles ne constituent pas un parcours exhaustif de chaque ressource effectivement ouverte par le jeu, chaque manifeste d'assets ou chaque génération de bundle.

## Liens, ancres et tests documentaires

- `test/documentation/test_readme_links.py` est présent et le shard CI `documentation` passe.
- Ce test vérifie les cibles des liens Markdown relatifs trouvés dans les fichiers `README.md`, en ignorant les blocs de code et les URL externes.
- Il ne valide pas les fragments d'ancre (`#section`), les liens externes, les liens Markdown de tous les guides hors README, ni les syntaxes de liens non reconnues par son expression régulière.
- Aucun contrôle HTTP des liens externes n'a été effectué pendant cette intervention.

## Commandes et environnement

Les commandes documentées suivantes ont été comparées statiquement aux points d'entrée et à la configuration :

- `python -m pip install .` : dépendances et métadonnées déclarées dans `pyproject.toml`.
- `python -m jeuxRPG.multiplayer.controller [répertoire]` : module, fonction `main()` et argument positionnel présents.
- `python -m jeuxRPG.multiplayer.map_editor [chemin]` : module, fonction `main()` et argument positionnel présents.
- `npm start`, `npm test`, `npm run build:win`, `npm run build:linux` : scripts présents dans `desktop/package.json`.

Aucune de ces commandes n'a été lancée manuellement dans un clone propre pendant ce contrôle. La tentative de clonage du dépôt depuis l'environnement d'audit a échoué faute de résolution réseau vers GitHub. Les jobs CI verts ne sont pas présentés comme une preuve du rejeu de ces exemples précis.

Les commandes graphiques du contrôleur et de l'éditeur nécessitent une session Tkinter interactive. Aucun lancement GUI manuel n'a été effectué ; le workflow Client Windows et les tests automatisés ne remplacent pas ce contrôle visuel.

## Limites restantes et décision

La CI du HEAD audité est verte. La relecture des docstrings modifiées et les contrôles statiques de chemins décrits ci-dessus ont été effectués, mais les validations suivantes restent ouvertes :

1. exécuter les commandes d'installation, de lancement, npm et les exemples dans un clone propre avec les dépendances disponibles ;
2. effectuer un essai graphique interactif du contrôleur et de l'éditeur Tkinter ;
3. valider les ancres Markdown et les liens internes de tous les guides, pas seulement les cibles locales des README ;
4. vérifier individuellement la disponibilité des liens externes ;
5. compléter le parcours d'exécution des ressources et manifestes, y compris les ressources générées et celles réellement chargées dans le client.

La PR reste en Draft et n'est pas déclarée prête pour revue finale tant que ces contrôles n'ont pas été levés ou explicitement acceptés. Aucun changement fonctionnel supplémentaire, merge ou déploiement n'est effectué.


## Complément de validation — 18 décembre 2026, 16:20 CET

### HEAD final et portée des audits antérieurs

Le HEAD final de la PR est bien `9cc7e4d62ee5c9290cb7a909a2b98058413e5eba`. La comparaison GitHub entre `4cbc304230762310aee15b24a008150c5e03ad31` et ce HEAD indique un seul commit supplémentaire, qui ne modifie que `docs/PR158_VALIDATION_REPORT.md`. Les sources Python, les ressources et les scripts examinés lors de l'audit statique précédent n'ont donc pas changé entre ces deux SHA. L'audit statique du code et des ressources reste applicable au code du HEAD final ; le présent rapport actualise explicitement la référence du HEAD.

### CI sur le HEAD final

Les cinq workflows sont terminés avec succès sur `9cc7e4d62ee5c9290cb7a909a2b98058413e5eba` :

| Workflow | Run | Conclusion |
| --- | ---: | --- |
| Tests du moteur et du POC | 50297177400 | success |
| Performance du moteur | 50297177418 | success |
| Client Windows | 50297177384 | success |
| Lint et syntaxe | 50297177397 | success |
| Installation et lancement | 50297177458 | success |

Les jobs détaillés du workflow Tests du moteur et du POC sont tous terminés avec succès, notamment Ruff, builder, d1-worker, les tests Python 3.11/3.12/3.13, les suites UI et les shards spécialisés dont `test-shards (documentation)`. Cela confirme la CI du HEAD final uniquement ; cela ne prouve pas l'exécution manuelle des commandes des guides.

### Tentative d'exécution dans un clone propre

Une nouvelle tentative de clonage propre a été lancée depuis l'environnement d'audit :

```sh
git clone --depth 1 --branch docs/readmes-docstrings-20261217 https://github.com/dasbap/jeux_RPG.git /tmp/jeux_RPG
```

Résultat : échec avant le téléchargement des sources, avec `Could not resolve host: github.com`. Le réseau de cet environnement ne permet donc pas de récupérer le dépôt. En conséquence, aucune des commandes documentées ci-dessous n'a été exécutée dans un clone propre pendant cette intervention :

- installation Python (`python -m pip install .`) ;
- lancement de l'Atelier (`python -m jeuxRPG.multiplayer.controller`) ;
- lancement autonome du Builder de cartes (`python -m jeuxRPG.multiplayer.map_editor`) ;
- commandes desktop `npm start`, `npm test`, `npm run build:win` et `npm run build:linux`.

Leur présence et leurs points d'entrée avaient été comparés statiquement aux sources et à la configuration. Ce contrôle statique n'est pas assimilé à une exécution réelle. Aucun résultat de commande locale n'est revendiqué.

### Essais graphiques

Aucun essai interactif du contrôleur Tkinter ni de l'éditeur de cartes n'a été réalisé. L'environnement d'audit ne fournit pas de session graphique Tkinter vérifiable. Les tests automatisés et le workflow Client Windows ne sont pas présentés comme une validation visuelle.

### Inventaire Markdown, ancres et liens

L'arbre Git récursif du HEAD final recense 203 fichiers Markdown. Une lecture ciblée de 15 documents du sous-arbre `.agents/` a confirmé leurs titres et les références relatives explicites examinées ; ce contrôle échantillonné ne permet pas de conclure sur l'ensemble du dépôt.

La vérification exhaustive demandée n'a pas pu être menée à terme :
- les fragments d'ancre de l'ensemble des 203 documents ne sont pas déclarés validés ;
- les cibles locales de tous les documents hors README ne sont pas déclarées validées ;
- les liens externes n'ont pas fait l'objet d'une vérification HTTP, et aucun statut de redirection ou de lien mort n'est revendiqué.

Le test automatisé existant demeure limité aux cibles de liens Markdown relatifs dans les README. Il ne couvre ni les ancres ni tous les guides. Aucune extension du test n'a été ajoutée dans cette intervention, faute de possibilité de récupérer et d'exécuter le dépôt localement.

### Ressources chargées, générées et manifestes

L'audit statique des chargeurs, des motifs `package-data`, des catalogues JSON et de la configuration de ressources décrit dans la section précédente a été réalisé sur `4cbc304...`. La comparaison avec le HEAD final confirme qu'aucun fichier de code ou de ressource n'a changé dans le commit suivant : ces constats statiques sont donc toujours valables au HEAD final.

En revanche, le parcours dynamique exhaustif des ressources réellement ouvertes par le jeu, des manifestes d'assets, des fichiers générés et des bundles effectivement consommés n'a pas été exécuté. Les ressources générées ou chargées à l'exécution ne sont pas déclarées intégralement vérifiées.

### État final

- **Validé :** HEAD final identifié ; cinq workflows CI verts sur ce SHA ; jobs détaillés du workflow principal réussis ; comparaison démontrant que le commit final ne change que le rapport.
- **Validé statiquement :** docstrings et chemins de ressources déjà audités au SHA précédent, toujours applicable au code inchangé du HEAD final.
- **Non exécuté :** installation Python, lancement Atelier, lancement Builder autonome, commandes npm et essais graphiques Tkinter.
- **Non vérifié exhaustivement :** ancres, liens locaux de tous les documents, disponibilité et redirections des liens externes, parcours dynamique complet des ressources/manifeste/générations.

La PR reste en Draft. La CI est verte, mais les validations pratiques et documentaires exhaustives demandées ne sont pas toutes réalisables depuis cet environnement réseau/GUI. La PR n'est donc pas déclarée prête pour revue finale. Aucun changement fonctionnel, merge ou déploiement n'a été effectué.
