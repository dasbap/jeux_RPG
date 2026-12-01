# Vérification des 58 créatures : nom, sprite 2D et modèle 3D

Contrôle du 26 novembre 2026 sur les catalogues du Builder et du jeu.
Chaque ligne a été examinée dans une galerie avec le sprite 2D du client et
le modèle Blender effectivement utilisé, de face et de trois quarts.
Les noms et races ci-dessous incluent l'héritage des sous-espèces.

## Résultat et correction

Les 58 créatures ont un corps 2D et une association Blender. Les familles,
teintes et armes correspondent aux identités configurées. Aucun modèle absent
ne doit être masqué par un modèle de secours dans ce contrôle.

Une incohérence confirmée est corrigée : **Luciole cuirassée** utilisait
exactement le sprite 2D du Scarabée des prés, alors que sa silhouette 3D était
déjà distincte. Elle possède maintenant `corps_firefly`, six pattes, des
antennes et un abdomen lumineux animé. Le générateur préserve cette identité
lors d'une régénération. Sa race de gameplay héritée reste `Scarabée` : aucun
changement de statistiques, de loot ou de contrat n'est nécessaire.

L'ancien `preview_entity_models.cjs` chargeait uniquement les modèles
procéduraux. Il charge maintenant le pack Blender et transmet l'identifiant
d'entité ; l'aperçu ne peut plus servir de preuve trompeuse sur le rendu livré.

## Vérification une par une

Les familles 3D reprennent les identifiants de corps de la colonne centrale.
« Partagé » indique une apparence de base commune, pas une association cassée.
Les rôles et titres ne disposent pas tous d'un accessoire ou d'une taille propre.

