# Modèles Blender animés

Pack créé le 26 novembre 2026 à partir des sprites originaux du projet et de la
référence isométrique fournie. La référence guide proportions, rendu mat et
lisibilité ; les géométries, personnages et décors sont originaux.

## Ouvrir

Double-cliquer sur `ouvrir-modeles-3d.cmd` à la racine. Il ouvre la scène de
démonstration dans le Blender portable installé dans `.toolchains/`.

- `projects/3d/sprite_pack.blend` : galerie éditable, meshes, squelettes,
  groupes de sommets et pistes NLA.
- `projects/3d/rosee_diorama.blend` : scène isométrique originale avec rivière,
  pont, tour, maison, arbres, rochers et personnages du projet.
- `dist/blender-rpg/` : GLB, palettes, associations et rendus de présentation.
- `dist/blender-rpg/entities/` : personnages équipés et teintés selon le catalogue.
- `dist/blender-rpg/environment/` : huit décors réutilisables.
- `dist/blender-rpg/classes_overview.png` : comparaison sprites / modèles des cinq classes.
- `dist/blender-rpg/animations.gif` : aperçu animé des cinq clips réimportés.
- `dist/rosee-modeles-3d.zip` : archive des sources, exports, aperçus et guide.
- `projects/3d/art-direction.json` : direction artistique et conventions.

Blender **5.3.0 Windows x64 portable** provient du serveur officiel :
`https://download.blender.org/release/Blender5.3/blender-5.3.0-windows-x64.zip`.
Son archive a été contrôlée avec le fichier SHA-256 publié sur le même serveur :
`3ac567a63d59d9934f7b9213bfb27ba05760e1fb366f8f55c381573ec3eabfa8`.
L'installation est locale au projet ; elle n'a pas besoin d'association de
fichiers ou d'installation d'extensions Blender.

## Contenu et conventions

Les 48 dessins sources donnent 34 corps de personnages/créatures, 11 armes et
trois objets. Les 97 associations existantes sont aussi exportées comme modèles
équipés et teintés. Le manifeste conserve les identifiants du catalogue, les
armes et les couleurs de chaque association. Le pack couvre notamment les cinq
classes jouables, les gobelins, orcs, squelettes, golems, animaux, insectes et
créatures volantes.

Chaque personnage animé possède cinq clips : `Idle`, `Walk`, `Attack`, `Hit`,
`Death`, à 24 images/seconde. Les deux premiers sont bouclés, la mort reste dans
sa pose finale. La marche est sur place : le jeu doit piloter le déplacement.
Armes et objets isolés n'ont pas de clips artificiels ; les armes des personnages
suivent les mains du squelette.

Les meshes utilisent un matériau mat et des couleurs de sommets, sans textures
externes. Chaque pièce est pondérée sur son os : articulation rigide adaptée
aux volumes low-poly, sans simulation de tissu. Les visages, oreilles, casques,
robes, types d'armes et couleurs viennent des identités des sprites, sans
extrusion de leur grille de pixels.

Blender utilise Z vertical et -Y vers l'avant ; les GLB utilisent Y vertical et
+Z vers l'avant. Un humanoïde chibi mesure environ 1,5 unité. Les coordonnées
des GLB restent locales, même si la galerie Blender répartit les modèles en grille.

Dans Blender, sélectionner un squelette puis utiliser l'éditeur NLA pour activer
la piste voulue. Seule `Idle` est active par défaut ; couper les autres pistes
pour examiner un clip seul. Espace lance la lecture de la timeline.

## Régénérer

Les scripts Blender utilisent le Python inclus avec Blender, pas le venv du jeu.
À la racine, dans PowerShell :

```powershell
# Pilote avant de produire une famille complète
.\scripts\blender.cmd --background --python-exit-code 1 --python scripts/blender_rpg_pack.py -- --only chevalier_original corps_mage gobelin_original --render --output dist/blender-pilot

# Pack complet, y compris les personnages équipés
.\scripts\blender.cmd --background --python-exit-code 1 --python scripts/blender_rpg_pack.py -- --render --output dist/blender-rpg

# Scène de présentation, puis réimport et rendu des clips du GLB exporté
.\scripts\blender.cmd --background --python-exit-code 1 --python scripts/blender_rpg_preview.py -- --directory dist/blender-rpg
.\scripts\blender.cmd --background --python-exit-code 1 --python scripts/blender_rpg_preview.py -- --directory dist/blender-rpg --motion
```

