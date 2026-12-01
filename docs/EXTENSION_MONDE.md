# Extension du monde — 27 novembre 2026

Après l'ouverture du chemin Rosée–Brume, le monde passe de **56 à 80 cartes**
(+43 %) et de **11 à 19 régions** visibles dans la carte générale. Il comporte
207 sorties physiques dirigées. Les huit nouvelles régions sont facultatives :
elles enrichissent l'exploration sans remplacer les étapes de la progression.

| Région | Accès depuis | Trois cartes explorables |
| --- | --- | --- |
| Bois des Premiers Pas | Forêt des Éveillés | Sentier des Fougères, Étang des Éveillés, Halte des Mousses |
| Vallée des Vergers | Verger des Ronces | Prairie des Pommiers, Rives des Saules, Clos des Ronces |
| Lisière Profonde | Entrée de la lisière | Taillis des Corbeaux, Bois des Toiles, Refuge des Bûcherons |
| Hautes Crêtes de Rosée | Col des Guetteurs | Plateau des Quatre Vents, Mine de Quartz, Belvédère des Cimes |
| Hauts Bois de l’Aulne | Grand Bois des Hêtres | Futaie des Cerfs, Lac de l’Aulne, Clairière des Loups |
| Marais des Embruns | Forêt des Embruns | Roselière des Brumes, Tourbières Argentées, Grotte de la Source Cachée |
| Rivages du Sud | Plage des Coquillages | Baie du Sable Clair, Lagune des Roseaux, Anse des Vieilles Barques |
| Îles du Large | Océan de Brume | Récifs des Trois Îlots, Île des Pins Salés, Île de la Lanterne |

Chaque région possède une entrée et trois cartes reliées en boucle, avec des
passages dans les deux sens. Les dimensions vont de 36 × 28 à 88 × 56 cases.
Les niveaux vont de 1 à 5 et cinq haltes sont sans nouveaux spawners. Les autres
cartes utilisent les espèces existantes, avec leurs modèles et leur butin.
Les PNJ, quêtes, équipements et spawners précédents conservent leurs identifiants.

Lacs et rivières sont bloqués hors ponts ; les îles sont accessibles par des
pontons. Les bateaux restent des décors. Les terrains et musiques réutilisent
les ambiances existantes : forêt, lac, rivière, montagne, grotte, marais, plage
et océan. Aucun nouveau moteur ou service distant n'est nécessaire.

Les sources modifiables restent dans `projects/authored/`, l'export livré dans
`jeuxRPG/maps/`. `scripts/world_expansion_catalog.py` décrit les régions ;
`scripts/author_world_expansion.py` les installe une fois. Relancer l'auteur
ne remplace pas les retouches ultérieures du Builder. L'export conserve les
empreintes des catalogues précédents pour les sauvegardes existantes.

## Vérification

```powershell
python -m pytest -q test/world/test_world_expansion.py test/world/test_brume_coast.py test/world/test_forgotten_cave.py
python test/checks/audit_map_links.py --output .data/world-expansion-links.json
python test/checks/verify_world_expansion.py --output .data/world-expansion-fixtures.json
node test/e2e/browser/preview_brume_coast.cjs .data/world-expansion-fixtures.json .data/world-expansion-preview
```

L'audit vérifie que chaque carte est accessible depuis le départ et permet d'y
revenir. Les tests préservent le chemin de dix cartes Rosée–Brume, contrôlent
les collisions de l'eau et l'enregistrement du Builder. Le pilote moteur exerce
les 64 nouvelles transitions, y compris les huit entrées depuis l'ancien monde.
Les aperçus sont dans `.data/world-expansion-preview/index.html`.

L'[inventaire des passages](world-expansion-20261127/links.json) contient les
destinations, arrivées et changements de région. La suite générale exclut
uniquement le test `tk_editor` connu pour planter dans `PhotoImage.write`
sous ce Python Windows ; l'interface native du Builder n'est pas validée par
cette exclusion.

Bilan : **2 273 tests Python réussis**, huit ignorés et un désélectionné. Les
dernières retouches des îlots sont également couvertes par cinq tests ciblés
réussis. Les 64 transitions moteur, les 24 rendus WebGL et les trois formats
d'écran de l'atlas passent. Le catalogue du moteur solo embarqué est identique
aux sources : 80 cartes, 19 régions, pontons et végétation des îles inclus.

Windows est reconstruit dans `dist/client/Jeux-RPG.exe` et
`dist/windows/Jeux-RPG.exe` (fichiers identiques). Le portable final passe la
migration hors ligne et la fermeture/reprise avec une copie du profil existant :
les deux personnages, leurs niveaux, inventaires et pièces d'or sont conservés.
