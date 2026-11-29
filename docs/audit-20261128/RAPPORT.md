# Audit du projet — 28 novembre 2026

Ce rapport décrit l’état initial de l’audit. Après intégration du journal,
consulter le [recheck de normalisation](RECHECK_NORMALISATION.md) pour les
corrections vérifiées et les écarts encore présents.

Révision examinée : `b3612445e8b1ac1364690dffde22bc80c9c1a2ff`, branche `prod`.
État Git propre au départ. Audit des sources et du contenu actuel, selon les
skills locaux, notamment `rpg-normalisation`. Priorité : menus, dialogues,
inventaire, puis leurs dépendances et le reste du projet.

**Le projet ne passe pas encore tous ses contrôles.** Trois défauts ont été
reproduits : deux majeurs, un mineur. Un avis de sécurité concerne une dépendance
Python installée. Les exigences récentes de normalisation demandent également
plusieurs évolutions ; elles sont séparées des régressions techniques.

Aucun build, préparation de client, export de catalogue, changement du gameplay,
déploiement ou modification de sauvegarde réelle n’a été effectué. Les scénarios
utilisent des comptes et bases temporaires. Les scripts de génération ont été
exercés en mémoire, sans enregistrer leurs résultats dans le projet Builder.

Documents associés : [checklist](CHECKLIST.md), [ressources et décisions](RESSOURCES.md),
[couverture des 93 règles](NORMALISATION.md), [preuves structurées](preuves/index.json).
Les 93 lignes de couverture ne représentent pas 93 bugs.

## Inventaire technique et contenu

| Domaine | Inventaire de la révision |
| --- | --- |
| Architecture | Python maison ; FastAPI, SQLite et adaptation D1 ; moteur solo Pyodide dans un Worker ; JavaScript classique et WebGL natif ; enveloppes Electron et Android |
| Dépôt | 951 fichiers suivis ; 466 fichiers Python, 148 JavaScript/CJS/MJS, 109 JSON |
| Moteur Python du paquet | 198 modules, 174 classes et 1 678 fonctions repérées par AST ; ce décompte n’est pas une mesure de couverture |
| Monde actuel | 80 cartes, 19 zones, 207 sorties physiques ; aucune carte inaccessible depuis le départ, retour possible depuis chaque carte |
| Voyage | 5 routes de voyage déclarées, 6 stations de relais et 7 liaisons dirigées |
| Entités | 58 espèces, 238 apparitions directes et 38 identifiants de PNJ ; 24 PNJ ont une définition narrative dédiée |
| Progression et objets | 34 quêtes, 33 succès, 177 matériaux, 14 recettes et 1 panoplie |
| Sources du contenu | `projects/authored` ; les cinq catalogues livrés dans `jeuxRPG/maps` sont identiques à ces sources |

Les anciennes ressources et classes génériques du dépôt ne prouvent pas qu’un
service est accessible dans le jeu actuel. Par exemple, la présence d’une valeur
`TOWN_HALL` dans un enum ne constitue pas un guichet de mairie opérationnel.

## Validations exécutées

| Contrôle | Résultat de cette session | Portée et limites |
| --- | --- | --- |
| Suite Python complète | **2 404 réussis, 1 échec, 8 ignorés**, 545,55 s | Inclut moteur, contenu, sécurité applicative, persistance, D1 simulé, éditeurs et budgets de performance locaux |
| Échec Python relancé seul | Même échec dans `test_forgotten_cave.py` | Reproductible ; voir R02 |
| Suites JavaScript autonomes | **182 réussis**, 0 échec, 24 fichiers | Atlas, audio, tutoriel, équipements, contrôles, projectiles, cadavres, modèles, stockage et transport solo |
| Tests directs Electron | **10 réussis**, 0 échec | Mocks et code source ; aucun lancement d’un nouvel exécutable |
| Syntaxe globale | **466 Python + 148 JS + 109 JSON**, aucune erreur | Parsing uniquement ; ne prouve pas le comportement de chaque fonction |
| Budget qualité | Réussi | Lint et budgets de complexité/duplication acceptés ; ne signifie pas absence de duplication |
| Audit Builder | Valide, aucun problème signalé, 5 exports identiques | Vérifications de structure et références existantes |
| Audit des liens de cartes | Réussi pour le catalogue actuel | Accessibilité et jouabilité ; la régénération de l’atlas échoue séparément |
| Neuf menus dans Chromium | Tous ouverts ; aucune erreur de page, aucun débordement horizontal aux deux formats vérifiés | HTTP local réel, personnage temporaire ; 1 440 × 960 et 844 × 390 |
| Visuels des créatures | 58 espèces rendues, 7 planches produites | Inventaire 2D/3D avec les moteurs actuels ; première planche examinée visuellement ; pas une revue exhaustive de chaque animation |
| Effets sonores | 47 effets générés, aucune erreur ; pic maximal 0,16624 | Contrôles techniques et associations ; pas une validation d’écoute du réalisme |
| Transfert en ligne vers solo | Réussi dans Chromium et le Worker réel | Téléchargement authentifié, import, reprise sans API en ligne, progression conservée ; défaut Electron distinct, R01 |
| Économie Pyodide | Réussie | Paiement personnel, doublon idempotent, achat/vente aux changements d’unité, refus d’ancien prix, sauvegarde/reprise |
| Auberges Pyodide | Réussies | Paiement argent, absence de double débit, réapparition à l’auberge, sauvegarde/reprise |
| Dépendances npm Electron | 284 dépendances auditées, 0 avis connu signalé | État du registre au jour de l’audit ; aucune mise à jour effectuée |
| Environnement Python | 57 distributions auditées, 1 avis connu | SEC01 ; environnement local, pas inventaire garanti du déploiement |