`--only` réserve une galerie pilote séparée. Le pack complet réécrit ses propres
GLB et son `.blend` généré : conserver une copie distincte avant des retouches
manuelles. Il ne réécrit pas les catalogues, sprites ou sauvegardes du jeu.

## Contrôler

```powershell
.venv-reprise\Scripts\python.exe scripts/verify_blender_pack.py dist/blender-rpg
.venv-reprise\Scripts\python.exe -m pytest -q test/assets/test_blender_pack.py
npm install --prefix .data/blender/validator --no-audit --no-fund gltf-validator@2.0.0-dev.3.10
node test/e2e/node/verify_blender_gltf.cjs dist/blender-rpg
.venv-reprise\Scripts\python.exe scripts/present_blender_pack.py dist/blender-rpg
```

Les contrôles examinent les poids, les triangles dégénérés, les valeurs finies,
les fichiers embarqués, les clips réellement animés, les raccords des boucles et
la couverture des associations. Le validateur Khronos contrôle aussi la
conformité glTF. Les exports utilisent des meshes racines pour éviter de faire
dépendre le skinning d'une transformation de parent ignorée par glTF.

Résultat du pack livré, vérifié le 27 novembre : **162 GLB, 620 clips d'animation**, zéro erreur et zéro
avertissement Khronos. Le plus grand mesh exporté compte **2 026 triangles**.
Les contrôles Python passent sur les 154 personnages et objets du manifeste ; les huit décors complètent les 162 GLB. Quatre tests de
régression vérifient notamment qu'une boucle rompue, des poids incorrects ou un
fichier tronqué sont refusés. Les cinq clips du chevalier équipé ont été rendus
après réimport du GLB final dans Blender et inspectés sur une planche de poses.

Les sources sont livrées comme créations originales CC0-1.0, issues des sprites
CC0 du dépôt. Les outils de création gardent leurs licences respectives.

## Intégration au jeu

Les modèles sont maintenant utilisés par la scène du jeu, y compris en solo
hors ligne. Le compilateur `scripts/compile_blender_models.py` lit les GLB et
produit `jeuxRPG/multiplayer/web/models_3d_data.js` : 162 assets, 92 géométries
et squelettes distincts après déduplication, environ 4,3 Mo. Les positions et
normales sont quantifiées ; les couleurs mates et clips viennent des GLB.

`models_3d.js` interprète les squelettes articulés, les interpolations linéaires
et constantes, et les rotations quaternioniques. `scene_3d.js` sélectionne les
clips Idle, Walk, Attack, Hit et Death depuis les états visuels du moteur.
Les associations corps/arme/teinte restent celles du catalogue. Une arme
remplacée en jeu est attachée à la main du modèle de corps correspondant.
Les casques du chevalier et des gardes enveloppent le crâne, les tempes et la
nuque. Une ouverture laisse les yeux visibles au-dessus de la visière ; les
joues et le nez sont protégés. Leurs armures comprennent aussi des protections
d'avant-bras, de hanches, de genoux et de tibias. Les capuches de l'archer, du
prêtre, du nécromancien et de la liche couvrent également l'arrière de la tête.
Le test WebGL vérifie la couverture du crâne et de la nuque par intersection
avec les triangles livrés ; le contrôle navigateur produit les vues de face,
de profil, de dos et de trois quarts des cinq classes jouables.
Les GLB portent un point de prise d'arme et les positions des paumes ; le client
utilise ces mêmes points pour les changements d'équipement. L'arc est dans le
plan vertical avant/arrière du personnage, corde vers lui et flèche vers l'avant.
Son poignet compense la rotation du bras pour garder l'arc vertical au repos,
en marche et pendant le tir. Le bouclier dispose d'une poignée derrière sa face,
pondérée sur la main gauche. Les autres manches traversent le centre de la paume.
Les lames et outils sont inclinés de 30° vers l'avant et de 12° vers l'extérieur ;
les longs bâtons et lances utilisent 20° vers l'avant. La transformation pivote
sur la prise et précède le compactage chibi, dans les modèles équipés comme dans
les armes isolées utilisées pour un remplacement. L'arc et le bouclier gardent
leurs montages spécifiques. `node test/e2e/browser/verify_weapon_placements.cjs` contrôle
les 46 associations armées du catalogue et produit les vues des cinq animations
de face et de profil dans `.data/weapon-audit/index.html`.
La mort couche les humanoïdes sur le dos et retourne les animaux/insectes ventre
vers le haut ; le rendu aligne le bas du corps sur le sol pendant la chute.
La chute démarre lorsque le client observe le passage de vivant à mort. Un corps
déjà mort à son premier affichage utilise la pose finale : sortir de la portée
de vision puis revenir, ou recréer la scène, ne rejoue pas sa mort. Une entité
ressuscitée peut de nouveau jouer sa chute lors d'une nouvelle mort.
`node test/e2e/browser/verify_corpse_visibility_browser.cjs` vérifie ce parcours dans le
rendu WebGL et capture les poses avant/après dans `.data/corpse-visibility/`.
Le scarabée garde six pattes compactes. La luciole cuirassée possède une variante
allongée avec un abdomen clair, tout en conservant son association de catalogue.
Au chargement d'un ancien corps sans identifiant d'espèce, le client récupère
son visuel si le nom enregistré correspond à une seule entrée du bestiaire.
Une correspondance ambiguë conserve le marqueur de butin générique.
Les arbres, cyprès, rochers, fleurs, maisons, tours et panneaux utilisent
les décors du pack ; murs, grottes et éléments spécifiques gardent leurs
géométries locales. Les ponts joués sont assemblés à partir de leurs cases :
le tablier est continu, les rambardes des côtés communs sont supprimées et les
poteaux de bord sont partagés. Les rotations 0/180 gardent les entrées nord/sud,
90/270 les entrées est/ouest. Le voisinage est calculé sur la carte entière,
indépendamment du cadrage et de l'exploration. Le modèle de pont isolé du pack
reste disponible pour les aperçus Blender. La palette extérieure reprend celle
du diorama.

