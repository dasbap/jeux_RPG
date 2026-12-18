# Rapport de validation documentaire — PR #158

Date du contrôle : 18 décembre 2026  
HEAD audité : `4cbc304230762310aee15b24a008150c5e03ad31`  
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