Les huit exclusions Python concernent deux collections historiques de points
d’intérêt/villes, deux scénarios d’un kit Oracle retiré et quatre scénarios de
bot externe non installé. Trois avertissements restent : dépréciation de
`httpx` dans le TestClient Starlette et deux avertissements du rapport JUnit sur
`record_property`. Ils ne sont pas des échecs du moteur.

La suite utilise aussi des fixtures historiques. Les audits de catalogue, les
probes moteur et le navigateur réalisés ici complètent ces tests avec le contenu
actuel. Aucun pourcentage de couverture fonctionnelle n’a été mesuré.

## Défauts techniques reproduits

### R01 — Majeur : le téléchargement en ligne vers solo est refusé par Electron

Le client produit `jeux-rpg-online-vers-solo.sqlite3` dans
[`app_modes.js`](../../jeuxRPG/multiplayer/web/app_modes.js). Le gestionnaire
`will-download` de [`desktop/main.cjs`](../../desktop/main.cjs), lignes 22–29,
n’accepte que les noms `jeux-rpg-solo-AAAA-MM-JJ.sqlite3`.

Une probe exécute le véritable callback avec un téléchargement de même origine,
du même WebContents et de taille valide : le nom solo historique est accepté,
le nouveau nom est annulé avant la boîte de sauvegarde. L’export fonctionne dans
un navigateur normal, ce qui explique que son scénario navigateur soit vert.

Preuve : [`desktop-download.json`](preuves/desktop-download.json). Le défaut est
établi dans la politique Electron des sources ; l’exécutable installé n’a pas été
reconstruit ni lancé pour prétendre reproduire son état exact.

Correction attendue : autoriser explicitement les deux formats nécessaires,
conserver les contrôles d’origine, de WebContents et de taille, et ajouter un
test de régression sur le gestionnaire réel. Ne pas autoriser l’import local
vers le serveur.

### R02 — Majeur : la régénération de l’atlas rapproche deux repères de Rosée

`test/test_forgotten_cave.py::test_authoring_is_repeatable_and_does_not_change_outdoor_gameplay`
échoue à la ligne 99, également lorsqu’il est relancé seul.

Le catalogue actuel respecte l’espacement contrôlé. Après `refine()` puis
`arrange()` sur un projet en mémoire, Sève se trouve en `(840, 700)` et Éloi en
`(900, 700)` dans `zone_rosee` : distance horizontale 60, verticale 0, sous le
minimum attendu par le test (`dx >= 80` ou `dy >= 70`). Les repères deviennent
trop proches lors de cette régénération.

Preuve : [`atlas-overlaps.json`](preuves/atlas-overlaps.json). Aucun catalogue n’a
été réenregistré. Corriger l’algorithme de placement et conserver les contraintes
de répétabilité et de préservation des cartes extérieures.

### R03 — Mineur : « Retour au combat » affiché dans une ville paisible

Le navigateur affiche ce libellé avec un personnage chez le marchand de Rosée.
[`app_tutorial.js`](../../jeuxRPG/multiplayer/web/app_tutorial.js), ligne 151,
utilise le booléen de combat calculé à partir de l’objet de bataille, également
présent en exploration. Distinguer le combat actif de l’existence de cet objet.
Le futur bouton de retour avec historique relève aussi de N01, mais ce libellé
erroné est déjà observable dans l’interface actuelle.

## Dépendance à examiner

### SEC01 — Modéré : `opentelemetry-api` 1.45.1