`node --test test/e2e/node/verify_bridge_groups.cjs` contrôle les ponts larges,
tournés, irréguliers et partiellement visibles, ainsi que la hauteur du sol
sous les planches. `node test/e2e/browser/verify_bridge_browser.cjs` produit leurs
captures WebGL dans `.data/bridge-groups/`, sans build du jeu.

Après une nouvelle génération des GLB, compiler puis vérifier :

```powershell
.venv-reprise/Scripts/python.exe -m scripts.compile_blender_models
node --test test/e2e/node/verify_blender_runtime.cjs
.venv-reprise/Scripts/python.exe -m pytest -q test/assets/test_blender_weapon_mounts.py
node test/e2e/browser/verify_blender_browser.cjs
```

Les données compilées sont livrées avec les sources web : une construction
ordinaire n'a besoin ni de Blender ni du dossier `dist/blender-rpg`. L'index
charge les deux scripts avant la scène ; les routes web et les préparations
Electron/Android les embarquent. Reconstruire le client Windows pour mettre à
jour un `.exe` existant. La vérification de reprise Windows exige désormais
qu'au moins un modèle Blender soit réellement rendu dans l'aventure.

Les scénarios de contrôle produisent les cinq captures de poses et un rapport
WebGL dans `.data/blender-runtime/`. Les projectiles sont aussi vérifiés avec
ces nouveaux modèles. Aucun changement des règles de jeu ni déploiement distant.


## Sérialiser les générations locales

Pour éviter de faire coexister deux processus lourds, lancer les commandes de génération via `scripts/generation_resources.py`. Le verrou inter-processus est partagé avec un futur adaptateur TRELLIS.2 qui utilisera le même lanceur. Sans budget déclaré, le gestionnaire sérialise les jobs et affiche la RAM disponible, mais ne prétend pas garantir l'absence de saturation.

Exemple de pilote sans seuil mémoire inventé :

```powershell
.venv-reprise\Scripts\python.exe scripts/generation_resources.py -- .\scripts\blender.cmd --background --python-exit-code 1 --python scripts/blender_rpg_pack.py -- --only chevalier_original --render --output dist/blender-pilot
```

Après mesure du pic nécessaire sur la machine cible, ajouter `--required-ram-gib` et, pour un rendu utilisant réellement le GPU, `--required-vram-gib`. Les valeurs doivent provenir des mesures consignées dans [le protocole de ressources](GENERATION_3D_RESOURCES.md). Un lancement direct de Blender qui contourne ce lanceur ne partage pas le verrou.
