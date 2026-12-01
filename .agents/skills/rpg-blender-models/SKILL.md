---
name: rpg-blender-models
description: "Créer ou retoucher les modèles low-poly articulés de Jeux RPG dans Blender, à partir des sprites existants, puis exporter et vérifier les GLB animés."
---

# Modèles Blender de Jeux RPG

Utiliser pour des volumes, squelettes, clips et décors Blender. La source des
identités, palettes, armes et teintes est `projects/authored/content.json`,
`content.sprites`. Les conversions par extrusion restent dans `rpg-sprites-3d`.

Lire [le guide Blender du projet](../../../docs/BLENDER_MODELS.md) pour les
chemins et commandes. Les scripts s'exécutent à la racine, avec le Blender
portable local ; `bpy` n'est pas fourni par le Python du jeu.

Inspecter le sprite lié, son équipement et sa teinte avant toute retouche.
Conserver les oreilles et silhouettes des espèces, les casques/robes et les
proportions chibi. Les matériaux sont mats, colorés par sommet, sans textures
externes. Les meshes de personnages sont articulés par groupes de sommets ;
les armes suivent les mains. Idle et Walk doivent boucler sans rupture.

Pour étendre un modèle, modifier les fonctions de famille de
`scripts/blender_rpg_pack.py`. Faire un pilote avec `--only` et `--render`, puis
inspecter sa silhouette et sa palette avant une génération complète.
Les squelettes Blender sont Z-up et font face à -Y ; les GLB sont Y-up/+Z.

Vérifier les fichiers avec `scripts/verify_blender_pack.py` et le validateur
Khronos `test/e2e/node/verify_blender_gltf.cjs`. Utiliser
`scripts/blender_rpg_preview.py --motion` pour réimporter le GLB livré et
inspecter les cinq clips. Les quaternions q et -q représentent la même rotation.

Les `.blend` éditables sont dans `projects/3d/`, les exports et rendus dans
`dist/blender-rpg/`. Ne pas écraser les sprites, catalogues, sauvegardes ou
dessins personnalisés pour fabriquer ces assets. Le rendu du jeu est du
WebGL maison : fabriquer un GLB ne le branche pas automatiquement au jeu.
