# Skills installés pour Jeux RPG

**Inventaire vérifié sur :** `rpg/normalisation-111`, commit initial de la reprise documentaire `a7bb5d9`.  
**Date du relevé :** 4 décembre 2026.

Ce fichier décrit les skills présents dans `.agents/skills/` dans l'arbre Git contrôlé. Il ne garantit pas qu'un skill soit chargé automatiquement par tous les agents ou outils : cela dépend du client et de sa configuration.

## Inventaire constaté

| Skill | Usage déclaré |
| --- | --- |
| `audio-design` | Mixage Web Audio, musique adaptative et effets sonores. |
| `camera-systems` | Cadrage, suivi et limites de caméra. |
| `chiptune` | Composition chiptune et rendu WAV/MIDI. |
| `create-game-assets` | Direction artistique et pipeline d'assets. |
| `dialogue-systems` | Dialogues, choix et conditions narratives. |
| `game-ai` | Perception, tactiques, patrouilles et déplacement des agents. |
| `game-docs` | Documentation de conception et synchronisation des documents avec le jeu. |
| `game-feel` | Réponses visuelles, animations et sensations de jeu. |
| `game-ui-ux` | HUD, inventaire, menus, mobile et accessibilité. |
| `input-systems` | Raccourcis, clavier et contrôles tactiles. |
| `level-design` | Conception des niveaux, passages et progression. |
| `performance-optimization` | Profilage et budgets CPU/GPU. |
| `procedural-gen` | Génération reproductible des cartes et du butin. |
| `router` | Routage vers les compétences de développement de jeu adaptées. |
| `rpg-blender-models` | Création et intégration de modèles Blender pour le RPG. |
| `rpg` | Statistiques, classes, expérience, équipement et quêtes. |
| `save-systems` | Sauvegardes locales/solo, versions et migrations. |
| `shader-programming` | Shaders GLSL et rendu graphique. |
| `survival-crafting` | Récolte, matériaux, recettes et forge. |

**Total observé : 19 fichiers `SKILL.md`.** Cet inventaire est calculé à partir de l'arbre Git, pas d'un nombre recopié depuis un ancien rapport.

## Provenance connue

- Le dépôt contient des skills issus de la collection `gamedev-skills/awesome-gamedev-agent-skills`, figée dans les commits d'installation.
- `chiptune` a été ajouté depuis l'archive utilisateur mentionnée dans l'historique du projet. Le SHA-256 conservé dans les commits d'origine est `fb2fe92490ff848f4a54b7d8fa4ebae67b74d824ac3042a79ec82376fe65e842`.
- `rpg-blender-models` est présent dans l'arbre actuel ; son origine et sa date d'installation doivent être lues dans son historique Git si elles doivent être certifiées.

Les sources et dates historiques ne doivent pas être extrapolées aux skills ajoutés ultérieurement.

## Installation et usage

Les skills du dépôt sont versionnés dans `.agents/skills/`. Pour les utiliser, l'agent doit pouvoir lire le `SKILL.md` correspondant et les fichiers de référence explicitement mentionnés par celui-ci.

Aucun `AGENTS.md` n'est présent à la racine dans la révision auditée. Ne pas affirmer que les skills sont référencés par ce fichier ni qu'ils seront automatiquement chargés au prochain tour.

Les skills Vercel/Supabase éventuellement disponibles dans un environnement ChatGPT sont fournis par cet environnement et ne font pas partie des 19 skills versionnés dans ce dépôt.

## Limites

- La présence d'un dossier ne prouve pas que toutes ses instructions soient à jour avec le code.
- La présence d'un skill ne prouve pas que ses scripts aient été exécutés.
- Les skills ne remplacent ni les tests du dépôt, ni les procédures de sécurité, ni les contrôles de publication.
- Toute mise à jour de l'inventaire doit être faite après comparaison avec l'arbre Git de la branche concernée.
