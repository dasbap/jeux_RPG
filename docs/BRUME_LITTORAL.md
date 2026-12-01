# Chemin de Rosée à Brume et littoral

Extension locale du 27 novembre 2026. Le monde contient maintenant **56 cartes
dans 11 zones**, avec **143 sorties physiques dirigées**. Les sources éditables
sont dans `projects/authored/`, leur export dans `jeuxRPG/maps/`.

## Le trajet principal

La sortie sud du quartier des maisons de Rosée rejoint ce chemin. Il faut
traverser les dix cartes suivantes pour rejoindre Brume à pied. Les anciennes
sorties directes et le raccourci du graphe d'itinéraires ont été remplacés.

| Étape | Carte | Dimensions | Ambiance |
| ---: | --- | --- | --- |
| 1 | Lisière méridionale | 48 × 32 | Forêt, début de route |
| 2 | Grand Bois des Hêtres | 72 × 48 | Grande forêt |
| 3 | Clairière des Haltes | 40 × 28 | Halte et campement |
| 4 | Rives de l’Aulne | 64 × 40 | Rivière et pont |
| 5 | Bois des Hautes Racines | 56 × 40 | Forêt |
| 6 | Ravin des Cascades · corniche | 72 × 44 | Berges rocheuses et descente |
| 7 | Passerelle des Vents | 44 × 30 | Traversée du ravin |
| 8 | Forêt des Embruns | 80 × 48 | Grande forêt humide |
| 9 | Estuaire de la Rivière Grise | 64 × 40 | Rivière ouverte sur le littoral |
| 10 | Dunes de Brume | 64 × 36 | Plage avant le port |

Les haltes coupent la progression des rencontres. Les créatures utilisent les
espèces existantes, avec une progression de niveau modérée. Les diligences
restent un service de voyage rapide distinct du trajet à pied : les deux lignes
Rosée–Brume durent désormais 45 secondes, au lieu de 8.

## Descendre dans le ravin

Une sortie sur la corniche descend au **fond du Ravin des Cascades** (48 × 32).
Elle donne accès à la **Grotte de la Cascade** (48 × 36), puis à la **Galerie des
Sources** (56 × 40). Les passages retour restent disponibles. Cette branche
rejoint la corniche ; elle ne court-circuite pas les dernières étapes du chemin.
La descente utilise des cartes reliées et des passages nommés ; le moteur ne
simule pas une chute verticale ni l'escalade libre.

## Brume et les eaux

Brume devient le **port des Marées** : entrepôts, quais et pontons, barques à
voile et phare. Les identifiants, les positions des PNJ, les quêtes, les rues
et le relais existants sont conservés. Le biome de service reste `village`
pour préserver les fonctions de la ville ; son rendu et sa musique sont portuaires.

Six nouvelles cartes complètent le littoral :

| Carte | Dimensions | Exploration |
| --- | --- | --- |
| Lac des Reflets Salés | 64 × 40 | Lac, berges et passage vers le delta |
| Plage des Coquillages | 72 × 40 | Côte et accès aux pontons |
| Delta des Roseaux | 64 × 48 | Rivière, estuaire et liaison avec le marais |
| Océan de Brume · archipel des Marées | 96 × 64 | Trois masses insulaires et pontons |
| Île du Phare | 48 × 40 | Île explorable avec phare |
| Île des Coquillages | 64 × 48 | Île et plages |

Le marais, les ruines, le ravin et le sanctuaire déjà présents autour de Brume
reçoivent aussi des eaux reliées par des passages praticables. Les îles sont
accessibles par les pontons ; les barques sont des décors. Aucune commande de
navigation en bateau n'est introduite.

Les palettes de terrain et la minicarte distinguent le sable, les eaux intérieures
et l'océan. Cinq nouvelles ambiances 8 bits paisibles accompagnent le port, la
plage, la mer, le lac et la rivière.

## Édition et vérification

Les décors **Barque à voile** et **Phare** sont disponibles dans la rubrique
« Port et littoral » du Builder. Le phare est un obstacle ; la barque est un
décor sur l'eau. Leurs géométries et symboles sont originaux, dans
`scene_3d.js` et `map_artwork.js` : bois brun, voiles écrues, phare clair à bandes
rouges. Ils complètent le pack Blender existant sans remplacer les créatures.

L'auteur déterministe `scripts.author_brume_coast` installe l'extension une
seule fois ; un second lancement préserve les retouches du Builder. Pour
modifier les cartes installées, utiliser le Builder. L'export conserve les
empreintes précédentes du catalogue pour la migration des sauvegardes.

```powershell
python -m pytest -q test/world/test_brume_coast.py
python test/checks/verify_brume_coast.py --output .data/brume-coast-fixtures.json
node test/e2e/browser/preview_brume_coast.cjs .data/brume-coast-fixtures.json
python test/checks/audit_map_links.py --output .data/brume-map-links.json
node --test test/e2e/node/verify_scene3d.cjs test/e2e/node/verify_audio.cjs
```

[L'inventaire des connexions](brume-coast-20261127/links.json) détaille les
sorties. Le graphe physique est connecté et chaque carte permet de revenir au
départ. Les transitions des vingt cartes nouvelles ou remaniées ont été
exercées dans le moteur. Une position d'ancienne sauvegarde devenue aquatique
est replacée sur un terrain praticable en conservant inventaire et or.
Les aperçus 3D sont dans `.data/brume-coast-preview/index.html` et les extraits
musicaux dans `.data/audio-preview/index.html`.

La validation Windows couvre le client compilé hors ligne, l'export/import de
sauvegarde, la fermeture et la reprise. La version portable
`dist/client/Jeux-RPG.exe` est aussi testée avec une copie du profil existant :
les personnages, niveaux, inventaires et pièces d'or sont conservés.
`dist/windows/Jeux-RPG.exe` contient le même exécutable.

La suite Python est lancée avec `-k 'not tk_editor'` : le test graphique Tk
existant plante dans `PhotoImage.write` sous ce Python Windows. Cette exclusion
ne constitue pas une validation de l'interface native du Builder.

Bilan local : **2 269 tests Python réussis**, huit ignorés, un désélectionné ;
**20 tests JavaScript réussis** pour le rendu et l'audio. Les vingt aperçus
WebGL, les trois formats d'écran de l'atlas et les deux tests Windows
(client compilé et portable avec ancien profil) passent également.