L’environnement local contient `opentelemetry-api` 1.45.1, concerné par
CVE-2026-126360 / GHSA-mf5v-w3w3-f6cg. L’avis décrit un risque de déni de service
par analyse d’un `traceparent` malformé ; la version corrigée est 1.45.2.
[Avis GitHub officiel](https://github.com/advisories/GHSA-mf5v-w3w3-f6cg).

FastAPI 0.143.0 déclare cette dépendance. La recherche dans les sources du jeu
n’a pas identifié d’appel au parseur ou d’instrumentation de ce type. **L’exposition
du jeu à ce chemin reste non démontrée**, et les versions installées en production
n’ont pas été consultées. Prévoir une mise à jour contrôlée et vérifier la chaîne
d’exécution avant d’attribuer une vulnérabilité exploitable au service du jeu.

## Écarts avec la normalisation demandée

Ces éléments sont des fonctionnalités à adapter ou à développer. Leur absence ne
doit pas être présentée comme la régression d’une fonction qui aurait déjà existé.
Les observations s’appuient sur les menus réels, les sources et des probes du
moteur ; une absence de mot dans une recherche ne suffit pas à les établir.

| ID | Domaine et constat | Preuve ou source principale | Gravité |
| --- | --- | --- | --- |
| N01 | Les neuf rubriques restent des panneaux classiques ; pas de journal à deux pages, de marque-pages mobiles ni de retour à la rubrique précédente. L’aide technique est répartie dans Options et des panneaux plutôt que dans Guide. | Captures des menus ; `app_world.js`, `app_tutorial.js`, HTML/CSS du client | Majeur |
| N02 | La carte affiche « Vie du monde » et les réserves des villes à distance. Une probe depuis les Prairies reçoit les stocks de Rosée et Brume, sans mairie ni entrepôt. Les informations régionales ne constituent pas encore un carnet limité aux renseignements obtenus. | `app_world.js:194`, `living_world_service.py:15`, preuve moteur | Majeur |
| N03 | Le sac propose Tout/Équipement/Matériaux. Les emplacements partagés, catégories demandées, tailles de pile par objet, améliorations et poids ne sont pas modélisés dans le parcours actuel. | Inventaire Chromium et champs de la vue joueur ; `app_world.js` | Majeur |
| N04 | Pas de parcours bancaire opérationnel répondant aux dépôts locaux d’objets, transfert tarifé, fonds monétaires communs, consultation gratuite et autorisation de débit unique. Le poids des pièces manque aussi. | Inventaire moteur et menus ; schémas/services actuels | Majeur |
| N05 | Trois formulations RP problématiques restent dans les textes de Mira et Oriel : décompte de cartes, contrat présenté comme mécanisme d’ouverture, panneaux associés à des noms de cartes. Les longs dialogues n’ont pas de demande systématique de disponibilité. | `projects/authored/content.json:3732`, `:3737`, `:4064` ; `scripts/author_directions.py` | Majeur |
| N06 | Rôle, milieu social, persona des PNJ majeurs, mémoire des services et confiance ne forment pas encore des données et règles cohérentes. Les dialogues ont déjà des voix et des conditions de quête, qui ne remplacent pas ce modèle. | Les 24 définitions narratives portent surtout `greeting`/`topics` ; état narratif existant | Majeur |
| N07 | Au niveau 1, Personnage révèle déjà Shield Bash 5, Charge 10 et Holy Strike 20. La limite des cinq prochains niveaux n’est pas appliquée. Description de classe et réputation personnelle globale ne sont pas complètes. | Probe navigateur ; `tutorial.py:357`, rendu de `upcoming_skills` | Majeur |
| N08 | Une espèce seulement marquée comme vue, sans élimination, révèle statistiques, faiblesses et capacités. Il manque la connaissance graduelle par espèce, l’observation des capacités et l’information achetée distincte du niveau de connaissance. | `_bestiary_view` dans `world.py` ; probe gobelin à zéro élimination | Majeur |
| N09 | Les bases de culte, prière, allégeance, différences entre Églises et résurrection des PNJ avec quota de prêtres restent à formaliser et implémenter. Ne pas confondre une énergie de classe avec ce système religieux complet. | Données et services actuels ; ressources d’univers absentes du modèle Builder | Majeur |
| N10 | Social gère amis, groupe et guilde, mais pas le carnet des PNJ connus, les services rendus, la confiance estimée ni les aventuriers connus avec dernière localisation. Le partage détaillé entre deux joueurs doit recevoir son contrat de consentement. | Menu Social réel ; services sociaux existants | Majeur |
| N11 | Options ne propose pas suppression définitive de personnage/compte avec nom et case de confirmation, ni réglage FPS numérique/illimité et modes de fenêtre demandés. Le plein écran Electron existe déjà dans son menu natif. La sélection des compétences favorites reste à ajouter. | Menu Options réel ; `desktop/main.cjs:51` ; contrôles client | Majeur |
| N12 | Le journal de quêtes affiche surtout des cartes de tâches et états techniques. Notes et choix narratifs existent, mais leur présentation doit devenir le carnet d’objectifs, indices et engagements du personnage. | `renderQuestJournal` et conversations dans `app_world.js` ; quêtes personnelles existantes | Mineur |
| N13 | Débloquer les succès ne verse pas l’XP demandée. Une probe déclenche sept déblocages via les événements de succès : l’XP reste à zéro. Cela ne remet pas en cause l’XP de combat, attribuée séparément. | `achievements.py`, `runtime-evidence.json` | Majeur |
| N14 | La vente d’un casque possédé est refusée comme matériau inconnu. Le catalogue d’équipements connus par découverte de lieux n’est pas distinct des recettes globales. Le refus de recrafter une pièce portée ou en réserve fonctionne déjà ; une réserve n’est pas une banque locale. | `economy.py`, `forge.py`, probe `unknown_item` | Majeur |
| N15 | L’export Builder valide et copie ses cinq catalogues, mais ne produit pas encore la documentation des faits RP et exceptions demandée pour les contrôles. Le modèle doit accueillir ces faits sans créer une seconde source manuelle. | `scripts/export_builder_project.py:50`, ressources Builder | Majeur |
| N16 | Stocks, voyages marchands, prix et richesse dynamique ont déjà une base. Elle ne couvre pas encore les budgets de tous les marchands, pauvreté individuelle, biens régionaux complets, troc et dettes par travail autorisées selon le métier. | `living_world.py`, `economy.py`, catalogues actuels | Majeur |

Extraits RP à revoir en contexte, sans modifier les indications géographiques utiles :

- Mira, sujet `routes` : « Le trajet traverse dix grandes cartes entre nos villes. »
- Mira, sujet `forge` : « Ce contrat ouvre la forge, pas les routes du monde. »
- Oriel, sujet `lac` : « Les repères portent les noms de leurs cartes. »

La recherche lexicale initiale ne signalait aucun de ces trois cas. Le contrôle
contextuel reste donc nécessaire, même avec une liste de mots interdits. Ne pas
considérer les libellés d’interface ou erreurs techniques comme des répliques de PNJ.

## Fonctions préservées à prendre comme base

- Les conversions monétaires et les montants de référence restent en bronze,
  y compris le champ historique `gold`. Les tests natifs et Pyodide confirment
  les paiements, arrondis et règles particulières des auberges.
- L’export authentifié est à sens unique vers solo ; la reprise fonctionne dans
  le Worker sans effectuer d’écriture de progression locale sur le serveur.
- Les quêtes ont des conditions, récompenses, choix et états personnels ; les
  contrôles d’espèce des succès et les quêtes de Brume passent les tests actuels.
- Vision nocturne, torches, ciblage, gardes et persistance ont leurs tests moteur
  verts. Cela n’équivaut pas à une nouvelle inspection visuelle exhaustive de
  toutes les cartes à toutes les heures.
- Les suites client couvrent notamment le suivi des projectiles, les cadavres
  déjà morts à leur réapparition en vue, les ponts groupés, les modèles et armes.
- Le bestiaire sait déjà sélectionner une créature et basculer entre 2D et 3D.
  L’équipement possède des effets, compatibilités, réserve, équiper/déséquiper
  et prévention des doublons à la forge.
- Le guide adaptatif aux classes, les touches personnalisables, les volumes et
  les thèmes par zone sont présents ; leur classement et leur présentation
  doivent rejoindre les règles du nouveau journal.

## Limites de ce bilan

Il s’agit d’un audit large du dépôt et des parcours listés, pas d’une preuve
d’absence de tout bug. Aucun nouveau test de charge contre D1/Redis en production,
aucun déploiement, test sur appareil Android ni nouveau lancement de l’exécutable
Windows installé. Les mesures de FPS, une écoute comparative complète des musiques
et effets, et l’inspection artistique de chaque animation restent hors des preuves
obtenues. Aucun build n’a été lancé pour compléter ces contrôles.

Les paramètres encore ouverts du sac, des banques, des gains de succès et de
la religion sont recensés dans [RESSOURCES.md](RESSOURCES.md). Ils ne bloquent
pas cet inventaire, mais ne doivent pas être inventés pendant les corrections.
L’audit ne qualifie donc pas cette révision de version officielle complète.
