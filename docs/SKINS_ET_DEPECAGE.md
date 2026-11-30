# Contrôle des skins et des ciseaux — 27 novembre 2026

Les boutons de dépeçage affichent uniquement **✂**. Leur nom et le raccourci
restent accessibles aux lecteurs d'écran via `aria-label`, sans libellé visible
ni infobulle. Le rappel des touches utilise `G : ✂`. Les commandes, la sélection
des corps et les touches personnalisées conservent leur fonctionnement.

La cape de l'archer était située dans le volume du torse et de la ceinture.
Le défaut concernait aussi les familles mage, prêtre, nécromancien et liche.
La cape est maintenant derrière le corps, avec un dégagement autour de la robe
et deux attaches aux épaules. Elle suit le même os que le torse.

La source est `scripts/blender_rpg_pack.py`, la galerie éditable
`projects/3d/sprite_pack.blend`. Tous les modèles équipés sont réexportés puis
compilés dans `jeuxRPG/multiplayer/web/models_3d_data.js`. Les dessins 2D et les
associations corps/arme/teinte du Builder sont conservés. Les neuf repères de
quête de Brume sont maintenant aussi présents dans le pack compilé.

Contrôles effectués :

- Neuf tests Python : dégagement des cinq familles de capes et intégrité GLB.
- 26 tests JavaScript du rendu et du pack ; neuf tests des raccourcis.
- 162 GLB contrôlés par Khronos : aucune erreur, aucun avertissement.
- 106 associations de skins résolues, avec 1 864 échantillons de géométrie dans
  les clips et quatre directions, sans sommets non finis ni volume aberrant.
- Galerie WebGL : classes de face et de dos dans Idle, Walk, Attack, Hit et
  Death ; créatures et PNJ de face et de dos. Quinze captures incluent le test
  des deux boutons de ciseaux, sans texte ni chevauchement.

Galerie locale : `.data/skin-checks/index.html` ; rapport numérique :
`.data/skin-checks/report.json`.

```powershell
python -m pytest -q test/assets/test_skin_clearance.py test/assets/test_blender_pack.py
node --test test/e2e/node/verify_blender_runtime.cjs test/e2e/node/verify_scene3d.cjs test/e2e/ui/verify_keybindings.cjs
node test/e2e/browser/verify_skin_browser.cjs .data/brume-quests-fixtures.json
```

Le client Windows est reconstruit. Le test natif crée un archer, vérifie son
modèle et les boutons à ciseaux, utilise X puis G et retrouve le butin après
redémarrage, sans double attribution. Le portable `dist/client/Jeux-RPG.exe`
passe aussi la reprise hors ligne d'une copie du profil existant : les deux
personnages, niveaux, inventaires et pièces d'or sont conservés.
