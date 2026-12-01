# Ressources pour les corrections après audit

Depuis cet inventaire, les assets et l’intégration du journal sont disponibles.
Voir le [recheck](RECHECK_NORMALISATION.md) pour les ressources et besoins actuels.

Référence : [rapport](RAPPORT.md) et [checklist](CHECKLIST.md).
Les points ouverts ci-dessous sont des besoins pour certains futurs chantiers ;
ils ne bloquent pas la remise de l’audit et ne valent pas choix implicite.

## Disponibles et réutilisables

| Ressource | Usage |
| --- | --- |
| `docs/ARCHITECTURE.md` et skills techniques locaux | Conserver moteur Python, Worker Pyodide, client WebGL et contrats de persistance |
| `agents-skills/rpg-normalisation/` | 93 règles confirmées, 60 réponses de cadrage, méthode et décisions différées ; fichiers locaux ignorés par Git |
| `projects/authored` et projet `Project` | Source du monde, dialogues, quêtes, entités, objets et réglages ; validation et export existants |
| `jeuxRPG/maps` | Cinq catalogues actuels concordants, 80 cartes déjà reliées |
| `tutorial.py`, `forge.py`, `economy.py`, monnaie et auberges | Progression, réserve d’équipement, compatibilité, transactions et règles de conversion à conserver |
| Quêtes, narration et succès | États personnels, conditions, choix prédéfinis, événements et compteurs d’espèce ; base pour les carnets et la confiance |
| Simulation `living_world` | Gardes, marchands itinérants, réserves et richesse dynamique à réutiliser, avec accès aux informations à revoir |
| Assets actuels et scripts de contrôle | Sprites, modèles compilés, animations et effets audio ; une retouche 2D ne modifie pas automatiquement la géométrie Blender |
| Python `.venv-reprise`, Node, Chromium/Playwright, runtime Pyodide local | Outils utilisés avec succès pendant cet audit, sans préparer le client |
| `agents-skills/rpg-local-dev/references/validation.md` | Sélectionner les tests et pilotes réels pour chaque correction |

Les défauts R01/R02/R03, la limite d’affichage des compétences et les trois
formulations RP ont déjà des preuves suffisantes pour préparer leurs corrections
sans nouvelle installation d’outil ou création d’asset.

## Données et décisions encore nécessaires selon le chantier

| Chantier | Précisions à obtenir ou données à formaliser |
| --- | --- |
| Sac | Capacité initiale et améliorée, coûts d’amélioration ; quantité maximale par type d’objet ; poids des objets et des pièces ; courbe de ralentissement et seuil d’immobilité |
| Banques | Implantation des guichets, représentation des branches, disponibilité du service ; devis de transport selon quantité/distance/difficulté ; seuils des gros achats et durée/annulation d’une autorisation unique |
| Succès | XP de chaque succès ou règle d’attribution ; ne pas inventer les montants |
| Bestiaire | Seuils de connaissance par espèce, champs révélés à chaque palier, informations vendues et prix à la guilde ; trace des capacités effectivement observées |
| PNJ | Rôle, milieu social, persona des personnages majeurs, liens avec localités et donneurs de quêtes ; événements de service rendu et règles de confiance |
| Renommée | Faits reconnus par région, sources de nouvelles, affiliations et reconnaissance ; distinguer puissance, exploits connus et réputation de faction |
| Religions/magie | Églises, allégeances, prêtres et rôles rares, capacités distinctes, lieux et voies de magie ; valeurs de prière, réserves et tarifs de résurrection à définir ultérieurement |
| Économie qualitative | Classification villages/villes/capitales, personnes pauvres et payeurs des quêtes, productions, entrepôts, métiers et provenance des marchandises ; nouveaux budgets/formules mondiaux différés |
| Menus | Maquette du journal à deux pages et comportement à petite largeur ; architecture des marque-pages et historique ; pas besoin de nouveau moteur graphique |
| Documentation Builder | Schéma des faits canoniques et exceptions ; format de doc et contrat exploitable par les contrôles ; génération dérivée plutôt que double saisie |

Le système d’amitié chiffré reste une possibilité, pas une exigence confirmée.
L’XP des métiers est un futur ajout. Aucun mécanisme de faim, soif ou construction
de base n’est demandé par la présence de skills de crafting.

## Preuves locales et reproduction

Les journaux complets, captures et petites probes sont dans
`.data/audit-complet-20261128/`, ignoré par Git. Les résultats utiles et la grille
des règles sont conservés dans ce dossier d’audit pour permettre la lecture sans
dépendre des journaux volumineux. Aucune sauvegarde de joueur réelle ni secret
d’authentification n’est inclus dans les preuves conservées.

Commandes principales, depuis la racine, avec l’environnement existant :

```powershell
.\.venv-reprise\Scripts\python.exe -m pytest -q --tb=short
.\.venv-reprise\Scripts\python.exe -m pytest -q test/test_forgotten_cave.py::test_authoring_is_repeatable_and_does_not_change_outdoor_gameplay
.\.venv-reprise\Scripts\python.exe -m scripts.audit_builder_content --output .data/builder-recheck.json
.\.venv-reprise\Scripts\python.exe -m scripts.audit_map_links --output .data/maps-recheck.json
node --test desktop/test/close.test.cjs desktop/test/runtime.test.cjs desktop/test/world-map.test.cjs
```

La liste des 24 suites JS exécutées est conservée dans `preuves/node-tests.json`.
Les pilotes Pyodide utilisés sont `scripts/verify_economy_pyodide.cjs` et
`scripts/verify_inns_pyodide.cjs`, avec `PYTHON` pointant vers l’interpréteur
ci-dessus. Ils fabriquent l’archive moteur en mémoire et utilisent le runtime
existant. Le pilote de transfert est `python -m scripts.verify_online_save_browser`.

Ne pas remplacer les tests directs Electron par `npm test` dans `desktop` :
ce dernier déclenche une préparation de client. Les pilotes de distribution
et toute commande de build restent soumis à une demande explicite.

Pour les futurs tests navigateur, utiliser des comptes temporaires et fixer
`RPG_BROWSER_EXECUTABLE` au Chromium installé. Pour les scénarios de contenu,
choisir le catalogue actuel avant l’import des modules ; les fixtures historiques
par défaut ne remplacent pas une vérification des 80 cartes actuelles.