| Nº | Nom / identifiant | Corps 2D → famille Blender | Corrélation et limites visuelles |
| ---: | --- | --- | --- |
| 1 | Gobelin des bois — `goblin` | `gobelin_original` → goblin | Oreilles pointues, peau verte, lance. |
| 2 | Orc — `orc` | `corps_orc` → orc | Peau verte, défenses, hache ; base partagée. |
| 3 | Dragonnet — `dragon_whelp` | `corps_dragon` → dragon | Ailes et cornes ; quadrupède en 3D, silhouette ailée en 2D. |
| 4 | chef gobelin — `gobelin_boss` | `gobelin_original` → goblin | Hache et teinte brune ; pas de couronne. |
| 5 | Rat des champs — `rat_des_champs` | `corps_rat` → rat | Oreilles rondes, museau et queue rose. |
| 6 | Slime vert — `slime_vert` | `corps_slime` → slime | Masse verte arrondie, sans arme. |
| 7 | Scarabée des prés — `scarabee_des_pres` | `corps_beetle` → beetle | Carapace, antennes et six pattes. |
| 8 | Corbeau des bois — `corbeau_des_bois` | `corps_crow` → crow | Plumage sombre, ailes et bec. |
| 9 | Gobelin éclaireur — `gobelin_eclaireur` | `gobelin_original` → goblin | Dague, corps de gobelin partagé. |
| 10 | Garde gobelin — `garde_gobelin` | `gobelin_original` → goblin | Épée et bouclier. |
| 11 | Araignée des bois — `araignee_des_bois` | `corps_spider` → spider | Huit pattes et abdomen, sans arme humaine. |
| 12 | Chauve-souris — `chauve_souris` | `corps_bat` → bat | Grandes oreilles et ailes membraneuses ; pattes très stylisées. |
| 13 | Slime bleu — `slime_bleu` | `corps_slime` → slime | Même corps que le slime vert, teinte bleue cohérente. |
| 14 | Gobelin apprenti — `gobelin_apprenti` | `gobelin_original` → goblin | Bâton ; apparence partagée avec le chamane. |
| 15 | Loup gris — `loup_gris` | `corps_wolf` → wolf | Museau, oreilles pointues, quatre pattes, teinte grise. |
| 16 | Sanglier des bois — `sanglier_des_bois` | `corps_boar` → boar | Corps brun, défenses ; groin 3D peu différencié de celui du loup. |
| 17 | Gobelin archer — `gobelin_archer` | `gobelin_original` → goblin | Arc, peau et oreilles de gobelin. |
| 18 | Squelette errant — `squelette_errant` | `corps_skeleton` → skeleton | Crâne, côtes et épée. |
| 19 | Champignon animé — `champignon_anime` | `corps_mushroom` → mushroom | Chapeau rouge à points clairs ; visage et pieds en 3D. |
| 20 | Gobelin chamane — `gobelin_chamane` | `gobelin_original` → goblin | Bâton ; partagé avec l'apprenti. |
| 21 | Kobold mineur — `kobold_mineur` | `corps_kobold` → kobold | Peau brune, oreilles et pioche. |
| 22 | Scorpion des roches — `scorpion_des_roches` | `corps_scorpion` → scorpion | Queue et aiguillon ; pinces explicites en 3D, très simplifiées en 2D. |
| 23 | Ronce vivante — `ronce_vivante` | `corps_plant` → plant | Tige et branches vertes ; épines peu lisibles à petite taille. |
| 24 | Chef des rats — `chef_des_rats` | `corps_rat` → rat | Espèce correcte ; même apparence et taille de base que le rat ordinaire. |
| 25 | Gobelin berserker — `gobelin_berserker` | `gobelin_original` → goblin | Hache, corps vert partagé. |
| 26 | Orc éclaireur — `orc_eclaireur` | `corps_orc` → orc | Hache configurée ; même apparence que l'orc de base. |
| 27 | Golem d’argile — `golem_d_argile` | `corps_golem` → golem | Corps massif minéral ; partagé avec le golem de pierre. |
| 28 | Spectre des brumes — `spectre_des_brumes` | `corps_ghost` → ghost | Corps spectral effilé, sans pieds ni arme. |
| 29 | Matriarche araignée — `matriarche_araignee` | `corps_spider` → spider | Espèce correcte ; même apparence et taille de base que l'araignée. |
| 30 | Orc guerrier — `orc_guerrier` | `corps_orc` → orc | Défenses et hache ; partagé avec l'orc de base. |
| 31 | Loup alpha — `loup_alpha` | `corps_wolf` → wolf | Espèce correcte ; même apparence et taille de base que le loup gris. |
| 32 | Squelette archer — `squelette_archer` | `corps_skeleton` → skeleton | Corps osseux et arc. |
| 33 | Feu follet — `feu_follet` | `corps_flame` → flame | Forme de flamme bleutée ; noyau lumineux surtout lisible en 2D. |
| 34 | Roi des slimes — `roi_des_slimes` | `corps_slime` → slime | Espèce correcte ; même apparence que le slime vert, sans couronne. |
| 35 | Orc chamane — `orc_chamane` | `corps_orc` → orc | Défenses et bâton ; rôle distinct des orcs à la hache. |
| 36 | Golem de pierre — `golem_de_pierre` | `corps_golem` → golem | Espèce correcte ; argile et pierre non distinguées visuellement. |
| 37 | Harpie des collines — `harpie_des_collines` | `corps_harpy` → harpy | Visage clair et ailes ; anatomie très proche de l'oiseau en 3D. |
| 38 | Salamandre de braise — `salamandre_de_braise` | `corps_lizard` → lizard | Reptile orangé à longue queue ; dos à crêtes en 3D. |
| 39 | Chef kobold — `chef_kobold` | `corps_kobold` → kobold | Pioche ; même apparence de base que le mineur. |
| 40 | Troll des marais — `troll_des_marais` | `corps_troll` → troll | Humanoïde vert massif, défenses et hache. |
| 41 | Nécromancien errant — `necromancien_errant` | `corps_necromancer` → necromancer | Visage humain, robe violette et sceptre à crâne. |
| 42 | Garde orc — `garde_orc` | `corps_orc` → orc | Défenses, épée et bouclier. |
| 43 | Basilic juvénile — `basilic_juvenile` | `corps_lizard` → lizard | Reptile vert ; corps partagé avec la salamandre, teinte distincte. |
| 44 | Reine scorpion — `reine_scorpion` | `corps_scorpion` → scorpion | Espèce correcte ; même apparence et taille de base que le scorpion. |
| 45 | Ogre des collines — `ogre_des_collines` | `corps_ogre` → ogre | Humanoïde massif, peau beige et hache. |
| 46 | Chevalier squelette — `chevalier_squelette` | `corps_skeleton` → skeleton | Corps osseux, épée et bouclier ; armure peu marquée. |
| 47 | Élémentaire de braise — `elementaire_de_braise` | `corps_flame` → flame | Flamme orangée, même famille que le feu follet. |
| 48 | Griffon juvénile — `griffon_juvenile` | `corps_griffon` → griffon | Ailes, tête claire et bec en 3D ; arrière-train quadrupède. |
| 49 | Chef orc — `chef_orc` | `corps_orc` → orc | Hache ; même apparence que l'orc de base. |
| 50 | Dragonnet rouge — `dragonnet_rouge` | `corps_dragon` → dragon | Ailes, cornes et teinte rouge ; distinct du dragonnet brun. |
| 51 | Golem runique — `golem_runique` | `corps_golem` → golem | Teinte violette ; rune moins lisible en 3D que sur le sprite. |
| 52 | Liche apprentie — `liche_apprentie` | `corps_liche` → liche | Crâne visible, robe et sceptre à crâne ; distincte du nécromancien humain. |
| 53 | Gardien du bosquet — `gardien_du_bosquet` | `corps_spirit` → spirit | Esprit turquoise, pousses végétales en 3D. |
| 54 | Seigneur gobelin — `seigneur_gobelin` | `gobelin_original` → goblin | Teinte brune, épée et bouclier ; sans couronne. |
| 55 | Luciole cuirassée — `luciole_cuirassee` | `corps_firefly` → firefly | Corrigé : sprite propre, antennes et abdomen lumineux ; modèle allongé à six pattes. |
| 56 | Sanglier roncier — `sanglier_roncier` | `corps_boar` → boar | Teinte verte ; pas de ronces supplémentaires sur le corps partagé. |
| 57 | Gardien de schiste — `gardien_de_schiste` | `corps_golem` → golem | Teinte bleu-gris, corps minéral. |
| 58 | Veilleur des brumes — `veilleur_des_brumes` | `corps_ghost` → ghost | Corps spectral ; partagé avec le spectre des brumes. |

