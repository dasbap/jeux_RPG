# Guide détaillé du Builder de cartes RPG

Ce document couvre l'éditeur graphique de cartes : peinture du terrain, objets, spawners, PNJ, portes, zones, assemblage et trajets. Pour apprendre à utiliser l'application complète **Atelier de création** (catalogues, règles, quêtes, économie, interface, sprites et audio), commencer par le [guide d'utilisation du Builder principal](UTILISATION_BUILDER.md).

L'éditeur de cartes est intégré à l'Atelier principal et peut aussi être lancé seul. Il ne faut pas le confondre avec le serveur du jeu.

## 1. Ouvrir le Builder de cartes

### Depuis l'Atelier principal

Lancer l'Atelier depuis la racine du dépôt :

```powershell
python -m jeuxRPG.multiplayer.controller
```

Cliquer sur **Ouvrir le Builder de cartes** dans la barre latérale. L'éditeur travaille alors sur le projet actuellement ouvert. Son bouton **Enregistrer** enregistre le projet complet.

### En mode autonome

Pour ouvrir uniquement l'éditeur de cartes :

```powershell
python -m jeuxRPG.multiplayer.map_editor
```

Après installation du paquet, la commande `jeux-rpg-map-editor` est également disponible. Le mode autonome charge et enregistre les données de cartes via son propre fichier JSON.

L'éditeur utilise Tkinter. Sous Windows, Python doit inclure Tcl/Tk. Sous Linux, installer le paquet Tkinter adapté à la distribution. Aucun serveur de jeu actif n'est nécessaire pendant l'édition.

## 2. Choisir une carte et lire l’écran

La liste supérieure affiche `Nom de la carte [identifiant]`. Choisir une ligne pour travailler sur cette carte.

Le nom affiché peut changer. L’identifiant entre crochets est une référence stable utilisée par les passages ; modifier le nom ne renomme pas cet identifiant.

- À gauche : outils de terrain et d’entités.
- Au centre : grille de la carte.
- En haut : fichiers, annulation, création de carte et propriétés.
- En bas : identifiant, coordonnées sous la souris, outil actif et chemin du fichier.

Les coordonnées commencent à `0,0` dans le coin supérieur gauche. `x` augmente vers la droite, `y` vers le bas. Une carte de 30 × 20 cases va de `0,0` à `29,19`.

Les boutons `−` et `+` changent la taille des cases. Les barres de défilement horizontale et verticale permettent de parcourir les grandes cartes.

### Symboles

| Symbole | Objet |
| --- | --- |
| G, O, D rouges | Spawner de gobelin, orc, dragonnet |
| X, M | Rempart de fortune, mur |
| ↗ bleu | Passage ou sortie |
| N jaune | PNJ fixe |
| P jaune | PNJ lié à un joueur |
| ♣, ◆, ⌂ | Arbre, rocher, maison |
| ✿, ⁙, ✦, ▲ | Fleurs, herbe, cristal, campement |

## 3. Modifier le nom, les dimensions et l’ambiance

Sélectionner la carte puis cliquer sur **Propriétés carte**.

| Champ | Utilisation |
| --- | --- |
| Nom affiché | Nom présenté dans l’éditeur et dans les vues du jeu correspondant à cette carte |
| Largeur (cases) | Entier de 4 à 128 |
| Hauteur (cases) | Entier de 4 à 128 |
| Ambiance | `forest`, `village` ou `cave` |

Valider applique les changements au document ouvert. Il faut encore enregistrer le fichier et redémarrer le serveur pour les voir en jeu.

Réduire les dimensions ne supprime pas automatiquement les objets hors limites. Déplacer ou effacer les objets concernés avant d’enregistrer. La validation signale les cases hors carte.

### Factions et production locale

Dans les propriétés de la carte `clearing`, renseignez les relations dirigées sous
la forme d'un objet JSON qui associe chaque faction source à ses factions cibles
et à leur relation. Les valeurs sont `allied`, `friendly`, `neutral`, `rival` et
`hostile`. Chaque sens se règle séparément. Utilisez les identifiants
d'affiliation des PNJ.

Dans les propriétés d'une localité, `local_economy` contient
`production` (les quatre quantités entières par tick `food`, `wood`, `stone`
et `gold`) et `goods` (la liste des identifiants de marchandises produites sur
place). Pour un changement d'ambiance vers une localité, rouvrez les propriétés
après avoir enregistré l'ambiance.

Videz un champ pour supprimer sa configuration. L'éditeur valide les données
avant de modifier la carte. Les changements suivent l'enregistrement habituel
du projet et restent annulables avant cet enregistrement.

## 4. Créer une nouvelle carte

Cliquer sur **Nouvelle carte** puis donner un identifiant unique, composé de lettres minuscules, chiffres et underscores, par exemple `jardin_rosee`.

La carte créée mesure 30 × 20 cases et comporte une sortie vers les chemins rapides. Modifier son nom et ses dimensions dans les propriétés, puis construire son terrain.

Pour y accéder depuis le jeu, ajouter un passage depuis une carte existante. Une nouvelle carte n’ajoute pas automatiquement un itinéraire de voyage rapide au graphe du monde.

Les sept cartes de référence du tutoriel doivent rester dans le fichier : `clearing`, `rosee`, `lisiere`, `hunt`, `forest`, `cave_1`, `brume`. Les salles `cave_2` et `cave_3` peuvent être absorbées par fusion.

## 5. Peindre le terrain

### Générer automatiquement une carte

Dans **Cartes, monde et validation**, cliquer sur **Générer une carte**.
Choisir un nouvel identifiant, le nom, les dimensions (8 à 128 cases),
l'ambiance (`forest`, `village`, `cave`), une graine et la densité du décor (0 à 60 %).
Une graine identique avec les mêmes réglages reproduit le même terrain.

Le générateur crée des bosquets, maisons ou massifs rocheux, des chemins et quatre
sorties vers les chemins rapides. Les forêts comprennent une rivière traversée
par un pont. Toutes les cases praticables sont reliées aux sorties. Les PNJ et
spawners restent à placer avec les outils habituels.

La nouvelle carte reste entièrement éditable. **Annuler** retire sa création.
Relier un passage depuis une carte existante pour la rendre accessible, puis
enregistrer le projet. Aucun terrain existant n'est remplacé.

Le rendu 3D ajoute des berges en creux, des socles rocheux, des ombres sous les
décors et des planches aux ponts. Ce relief est visuel ; les déplacements restent
validés par la grille du moteur.

Choisir un outil puis cliquer sur une case. Maintenir le bouton et glisser pour peindre plusieurs cases. Un clic suivi d’un glisser constitue une opération annulable avec **Annuler** ou `Ctrl+Z`.

| Outil | Déplacement | Ligne de vue |
| --- | --- | --- |
| Sol | Praticable | Transparente |
| Arbre, Rocher, Maison, Rempart X, Mur M | Bloqué | Bloquée |
| Eau | Bloqué | Transparente |
| Pont | Praticable | Transparente |
| Chemin | Praticable | Transparente |
| Fleurs, Herbe, Cristal, Camp | Praticable | Transparente |

Peindre une case remplace son ancien terrain et son ancien décor. Cela ne supprime pas les PNJ, passages ou apparitions déjà placés dessus. La sauvegarde refuse qu’un obstacle recouvre une apparition, un PNJ ou un passage.

Pour une rivière : peindre les cases avec **Eau**, puis placer **Pont** aux traversées souhaitées. Les arbres, rochers et maisons sont des obstacles par case, pas des bâtiments avec un intérieur automatique.

**Effacer** retire le terrain, le décor, les passages, les PNJ et les apparitions de la case. **Sol** nettoie uniquement le terrain et le décor.

## 6. Placer et modifier une téléportation

Choisir **Téléportation**, puis cliquer sur une case libre. Pour modifier un passage existant, cliquer sur sa case avec le même outil.

| Option | Utilisation |
| --- | --- |
| Nom affiché | Libellé du passage |
| Carte destination | Identifiant de la carte cible ; la liste propose les cartes du fichier |
| Case d’arrivée x,y | Case où le groupe apparaît dans la destination, par exemple `2,10` |
| Provenance du chemin rapide | Carte d’origine associée à une sortie complète ; aide à choisir le passage lors d’une arrivée par voyage rapide |
| Créer aussi le passage de retour | Ajoute dans la destination un passage vers la carte source |

### Passage entre deux cartes

Sélectionner une destination et renseigner une case d’arrivée praticable. L’arrivée doit être différente des cases de passage déjà présentes dans la destination, pour éviter un aller-retour automatique en boucle.

Le passage se déclenche lorsque le joueur marche sur sa case. Il transporte le groupe. Les ennemis qui ont vu la sortie peuvent poursuivre selon les règles du jeu.

### Passage aller-retour

Cocher **Créer aussi le passage de retour**. Le builder cherche une case libre voisine de l’arrivée pour le passage inverse, et une case libre voisine du passage source pour le retour du groupe.

Les deux cartes doivent disposer de ces cases libres. Sinon, le formulaire affiche une erreur et ne pose aucun des deux passages. Le retour automatique exige deux cartes différentes.

Le passage inverse porte le nom `Retour vers …`. Il est ensuite éditable avec l’outil Téléportation sur la carte destination. Supprimer un passage avec Effacer ne supprime pas automatiquement son inverse : retirer les deux si nécessaire.

### Sortie complète vers les chemins rapides

Laisser **Carte destination** vide. Le groupe quitte la carte locale et revient à la vue générale ; les ennemis ne poursuivent plus.

La case d’arrivée n’est pas utilisée pour cette sortie. **Provenance du chemin rapide** est facultative : elle sert à associer ce passage à la carte d’où vient un voyage rapide. Elle ne crée pas une nouvelle route et ne choisit pas une destination de voyage à votre place.

Le retour automatique n’est pas disponible pour une sortie complète.

## 7. Ajouter des spawners

Choisir **Spawn**, puis cliquer sur une case praticable. Cliquer à nouveau sur cette case avec le même outil pour modifier son spawner.

| Champ | Utilisation |
| --- | --- |
| Espèce | `goblin`, `orc`, `dragon_whelp` |
| Niveau local | Vide : hériter du niveau de la carte ; entier 1–100 : niveau propre au spawner |
| Nombre de créatures | 1 à 5 créatures présentes simultanément |
| Nom affiché | Nom facultatif des créatures de ce spawner |

Chaque spawner peut choisir une espèce différente. Une carte accepte au maximum 64 spawners et 128 créatures au total. Le groupe utilise des cases voisines praticables distinctes autour du point d’apparition. Les statistiques du personnage sont augmentées au niveau choisi ; les attaques ennemies restent pilotées par l’IA tactique commune. Le catalogue `jeuxRPG/maps/mobs.json` définit les espèces disponibles, leurs classes du moteur, rangs, dégâts et matériaux. Les trois espèces utilisent actuellement les matériaux communs `peau` et `croc` de la forge.

Les anciens points d’apparition sans configuration détaillée restent des gobelins. Le repop conserve l’espèce, le niveau, le groupe et la patrouille configurés. Tester une nouvelle session après une modification pour ne pas conserver les anciennes créatures sauvegardées.

### Dessiner une patrouille

1. Choisir **Patrouille** et cliquer sur le spawner.
2. Accepter le remplacement des points pour repartir de zéro ; refuser pour continuer la patrouille existante.
3. Cliquer successivement sur les cases à parcourir. Les numéros affichent l’ordre.
4. Cliquer sur **Fin patrouille**.

Une patrouille contient au maximum 32 points accessibles. Les créatures passent de point en point et recommencent le parcours. Sans point personnalisé, elles utilisent la patrouille automatique du moteur. La poursuite et les recherches prennent la priorité sur la patrouille.

## 8. Ajouter un PNJ

Choisir **PNJ**, puis cliquer sur une case libre. Cliquer à nouveau sur sa case avec cet outil pour modifier ses propriétés.

| Champ | Utilisation |
| --- | --- |
| Identifiant PNJ | Référence unique dans la carte, par exemple `guide_foret` |
| Nom affiché | Nom du personnage |
| Dialogue | Texte renvoyé lors d’une interaction à proximité |
| Joueur lié | Vide : PNJ fixe ; `leader` : premier joueur du groupe ; identifiant joueur : propriétaire précis |

Les PNJ liés suivent leur propriétaire et accompagnent le groupe entre les zones. Le propriétaire doit être présent et vivant. Les PNJ personnalisés sont pacifiques ; ils ne disposent pas encore d’une IA de combat ou d’un générateur de quêtes.

Ne pas réutiliser les identifiants `mira` et `forge` pour un nouveau personnage : ils sont utilisés par les interactions du tutoriel. Les PNJ d’escorte devraient avoir des identifiants distincts dans toutes les cartes pour éviter des collisions lorsqu’ils accompagnent le groupe.

Les invocations sont créées par les compétences en jeu, pas par l’outil PNJ. Sans cible ni contrôle manuel, elles suivent aussi leur propriétaire.

## 9. Inspecter, corriger et enregistrer

**Inspecter** affiche les données des objets de la case. Pour changer leurs propriétés, utiliser Téléportation ou PNJ plutôt qu’Inspecter.

- **Annuler** ou `Ctrl+Z` : revient sur les dernières modifications, dans la limite de 30 opérations.
- **Enregistrer** ou `Ctrl+S` : écrit le fichier courant ; demande un chemin à la première sauvegarde.
- **Enregistrer sous** : écrit dans un autre fichier.
- **Ouvrir** : charge un fichier validé. Enregistrer les modifications en cours avant d’ouvrir un autre fichier.

La fermeture de la fenêtre demande confirmation si des modifications ne sont pas enregistrées.

La sauvegarde valide notamment les dimensions, coordonnées, destinations, cases d’arrivée, obstacles, identifiants des PNJ et l’accessibilité des passages, PNJ et apparitions. Elle remplace le fichier seulement après une validation réussie.

## 10. Charger le résultat dans le jeu

Enregistrer dans `maps.json`, arrêter le serveur puis lancer dans PowerShell :

```powershell
$env:RPG_MAPS_FILE = (Resolve-Path .\maps.json).Path
python main.py
```

La variable doit être définie dans le terminal qui lance le serveur. Le serveur recharge le fichier à chaque démarrage, pas en direct pendant l’édition.

Tester avec une nouvelle session pour voir l’ensemble des nouvelles apparitions et interactions. Les sessions existantes conservent les ennemis, compagnons et zones explorées sauvegardés ; leurs positions devenues impraticables sont replacées après une modification de géométrie.

Pour revenir aux cartes intégrées :

```powershell
Remove-Item Env:RPG_MAPS_FILE -ErrorAction SilentlyContinue
python main.py
```

## 11. Exemple : relier Rosée à un jardin

1. Créer `jardin_rosee` et lui donner le nom « Jardin de Rosée ».
2. Peindre son décor en gardant des chemins praticables.
3. Choisir une case d’arrivée libre, par exemple `2,10`.
4. Revenir à Rosée et choisir une case libre pour le passage.
5. Avec Téléportation, nommer le passage « Jardin », choisir `jardin_rosee`, saisir `2,10` et cocher le retour automatique.
6. Dans le jardin, placer un PNJ `guide_jardin` avec dialogue et `leader` comme joueur lié.
7. Enregistrer, charger le fichier et démarrer une nouvelle session.
8. Marcher sur le passage dans Rosée, vérifier l’arrivée, le suivi du guide et le passage de retour.

## 12. Résoudre les problèmes courants

| Problème | Vérification |
| --- | --- |
| Je vois toujours l’ancien nom | Mettre à jour le paquet, enregistrer le bon fichier, définir RPG_MAPS_FILE puis redémarrer le serveur |
| Le nom entre crochets ne change pas | Il s’agit de l’identifiant stable ; le nom affiché se modifie dans Propriétés carte |
| Une option TP manque | Mettre à jour vers 0.11.0a3 ou ultérieur ; les options sont proposées aussi pour les anciens passages |
| Arrivée sur un obstacle ou hors carte | Choisir une case de sol, pont ou chemin dans les limites de la destination |
| Boucle de téléportation | Choisir une arrivée voisine du passage plutôt que sa case exacte |
| Retour automatique impossible | Libérer une case voisine de chaque extrémité ; vérifier que les destinations sont différentes |
| Point inaccessible | Ouvrir un chemin ou ajouter un pont ; le moteur interdit la traversée diagonale des coins d’obstacles |
| Objets hors carte après redimensionnement | Rétablir temporairement les dimensions, retirer les objets concernés, puis réduire la carte |
| Le PNJ ne suit pas | Vérifier son joueur lié, l’identifiant du joueur et sa présence dans le groupe |
| Les gobelins n’ont pas changé | Tester dans une nouvelle session ; les anciennes zones sont sauvegardées |
| Tkinter ne démarre pas | Vérifier l’installation Tcl/Tk et la présence d’un affichage de bureau |

Le builder ne modifie pas les tables de classes, les compétences ou le graphe des routes rapides. Il permet de régler la difficulté des cartes via les niveaux et les spawners.

## 13. Catalogue JSON du dépôt

Les cartes et catalogues intégrés au package sont stockés dans `jeuxRPG/maps/` :
`world.json` contient les cartes fixes, `encounters.json` les terrains de
rencontres rapides, et `mobs.json`, `content.json` et `classes.json` les
catalogues associés. Ce répertoire est le catalogue livré avec le package ;
il n'existe pas de dossier `maps/` équivalent à la racine du dépôt.

En mode autonome, `python -m jeuxRPG.multiplayer.map_editor` charge les cartes
intégrées et demande un chemin lors de la première sauvegarde. Pour ouvrir
explicitement le catalogue du dépôt, passer son dossier en argument :

```powershell
python -m jeuxRPG.multiplayer.map_editor .\jeuxRPG\maps
```

Le chargement d'un dossier lit les fichiers JSON de ce dossier et sélectionne
les données de cartes (`kind: fields`). Les identifiants de cartes doivent
être uniques. L'éditeur autonome enregistre ensuite l'ensemble chargé dans un
fichier JSON choisi par l'utilisateur ; ne placez pas cet export dans le
catalogue source si cela crée des identifiants dupliqués.

Le serveur accepte un fichier JSON ou un dossier de catalogues dans
`RPG_MAPS_FILE` :

```powershell
$env:RPG_MAPS_FILE = (Resolve-Path .\jeuxRPG\maps).Path
python main.py
```

Pour revenir aux cartes intégrées par défaut, supprimer la variable
`RPG_MAPS_FILE` avant de redémarrer le serveur.

Les trois secteurs initiaux sont `clearing`, `clearing_trail` et
`clearing_road`. Leurs quatre colonnes communes sont identiques ; les passages
permettent d'avancer et de revenir. Seul le dernier secteur rejoint les chemins
rapides. Les champs `world_origin` et `overlap_columns` gardent la référence du
chevauchement. Le builder conserve ces champs, mais ne synchronise pas
automatiquement les modifications des bords communs : reporter le terrain dans
les deux cartes concernées.

Consulter le [dossier des cartes](../jeuxRPG/maps/README.md) et la
[vue d'ensemble](STARTING_MAPS.svg).


## 14. Zones et héritage des niveaux

À la création, la fenêtre **Propriétés carte** s’ouvre aussi pour définir la zone et les niveaux. Une carte peut être la racine de sa propre zone ou être rattachée à une autre carte du catalogue.

| Champ | Rôle |
| --- | --- |
| Zone de rattachement | Identifiant de la carte racine ou d’un secteur rattaché ; son propre identifiant crée une zone indépendante |
| Niveau de zone | 1–100 ; utilisé sur la carte racine de la zone |
| Niveau local | Vide : héritage de la zone ; 1–100 : surcharge pour cette carte |

Priorité : **niveau du spawner > niveau local de la carte > niveau de la zone**. Les rattachements peuvent former une chaîne, mais les cycles et les références inexistantes sont refusés. Changer le niveau d’une zone met à jour les cartes et spawners qui en héritent au prochain chargement du serveur.

Certaines cartes déjà fournies conservent un niveau local explicite pour maintenir leur équilibrage. Vider ce champ permet de rétablir l’héritage. Définir le niveau de zone sur un secteur secondaire ne change pas la racine : modifier les propriétés de la carte racine.

Les données correspondantes sont `zone_id`, `zone_level` et `level`. Les coordonnées simples restent dans `spawns` ; les options individuelles sont dans `spawners`, avec `position`, `mob_id`, `level`, `count` et éventuellement `patrol`.

## 15. Outils de construction avancée

- **Recherche** : filtre par nom ou identifiant, sans tenir compte de la casse.
- **Zone** : filtre par zone racine, y compris ses secteurs rattachés.
- **Niv. min / max** : filtre par niveau effectif de la carte. Laisser vide pour ne pas limiter.
- **Pinceau 1, 3 ou 5** : peint un carré de cette taille à partir de la case cliquée ; fonctionne aussi avec Effacer. Les outils d’entités et de patrouille restent précis à une case.
- **Décor / Spawns / PNJ / Passages** : masquer ou afficher ces éléments dans le canevas, sans les supprimer ni changer les collisions.
- **Dupliquer** : crée une copie indépendante avec un nouvel identifiant. Les objets sont copiés et le rattachement de zone est conservé ; l’origine globale et le chevauchement sont retirés pour ne pas superposer involontairement deux scènes.
- **Supprimer carte** : autorisé pour une carte facultative qui n’a plus de passage entrant ni de secteur rattaché. Les cartes essentielles du tutoriel sont protégées.
- **Valider** : contrôle les cartes sans écrire de fichier, avec niveaux, espèces, groupes et patrouilles en plus des coordonnées et accès.
- **Synchroniser les raccords** : copie le terrain et le décor de la carte courante vers les bandes géométriques communes des voisins de la même zone. Les spawners, PNJ et passages restent propres à chaque carte. Cette opération est annulable ; valider ensuite pour vérifier qu’aucun objet du voisin n’a été recouvert.

Les murs et remparts ne sont pas destructibles pour le moment. Les spawners ne proposent pas encore de vagues programmées, de conditions de quête ou de tirage pondéré entre plusieurs espèces. Le repop utilise le délai global du moteur.


## Créer des secteurs qui se chevauchent

Sélectionnez la carte de départ, puis **Créer un secteur relié**. Choisissez un identifiant inédit, une direction (est, ouest, nord, sud) et le nombre de cases partagées (4 par défaut). Le nouveau secteur reprend les dimensions, l’ambiance et la zone du précédent. Le décor du raccord est copié, les coordonnées globales sont calculées et les passages aller-retour sont placés automatiquement aux bords. Les cases de passage et d’arrivée sont dégagées, ainsi qu’un chemin d’accès vers le passage existant. Un passage déjà placé sur cette même case est remplacé.

Peignez ensuite le reste du secteur, renommez-le avec **Propriétés carte**, puis enregistrez. **Synchroniser les raccords** reporte les modifications du décor partagé vers les secteurs voisins. Les PNJ et spawners restent propres à chaque carte. Pour des salles indépendantes comme une grotte, utilisez plutôt l’outil **Téléportation** : aucun chevauchement n’est nécessaire.

## Assembler les cartes comme des blocs

Cliquez sur **Assemblage des cartes**. Une fenêtre affiche toutes les cartes sous forme de blocs avec un aperçu du terrain, leur identifiant et leurs coordonnées globales en cases. Les cartes sans coordonnées sont rangées provisoirement sur une grille ; ce rangement n’est écrit que lorsque vous déplacez ou alignez un bloc.

- **Grille de placement** : le fond affiche les cases du repère global (repères principaux tous les 10 blocs, puis une maille par case lorsque le zoom est suffisant). Le déplacement s’aligne sur une case entière, y compris pour les coordonnées négatives. La grille sert au placement ; elle ne crée aucun raccord.
- **Glisser un bloc** : déplacer sa position globale, avec un pas d’une case. Cela change son placement dans l’assemblage et ses futurs chevauchements, sans modifier ses téléportations existantes.
- **Molette** : zoomer autour du pointeur, dans un repère global fixe. Déplacer un bloc vers le haut ou la gauche ne recale plus les autres blocs. Bouton central maintenu : déplacer la vue. Les barres de défilement permettent de parcourir l’ensemble.
- **Double clic** : retourner à l’éditeur de terrain sur cette carte.
- **Coller / espacer** : choisir une carte de référence, une direction et une distance. `0` colle les bords ; une valeur positive sépare les blocs ; une valeur négative les fait se chevaucher. Les deux blocs conservent leur zone respective.
- **Créer une zone** : définir identifiant, nom, dimensions, ambiance et niveau. Le nouveau bloc constitue une zone racine indépendante, placée à côté de la sélection. Ses futurs secteurs héritent de son niveau.
- **Raccorder** : sélectionner le bloc de départ, cliquer **Raccorder**, puis cliquer le bloc destination. Choisir le type et le nom. Pour un passage ou trajet, cliquer la case de départ puis la case d’arrivée dans les fenêtres de sélection. Si le retour est demandé, cliquer son propre départ puis sa propre arrivée. Les quatre cases sont choisies indépendamment ; une arrivée doit être distincte d’un passage. Indiquer ensuite la durée en minutes de jeu pour un trajet. Annuler une étape ne modifie rien. Échap ou **Annuler raccord** abandonne la sélection de destination.
- **passage** : liaison immédiate entre deux cartes, sans durée. C’est un point d’accroche manuel : les origines des deux blocs doivent partager la même coordonnée X ou Y (même axe horizontal ou vertical). La distance entre les cartes est libre. La règle est vérifiée uniquement lors de la création d’un nouveau raccord manuel ; elle ne revalide pas les passages déjà présents ni les passages internes des labyrinthes.
- **trajet** : même règle d’alignement que le passage pour ses points d’accroche manuels. Il utilise des cases de départ et d’arrivée et une durée de marche. Le jeu affiche le trajet puis entre sur la case choisie à son terme. Le ratio 1:3 s’applique ; aucun ennemi ne poursuit sur ce trajet rapide.
- **rapide** : relais sur la carte générale entre deux zones racines, sans ajouter de téléportations et sans contrainte d’alignement des blocs. Indiquer la durée ; la distance est calculée à 6 km/h. Les chemins sont représentés par des flèches jaunes pointillées. Une zone voisine devient connue lorsque la zone de départ a été visitée, en respectant le sens du lien.
- **Supprimer un raccord** : choisir une liaison sortante. La case **Supprimer aussi le sens inverse** retire aussi le retour. Décochée, elle retire seulement le sens depuis la sélection ; cochée, les deux sens du raccord sont retirés. Les trois chemins obligatoires du tutoriel restent protégés. Si le dernier passage d’une carte est supprimé, une sortie vers les chemins rapides est conservée pour éviter un blocage.
- **Fusionner dans la sélection** : absorber une autre carte de la même zone dans le bloc sélectionné. La fusion est préparée et validée avant confirmation, puis peut être annulée avec **Annuler**. Le bloc absorbé disparaît du catalogue.

Une fusion conserve l’identifiant, le nom, l’ambiance et les propriétés de la carte sélectionnée. Les terrains sont réunis selon leurs coordonnées globales ; dans une partie commune, le terrain de la sélection a priorité. Un espace entre deux blocs devient du sol libre. Les apparitions, patrouilles, PNJ et passages externes sont décalés ; les téléportations entre les deux anciennes cartes sont supprimées. Les arrivées depuis les autres cartes sont recalculées. Les niveaux des spawners sont conservés explicitement.

La fusion est refusée si elle dépasse 128 × 128 cases, si les cartes n’ont pas la même taille de case ou la même zone, si deux spawners ou passages se superposent, si des PNJ ont le même identifiant, ou si la validation détecte un accès bloqué. Les sept cartes de référence du tutoriel peuvent recevoir une fusion mais ne peuvent pas être absorbées et supprimées. Aucun échec de fusion ne modifie les données.

Enregistrez depuis la fenêtre d’assemblage ou l’éditeur principal. Les positions et cartes fusionnées sont stockées dans les JSON. Redémarrez ensuite le serveur ; pour vérifier une fusion, utilisez une nouvelle session de jeu, car les sessions existantes peuvent encore référencer l’ancienne carte.

## Trajets rapides, rues et durée de voyage — alpha 0.11.0a8

**Trajets / rues** ouvre le plan des déplacements de la carte générale. La liste supérieure affiche les chemins avec leur distance, durée totale en jeu et durée réelle. Sélectionnez un chemin puis **Modifier le chemin**, ou ajoutez un nouveau chemin entre deux zones. Modifiez la distance en kilomètres ou la durée à pied en minutes de jeu. Si vous modifiez la durée, elle a priorité sur la distance ; la conversion utilise 6 km/h. Le ratio 1:3 s’applique au temps réel. Une téléportation de proximité entre cartes reste instantanée : ces réglages concernent les voyages sur les chemins rapides.

Dans la liste inférieure, choisissez la ville ou zone, puis ajoutez, renommez, supprimez ou réordonnez ses rues. Le champ **Bâtiments dans l’ordre** accepte les identifiants séparés par des virgules : la place est reliée à la rue, puis les bâtiments se suivent dans cet ordre. **Place centrale** change son identifiant. Ce plan règle les connexions sur la carte générale ; peignez séparément les chemins et bâtiments du terrain fixe avec les pinceaux. Les bâtiments sans interaction propre restent décoratifs dans le plan général.

Cliquez **Appliquer**, puis enregistrez les cartes et redémarrez le serveur. Les routes sont stockées sous `clearing.travel_routes`, et chaque plan local sous `village_streets` dans la carte correspondante. Les trois chemins rapides du tutoriel sont conservés ; leur distance, durée et nom peuvent être modifiés. Un plan contenant des identifiants dupliqués ou une distance invalide est refusé.

## Choisir les TP sur les cartes

**TP par clics** ouvre la carte de départ : choisissez une carte dans la liste et cliquez une case praticable. Nommez le passage et choisissez la destination. Cliquez ensuite sa case d’arrivée sur la carte de destination. Si le retour est activé, cliquez également la case de départ du retour puis sa case d’arrivée sur la carte d’origine. Les quatre cases sont donc choisies explicitement. Annuler une étape abandonne l’opération sans créer de passage partiel.

L’outil **Téléportation** propose aussi la case **Choisir les arrivées et le retour sur les cartes**. Désactivez-la pour garder la saisie des coordonnées et le retour voisin automatique des versions précédentes. Une destination vide crée une sortie complète vers la carte générale. Les cases d’arrivée ne doivent pas être des cases de TP, pour éviter de repartir aussitôt en boucle.

## Déplacer les objets et les patrouilles

Sélectionnez **Déplacer**, puis glissez un PNJ, un TP, un spawner, un décor ou un point de patrouille vers une autre case. Si plusieurs objets occupent la même case, choisissez celui à déplacer. Un clic de sélection suivi d’un clic sur la destination fonctionne aussi. Les points de patrouille sont les numéros orange affichés lorsque le calque Spawns est visible.

Déplacer un spawner décale également sa patrouille. Déplacer un point orange ne change que ce point. Déplacer un TP change sa case de départ ; sa destination et son arrivée restent celles que vous avez configurées. Déplacer un arbre, rocher, maison, mur ou rempart déplace également sa collision. Une opération vers une case bloquée, hors carte ou qui rend le catalogue invalide est refusée. Ctrl+Z annule le déplacement.

## Fusionner les grottes

Dans **Assemblage des cartes**, collez d’abord les salles pour obtenir le placement souhaité. Sélectionnez **cave_1**, puis absorbez **cave_2**, et enfin **cave_3** avec **Fusionner dans la sélection**. Les deux salles absorbées peuvent désormais disparaître du catalogue ; la première reste la carte de référence du tutoriel. Les passages externes et arrivées sont recalculés. La limite finale reste 128 × 128 cases. Utilisez une nouvelle session de jeu après fusion.

## Aperçu du rendu final et orientation des ponts — alpha 0.11.0a9

**Aperçu rendu final** ouvre dans le navigateur une page autonome avec le même rendu de terrain que le jeu : arbres, maisons, rochers, eau, ponts, murs et remparts. Aucun serveur de jeu n’est nécessaire. Les modifications non enregistrées sont incluses. Le sélecteur permet de consulter toutes les cartes de l’instantané ; la molette ou les boutons règlent le zoom, le glisser déplace la vue et **Vue entière** réinitialise le cadrage. Désactivez les repères pour voir seulement le décor.

L’aperçu est figé : après une modification dans le builder, cliquez à nouveau **Aperçu rendu final** pour générer une vue à jour. Il présente le terrain et les positions éditées, sans simuler les déplacements des PNJ, les combats ou le brouillard de découverte des joueurs.

Le réglage **Pont °** choisit l’orientation lors du placement avec le pinceau Pont : `0` ou `180` pour un pont orienté nord-sud, `90` ou `270` pour est-ouest. L’outil **Rotation pont** permet ensuite de cliquer un pont existant pour le tourner de 90°. Pour changer une traversée composée de plusieurs cases, tournez chacune des cases ou repeignez l’ensemble avec l’angle choisi. Les flèches ↕ / ↔ de l’éditeur indiquent le sens ; l’aperçu montre les planches et les rambardes.

Les orientations sont stockées dans `bridge_rotations` sous forme de `{ "position": [x,y], "rotation": 90 }`. Une case sans orientation explicite conserve l’ancien rendu à 0°. Les rotations restent conservées lors des duplications, synchronisations de raccords et fusions. Effacer ou remplacer une case de pont retire son orientation. La rotation est visuelle et ne modifie pas les collisions ni les chemins traversables. Enregistrez puis redémarrez le serveur pour appliquer le changement dans le jeu.

## Outils contextuels — alpha 0.11.0a11

**Terminer la patrouille** apparaît uniquement quand l’outil Patrouille est actif et qu’un spawner de la carte courante est en cours d’édition. Changer d’outil masque ce bouton. Le zoom de l’éditeur de terrain conserve également le point visé (molette), ou le centre de la vue (boutons +/−).

### Contrôle des accès avant enregistrement

Le builder vérifie les déplacements depuis chaque arrivée de téléportation. Une sortie, un spawner ou l'accès à un PNJ/atelier séparé par une rivière sans pont ou par un obstacle empêche l'enregistrement. Le message indique la carte, l'arrivée concernée et la position inaccessible. Une carte sans sortie est également refusée. Les déplacements en diagonale ne permettent pas de couper les coins des obstacles.

Les secteurs rattachés à un village participent au réseau des déplacements rapides. Le rattachement à Rosée ne signifie pas que le personnage est déjà sur la place du village : quitter la forêt puis sélectionner Rosée rejoint bien l'entrée du village.


## Interface a21 : une seule fenêtre

Le builder intégré au contrôleur, ses formulaires, l’assemblage, les trajets et rues et la sélection graphique des TP utilisent la même fenêtre. **← Retour** revient à la vue précédente ; dans un formulaire, revenir annule la saisie. Les dialogues système pour choisir un fichier restent ceux de votre système.

La palette est repliable : **Décoration → Végétaux / Minéraux / Constructions**, **Terrain et eau**, **PNJ et créatures → PNJ / Spawn / Patrouille**, **Passages**. Le pinceau apparaît pour les outils de peinture ; la rotation apparaît pour les ponts. Recherche, filtres, calques et actions avancées sont repliés à l’ouverture. Le panneau des outils possède sa propre barre de défilement.

Dans **Cartes, monde et validation → Carte générale / points**, choisissez la carte générale ou les points d’un lieu. Glissez un cercle pour modifier sa position, y compris l’entrée du lieu. Sélectionnez un point puis **Modifier le nom** ou double-cliquez pour changer son nom affiché. Les positions sont enregistrées dans `world_view` du JSON de la zone ; elles ne déplacent pas les cases physiques, les PNJ ou les TP de la carte d’exploration. Les connexions restent définies par **Trajets / rues**. Le jeu ajuste le cadre du plan aux positions choisies.

Enregistrez le projet puis redémarrez le serveur pour voir ces modifications en jeu. **Annuler modification** permet de revenir sur un déplacement du plan. L’aperçu rendu final ouvre explicitement le navigateur pour utiliser le rendu du client.


### Cartes, zones et portes de voyage

Une zone regroupe plusieurs cartes sans imposer de passage entre elles. Dans « Zones / carte générale », créez une zone, puis une carte dans cette zone. Ouvrez la carte sélectionnée pour placer les PNJ, apparitions d’ennemis et passages. Le plan des points affiche les passages réellement définis entre cartes ; glisser un point modifie sa position sur le plan, sans créer de passage.

Dans les propriétés d’une carte, choisissez son type : `exploration` ou `combat`. Une carte de combat utilise les mêmes outils de terrain que les autres cartes.

Pour relier deux zones, choisissez « Relier deux zones », puis les cartes et leurs portes de départ et d’arrivée. Les portes proposées sont les sorties complètes de chaque carte, placées avec l’outil de passage. Plusieurs portes et plusieurs trajets sont possibles. Les coordonnées choisies doivent être praticables.

Dans « Trajets / rues », chaque chemin rapide possède une carte de départ, une carte d’arrivée, leurs portes et une carte de combat facultative. Une rencontre pendant ce voyage utilise automatiquement ce terrain de combat ; le voyage reste en attente pendant le combat et reprend ensuite. Sans carte configurée, les terrains de rencontre habituels sont conservés. Pour les anciens trajets sans portes explicites, l’arrivée conserve son comportement automatique.

Enregistrez le projet et redémarrez le serveur pour appliquer ces changements au jeu.

Dans les formulaires de trajet, le bouton « Créer / choisir sur la carte » ouvre une grille interactive pour chaque porte. Cliquez une case praticable : les coordonnées sont remplies automatiquement et une nouvelle porte sera créée à la validation du trajet (ou à « Appliquer » dans Trajets / rues). Une porte existante peut être réutilisée ; un passage ou un PNJ n’est pas remplacé. Annuler le formulaire ne crée aucune porte.

Le projet éditable livré avec cette branche se trouve dans `projects/authored/`. Ouvrez ce dossier dans le controller pour modifier ce catalogue. Les données du jeu installé restent dans `jeuxRPG/maps/`.

Les tests de structure du monde n’imposent pas un nombre de zones ou de cartes.
Une nouvelle zone est acceptée dès que ses cartes sont accessibles depuis le
départ et disposent d’un chemin de retour. Un passage à sens unique est valide
si un autre chemin permet de revenir. Les destinations, les portes d’arrivée,
les chemins praticables et l’affichage des cartes dans leur zone sont vérifiés.
Les scénarios particuliers (quête, boss, labyrinthe) conservent leurs règles.

Après ajout et export du projet vers `jeuxRPG/maps/`, vérifier ces invariants avec
`python -m pytest test/world/test_world_connectivity.py test/builder/test_builder_zone_views.py test/world/test_logical_zones.py test/world/test_region_extensions.py -q`.

### Atelier de création — navigation

Les catalogues sont regroupés par domaine dans la navigation latérale. Sélectionnez une ligne pour voir son nom, son identifiant et son résumé ; double-cliquez pour modifier. Les opérations avancées et destructives sont dans les menus secondaires. Enregistrer et Vérifier le projet restent disponibles en haut. Le Builder de cartes reste accessible depuis la navigation.

### Modèles 3D importés

Copier les GLB dans `dist/blender-rpg/environment/`, puis lancer `python -m scripts.compile_blender_models`. Dans le Builder, ouvrir Modèles 3D importés, actualiser le catalogue, choisir le modèle et l’outil de placement. Régler l’échelle, la rotation en degrés et la hauteur en cases. La collision facultative bloque uniquement la case centrale ; pour un grand bâtiment, peindre les autres cases de collision séparément. Les anciens décors restent inchangés. Le pack compilé doit accompagner les cartes exportées.

### Aperçu navigateur 3D

L’aperçu autonome embarque le pack de modèles compilé et réutilise la géométrie du moteur de jeu. La vue 3D s’ouvre par défaut si WebGL est disponible ; le bouton permet de revenir à la vue 2D. La molette règle le zoom, le glissement déplace la caméra et les repères PNJ/spawns/TP peuvent être masqués. Les modifications non enregistrées sont incluses dans l’instantané. Recompiler les nouveaux GLB avant d’ouvrir l’aperçu.

Les modèles importés occupent désormais une emprise calculée depuis les sommets du pack, l’échelle et la rotation. Le Builder affiche ses cases, bloque les chevauchements, déplace et efface l’ensemble du modèle. La collision facultative concerne toute l’emprise. Les anciens placements sans emprise restent compatibles (une case) ; les replacer pour calculer leur emprise. Déplacer est l’outil initial ; glisser le fond déplace la vue, glisser un objet le déplace, Échap quitte l’outil de peinture.

Pour modifier l’orientation après placement, sélectionner « Tourner un modèle de 90° » puis cliquer sur une case de son emprise. Le Builder recalcule les collisions et refuse une rotation qui chevauche un obstacle ou dépasse de la carte. Ctrl+Z annule la rotation. Les collisions des modèles importés ne produisent plus de rochers de substitution dans le rendu 3D.


### Grille de l'assemblage : zoom, déplacement et grandes coordonnées

La grille est dessinée dans le même repère mondial que les cartes. Le panoramique déplace donc les cartes et les lignes par le même mécanisme de viewport ; il ne modifie aucune coordonnée enregistrée. Après chaque zoom, le Builder recalcule la zone visible à partir du viewport repositionné autour du pointeur, puis redessine la grille dans cette zone.

Le dessin de la grille est limité à la fenêtre visible, même lorsque les cartes sont séparées par de très grandes coordonnées positives ou négatives. Le nombre de lignes dépend ainsi de la taille du viewport et du pas de grille, et non de la distance totale entre les cartes. Les cartes et leurs données restent dessinées et enregistrées dans leurs coordonnées mondiales inchangées.

Validation automatisée reproductible :

```bash
python -m pytest test/world/test_map_assembly.py test/world/test_map_links.py -q
```

Les tests couvrent les coordonnées éloignées dans les deux signes, le magnétisme après déplacement, le maintien de la position mondiale sous le pointeur lors de zooms répétés, le suivi du viewport après panoramique, le défilement horizontal, le recalcul de la grille après redimensionnement de la fenêtre et un contrôle déterministe du nombre de lignes tracées sur un assemblage de très grande étendue. Ce dernier contrôle mesure le travail de dessin (nombre d'éléments Canvas), pas une durée murale dépendante de la machine.

Contrôle visuel manuel : ouvrir l'assemblage, zoomer plusieurs fois sur une carte, déplacer la vue avec le bouton central, puis déplacer une carte et la relâcher. Les repères doivent rester superposés au même repère mondial ; la position affichée et enregistrée de la carte doit rester entière. Répéter avec des cartes placées vers des coordonnées de plusieurs centaines de milliers, positives et négatives.

Le protocole détaillé T7 à T9, les relevés à effectuer et le modèle de compte rendu pour l’issue #167 sont dans [BUILDER_ASSEMBLAGE_CONTROLES_MANUELS.md](BUILDER_ASSEMBLAGE_CONTROLES_MANUELS.md).

## Assistant IA

L’éditeur de cartes propose un panneau **Assistant IA** en mode conseil. Configuration du fournisseur, contexte transmis, limites et vérifications : [documentation de l’assistant IA](BUILDER_AI.md).
