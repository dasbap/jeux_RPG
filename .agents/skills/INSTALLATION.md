# Skills installes pour Jeux RPG

Date : 2026-11-25.
Source : https://github.com/gamedev-skills/awesome-gamedev-agent-skills
Revision figee : c6ca6c41c839b68319ffc08430b99ab768debc32.
Installation locale au projet avec le script systeme skill-installer et --dest .agents/skills.
Les dossiers upstream sont copies integralement, sans modification de SKILL.md.
Les scripts fournis ne sont pas executes a l'installation.

## Selection

| Skill | Justification dans ce depot |
| --- | --- |
| router | Routage vers les concepts utiles, avec prise en charge du moteur maison |
| rpg | Statistiques, classes, XP, equipement, equilibrage et quetes |
| survival-crafting | Recolte, materiaux, recettes et forge existantes |
| save-systems | Sauvegardes locales/solo, versions et migrations ; respecter SQLite/D1 existants |
| dialogue-systems | PNJ, choix, conditions et dialogues JSON du Builder |
| game-ai | Tactiques, perception, patrouilles, poursuites et chemins |
| procedural-gen | Generateurs de cartes reproductibles et butin |
| level-design | Passages, accessibilite et progression dans les cartes |
| input-systems | Raccourcis configurables, clavier et controles mobiles |
| game-ui-ux | HUD, inventaire, menus, adaptation mobile et accessibilite |
| camera-systems | Cadrage et limites de la camera existante |
| game-feel | Retour visuel des combats et animations du client |
| shader-programming | Shaders GLSL du rendu WebGL natif |
| performance-optimization | Profilage du rendu et budgets CPU/GPU ; ne couvre pas a lui seul la latence reseau |
| create-game-assets | Coherence artistique, sprites, icones et verification des assets |
| game-docs | Specifications de gameplay et documentation de conception lorsqu'elles sont demandees |
| audio-design | Ajoute le 26 novembre 2026 : mixage Web Audio, musique 8 bits selon les zones et effets sonores |
| chiptune | Ajoute le 27 novembre 2026 depuis l'archive locale fournie : partitions originales, rendu WAV et MIDI |

Le skill `chiptune` provient de l'archive `chiptune.zip` fournie par l'utilisateur.
SHA-256 : `fb2fe92490ff848f4a54b7d8fa4ebae67b74d824ac3042a79ec82376fe65e842`.
Les six fichiers du skill sont importes sans retouche. Ses concepts sont adaptes
au synthetiseur Web Audio du jeu, sans installation de moteur supplementaire.

## Perimetre et integration

Inspection de pyproject.toml, README, docs/ARCHITECTURE.md, des huit skills locaux,
des arborescences Python/client/Builder/tests/CI/distribution, des dependances
Electron/Pyodide, du rendu scene_3d.js et des systemes de cartes, forge et narration.
Il s'agit d'une analyse pour choisir les skills, pas d'un audit complet des bugs.

Les huit skills de agents-skills/ sont conserves a leur emplacement et references
par AGENTS.md a la racine. Ils documentent les contrats propres au projet.
Aucun skill de moteur Godot/Unity/Unreal/Phaser/PixiJS/three.js/pygame n'est requis.
Physique specialisee, behavior trees/utility AI, autres genres, game jams,
prototypes et publication Steam/itch ne sont pas installes : aucun besoin concret
identifie dans les sources examinees. Les skills Vercel sont deja fournis par le
plugin de la session ; aucun doublon ajoute.

Les nouveaux skills seront disponibles au prochain tour. Leur presence ne lance
ni build, ni migration, ni publication et ne modifie pas les donnees du jeu.