## Améliorations artistiques encore possibles

Les titres de chef, roi, reine ou matriarche sont souvent portés uniquement
par le nom et les caractéristiques de jeu. Ajouter des tailles ou accessoires
propres améliorerait leur reconnaissance, mais ce contrôle ne change pas
l'équilibrage ni les volumes de collision. Les variations de matériau des
golems d'argile/pierre et les marques du sanglier roncier restent à dessiner.
Le groin des sangliers, l'anatomie de la harpie et les runes du golem peuvent
également être rendus plus explicites. Ces limites artistiques sont distinctes
des références cassées ou des modèles absents.

Après correction de la luciole, dix groupes couvrant 22 créatures conservent
une apparence 2D identique au sein de leur groupe. Le détail des partenaires
est enregistré dans `same_2d_as` et `same_3d_as` de
[l'inventaire machine](audit-mobs-20261126/inventory.json).

Les libellés des corps partagés dans le Maker sont génériques et ne sont pas
toujours le nom de l'espèce : `Corps · Salamandre` sert aussi au basilic,
`Corps · Feu follet` à l'élémentaire. Les noms des entités restent ceux du
catalogue des créatures ; renommer un corps partagé ne renomme pas les mobs.

## Reproduire la vérification

```powershell
# Choisir un navigateur installé si Playwright n'utilise pas son Chromium par défaut.
$env:RPG_BROWSER_EXECUTABLE = (Resolve-Path '.data/browser-binaries/chromium-1194/chrome-win/chrome.exe').Path
node test/e2e/browser/audit_mob_visuals.cjs
node --test test/e2e/node/verify_blender_runtime.cjs
.venv-reprise/Scripts/python.exe -m pytest -q test/assets/test_mob_visual_identity.py test/assets/test_entity_sprite_art.py test/assets/test_sprites.py -k 'not tk_editor'
```

L'audit produit `.data/mob-visual-audit/index.html`, une galerie autonome avec
images intégrées, sept planches PNG et `inventory.json`. Le JSON indique pour
chaque créature son nom, sa race résolue, son parent, son sprite, son arme,
sa teinte, la clé de modèle, les clips et les apparences identiques.
L'audit vérifie aussi les cinq clips sur trois instants par créature
(870 poses), sans accès réseau. Ce contrôle géométrique ne prouve pas à lui
seul la qualité artistique ; les sept planches ont été examinées visuellement.

Trois tests de régression ont reproduit les défauts de luciole avant correction.
Le test Tk `test_tk_editor_paint_frames_png_association_rename_and_reopen` a
planté dans l'appel natif `tkinter.PhotoImage.write` sous Windows/Python 3.14
pendant ce passage ; il est exclu du second passage ciblé, sans présenter
son export PNG graphique comme validé.

Résultats du passage ciblé : **30 tests Python réussis, un test Tk désélectionné** ;
**25 tests Node réussis** pour le runtime Blender et la scène ; **58 créatures
et 870 poses** vérifiées dans Chromium. Les 153 GLB passent le validateur
Khronos avec **zéro erreur et zéro avertissement**. Le contrôle local du pack
vérifie les 145 corps/armes/objets et entités de son manifeste, avec 620 clips ;
les huit décors existants sont également inclus dans la validation Khronos.
