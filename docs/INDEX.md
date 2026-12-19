# Index documentaire complet

Cet index recense les **222 fichiers Markdown** suivis dans Git sur la branche `docs/complete-documentation-20261219`. Il s'agit d'un inventaire des fichiers, pas d'une certification de l'exactitude de chaque affirmation.

## Parcours conseillé

1. [README du projet](../README.md) pour l'installation et les premiers points d'entrée.
2. [Architecture actuelle](ARCHITECTURE.md) pour les modes d'exécution, le stockage et les limites.
3. [Guides d'utilisation](README.md) pour le Builder, les outils et le client.
4. [Maintenance documentaire](MAINTENANCE_DOCUMENTATION.md) pour les sources de vérité, les contrats et les preuves.

## Règles de lecture

- Les rapports d'audit et de test datés sont des instantanés ; leur SHA, leur date et leur périmètre restent attachés aux résultats.
- Les instructions sous `.agents/skills/` décrivent les procédures des agents et ne prouvent pas qu'une fonctionnalité est livrée.
- Les README de packages décrivent l'organisation du code ; les docstrings et tests restent les références locales des contrats.
- Les sources sous `projects/` ne sont pas nécessairement embarquées. Voir [RESOURCES.md](../RESOURCES.md).
- Une commande documentée n'est pas considérée comme exécutée tant qu'une preuve d'exécution dans l'environnement correspondant n'est pas disponible.

## Inventaire complet

### Instructions et skills agents

- [`.agents/README.md`](../.agents/README.md)
- [`.agents/skills/INSTALLATION.md`](../.agents/skills/INSTALLATION.md)
- [`.agents/skills/audio-design/SKILL.md`](../.agents/skills/audio-design/SKILL.md)
- [`.agents/skills/audio-design/references/adaptive-music.md`](../.agents/skills/audio-design/references/adaptive-music.md)
- [`.agents/skills/camera-systems/SKILL.md`](../.agents/skills/camera-systems/SKILL.md)
- [`.agents/skills/camera-systems/references/follow-and-framing.md`](../.agents/skills/camera-systems/references/follow-and-framing.md)
- [`.agents/skills/chiptune/SKILL.md`](../.agents/skills/chiptune/SKILL.md)
- [`.agents/skills/chiptune/references/partition.md`](../.agents/skills/chiptune/references/partition.md)
- [`.agents/skills/chiptune/references/rythme.md`](../.agents/skills/chiptune/references/rythme.md)
- [`.agents/skills/create-game-assets/SKILL.md`](../.agents/skills/create-game-assets/SKILL.md)
- [`.agents/skills/create-game-assets/assets/art-direction-brief.md`](../.agents/skills/create-game-assets/assets/art-direction-brief.md)
- [`.agents/skills/create-game-assets/references/art-direction.md`](../.agents/skills/create-game-assets/references/art-direction.md)
- [`.agents/skills/create-game-assets/references/provenance.md`](../.agents/skills/create-game-assets/references/provenance.md)
- [`.agents/skills/create-game-assets/references/raster-pipeline.md`](../.agents/skills/create-game-assets/references/raster-pipeline.md)
- [`.agents/skills/create-game-assets/references/three-d-pipeline.md`](../.agents/skills/create-game-assets/references/three-d-pipeline.md)
- [`.agents/skills/dialogue-systems/SKILL.md`](../.agents/skills/dialogue-systems/SKILL.md)
- [`.agents/skills/dialogue-systems/references/ink-and-yarn.md`](../.agents/skills/dialogue-systems/references/ink-and-yarn.md)
- [`.agents/skills/dialogue-systems/references/runner.md`](../.agents/skills/dialogue-systems/references/runner.md)
- [`.agents/skills/game-ai/SKILL.md`](../.agents/skills/game-ai/SKILL.md)
- [`.agents/skills/game-ai/references/fsm-perception-steering.md`](../.agents/skills/game-ai/references/fsm-perception-steering.md)
- [`.agents/skills/game-ai/references/pathfinding.md`](../.agents/skills/game-ai/references/pathfinding.md)
- [`.agents/skills/game-docs/SKILL.md`](../.agents/skills/game-docs/SKILL.md)
- [`.agents/skills/game-docs/references/architecture-template.md`](../.agents/skills/game-docs/references/architecture-template.md)
- [`.agents/skills/game-docs/references/doc-rules.md`](../.agents/skills/game-docs/references/doc-rules.md)
- [`.agents/skills/game-docs/references/feature-templates.md`](../.agents/skills/game-docs/references/feature-templates.md)
- [`.agents/skills/game-docs/references/gdd-template.md`](../.agents/skills/game-docs/references/gdd-template.md)
- [`.agents/skills/game-docs/references/workflow-modes.md`](../.agents/skills/game-docs/references/workflow-modes.md)
- [`.agents/skills/game-feel/SKILL.md`](../.agents/skills/game-feel/SKILL.md)
- [`.agents/skills/game-feel/references/feedback-recipes.md`](../.agents/skills/game-feel/references/feedback-recipes.md)
- [`.agents/skills/game-ui-ux/SKILL.md`](../.agents/skills/game-ui-ux/SKILL.md)
- [`.agents/skills/game-ui-ux/references/layout-and-flow.md`](../.agents/skills/game-ui-ux/references/layout-and-flow.md)
- [`.agents/skills/input-systems/SKILL.md`](../.agents/skills/input-systems/SKILL.md)
- [`.agents/skills/input-systems/references/buffering-and-accessibility.md`](../.agents/skills/input-systems/references/buffering-and-accessibility.md)
- [`.agents/skills/level-design/SKILL.md`](../.agents/skills/level-design/SKILL.md)
- [`.agents/skills/level-design/references/pacing-and-flow.md`](../.agents/skills/level-design/references/pacing-and-flow.md)
- [`.agents/skills/performance-optimization/SKILL.md`](../.agents/skills/performance-optimization/SKILL.md)
- [`.agents/skills/performance-optimization/references/profiling-and-budgets.md`](../.agents/skills/performance-optimization/references/profiling-and-budgets.md)
- [`.agents/skills/procedural-gen/SKILL.md`](../.agents/skills/procedural-gen/SKILL.md)
- [`.agents/skills/procedural-gen/references/dungeon-generation.md`](../.agents/skills/procedural-gen/references/dungeon-generation.md)
- [`.agents/skills/procedural-gen/references/noise.md`](../.agents/skills/procedural-gen/references/noise.md)
- [`.agents/skills/router/SKILL.md`](../.agents/skills/router/SKILL.md)
- [`.agents/skills/router/references/custom-engines.md`](../.agents/skills/router/references/custom-engines.md)
- [`.agents/skills/router/references/engine-detection.md`](../.agents/skills/router/references/engine-detection.md)
- [`.agents/skills/router/references/routing-table.md`](../.agents/skills/router/references/routing-table.md)
- [`.agents/skills/rpg-blender-models/SKILL.md`](../.agents/skills/rpg-blender-models/SKILL.md)
- [`.agents/skills/rpg/SKILL.md`](../.agents/skills/rpg/SKILL.md)
- [`.agents/skills/rpg/references/stats-combat-quests.md`](../.agents/skills/rpg/references/stats-combat-quests.md)
- [`.agents/skills/save-systems/SKILL.md`](../.agents/skills/save-systems/SKILL.md)
- [`.agents/skills/save-systems/references/versioning-and-migration.md`](../.agents/skills/save-systems/references/versioning-and-migration.md)
- [`.agents/skills/shader-programming/SKILL.md`](../.agents/skills/shader-programming/SKILL.md)
- [`.agents/skills/shader-programming/references/effects.md`](../.agents/skills/shader-programming/references/effects.md)
- [`.agents/skills/survival-crafting/SKILL.md`](../.agents/skills/survival-crafting/SKILL.md)
- [`.agents/skills/survival-crafting/references/needs-and-crafting.md`](../.agents/skills/survival-crafting/references/needs-and-crafting.md)

### GitHub et automatisation

- [`.github/README.md`](../.github/README.md)

### Références à la racine

- [`ADVENTURE.md`](../ADVENTURE.md)
- [`AUDIT.md`](../AUDIT.md)
- [`FRONTIER.md`](../FRONTIER.md)
- [`README.md`](../README.md)
- [`RESOURCES.md`](../RESOURCES.md)
- [`SECURITY.md`](../SECURITY.md)
- [`WORLD.md`](../WORLD.md)

### Plateformes et outillage

- [`__doc__/README.md`](../__doc__/README.md)
- [`__doc__/USAGE.md`](../__doc__/USAGE.md)
- [`android/README.md`](../android/README.md)
- [`cloudflare/README.md`](../cloudflare/README.md)
- [`deploy/README.md`](../deploy/README.md)
- [`desktop/README.md`](../desktop/README.md)
- [`desktop/test/README.md`](../desktop/test/README.md)
- [`scripts/README.md`](../scripts/README.md)

### Guides et références techniques

- [`docs/3D_MOVEMENT_COMBAT.md`](../docs/3D_MOVEMENT_COMBAT.md)
- [`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md)
- [`docs/AUBERGES_MONNAIE.md`](../docs/AUBERGES_MONNAIE.md)
- [`docs/AUDIO_8BIT.md`](../docs/AUDIO_8BIT.md)
- [`docs/AUDIT_BUILDER_20261126.md`](../docs/AUDIT_BUILDER_20261126.md)
- [`docs/AUDIT_LOCAL_TDD.md`](../docs/AUDIT_LOCAL_TDD.md)
- [`docs/AUDIT_MOBS_20261126.md`](../docs/AUDIT_MOBS_20261126.md)
- [`docs/BANQUES.md`](../docs/BANQUES.md)
- [`docs/BESTIAIRE_CONNAISSANCES.md`](../docs/BESTIAIRE_CONNAISSANCES.md)
- [`docs/BESTIARY.md`](../docs/BESTIARY.md)
- [`docs/BLENDER_MODELS.md`](../docs/BLENDER_MODELS.md)
- [`docs/BRUME_LITTORAL.md`](../docs/BRUME_LITTORAL.md)
- [`docs/BUILDER_AI.md`](../docs/BUILDER_AI.md)
- [`docs/BUILDER_GUIDE.md`](../docs/BUILDER_GUIDE.md)
- [`docs/CARTES_ET_NAVIGATION.md`](../docs/CARTES_ET_NAVIGATION.md)
- [`docs/CHANTIER_GAMEPLAY.md`](../docs/CHANTIER_GAMEPLAY.md)
- [`docs/CLASS_FORMAT.md`](../docs/CLASS_FORMAT.md)
- [`docs/CLASS_WEAPONS.md`](../docs/CLASS_WEAPONS.md)
- [`docs/CLIENT_SERVER_WORK.md`](../docs/CLIENT_SERVER_WORK.md)
- [`docs/CLIENT_WINDOWS.md`](../docs/CLIENT_WINDOWS.md)
- [`docs/CLOUDFLARE_D1_MIGRATION.md`](../docs/CLOUDFLARE_D1_MIGRATION.md)
- [`docs/CLOUDFLARE_DATA_PROCESSING.md`](../docs/CLOUDFLARE_DATA_PROCESSING.md)
- [`docs/CONSTRUCTION_MULTIPLATEFORME.md`](../docs/CONSTRUCTION_MULTIPLATEFORME.md)
- [`docs/CONTROLLER_AUDIT.md`](../docs/CONTROLLER_AUDIT.md)
- [`docs/CONTROLLER_GUIDE.md`](../docs/CONTROLLER_GUIDE.md)
- [`docs/D1_PREPRODUCTION.md`](../docs/D1_PREPRODUCTION.md)
- [`docs/D1_PRODUCTION.md`](../docs/D1_PRODUCTION.md)
- [`docs/DEMO_UI.md`](../docs/DEMO_UI.md)
- [`docs/DIRECTIONS_PNJ.md`](../docs/DIRECTIONS_PNJ.md)
- [`docs/DISTRIBUTION_LIREMOI.md`](../docs/DISTRIBUTION_LIREMOI.md)
- [`docs/ECONOMIE.md`](../docs/ECONOMIE.md)
- [`docs/ENGINE_QUALITY.md`](../docs/ENGINE_QUALITY.md)
- [`docs/EQUIPMENT_MENUS.md`](../docs/EQUIPMENT_MENUS.md)
- [`docs/ETAT_DOCUMENTATION.md`](../docs/ETAT_DOCUMENTATION.md)
- [`docs/EXTENSION_MONDE.md`](../docs/EXTENSION_MONDE.md)
- [`docs/FORGOTTEN_CAVE.md`](../docs/FORGOTTEN_CAVE.md)
- [`docs/GUARD_PATROLS.md`](../docs/GUARD_PATROLS.md)
- [`docs/HARVEST_AND_RESPAWN.md`](../docs/HARVEST_AND_RESPAWN.md)
- [`docs/HISTOIRE_IMPLEMENTATION.md`](../docs/HISTOIRE_IMPLEMENTATION.md)
- [`docs/IMAGE_TO_3D.md`](../docs/IMAGE_TO_3D.md)
- [`docs/INDEX.md`](../docs/INDEX.md)
- [`docs/INTERFACE_BUILDER.md`](../docs/INTERFACE_BUILDER.md)
- [`docs/JOURNAL_INTERFACE.md`](../docs/JOURNAL_INTERFACE.md)
- [`docs/JOUR_NUIT.md`](../docs/JOUR_NUIT.md)
- [`docs/KEYBINDINGS.md`](../docs/KEYBINDINGS.md)
- [`docs/LIVING_WORLD.md`](../docs/LIVING_WORLD.md)
- [`docs/LOADING_AND_SOLO_CHARACTERS.md`](../docs/LOADING_AND_SOLO_CHARACTERS.md)
- [`docs/MAINTENANCE_DOCUMENTATION.md`](../docs/MAINTENANCE_DOCUMENTATION.md)
- [`docs/MENU_UX_AUDIT.md`](../docs/MENU_UX_AUDIT.md)
- [`docs/ORACLE_MIGRATION.md`](../docs/ORACLE_MIGRATION.md)
- [`docs/ORACLE_OPERATIONS.md`](../docs/ORACLE_OPERATIONS.md)
- [`docs/P2P_HYBRID_AUDIT_CHECKLIST.md`](../docs/P2P_HYBRID_AUDIT_CHECKLIST.md)
- [`docs/P2P_HYBRID_BROWSER_PERSISTENCE.md`](../docs/P2P_HYBRID_BROWSER_PERSISTENCE.md)
- [`docs/P2P_HYBRID_MIGRATION.md`](../docs/P2P_HYBRID_MIGRATION.md)
- [`docs/P2P_HYBRID_NORMALISATION_CHECKLIST.md`](../docs/P2P_HYBRID_NORMALISATION_CHECKLIST.md)
- [`docs/P2P_HYBRID_PHASE1_PROGRESS.md`](../docs/P2P_HYBRID_PHASE1_PROGRESS.md)
- [`docs/P2P_HYBRID_PHASE2_PROGRESS.md`](../docs/P2P_HYBRID_PHASE2_PROGRESS.md)
- [`docs/P2P_HYBRID_PHASE3_PROGRESS.md`](../docs/P2P_HYBRID_PHASE3_PROGRESS.md)
- [`docs/P2P_HYBRID_RNG_INVENTORY.md`](../docs/P2P_HYBRID_RNG_INVENTORY.md)
- [`docs/P2P_HYBRID_ROADMAP.md`](../docs/P2P_HYBRID_ROADMAP.md)
- [`docs/P2P_HYBRID_TIMER_INVENTORY.md`](../docs/P2P_HYBRID_TIMER_INVENTORY.md)
- [`docs/PLAN_ECONOMIQUE.md`](../docs/PLAN_ECONOMIQUE.md)
- [`docs/PLAN_SOCIAL.md`](../docs/PLAN_SOCIAL.md)
- [`docs/PR158_VALIDATION_REPORT.md`](../docs/PR158_VALIDATION_REPORT.md)
- [`docs/PROPOSITION_HISTOIRE_ET_QUETES.md`](../docs/PROPOSITION_HISTOIRE_ET_QUETES.md)
- [`docs/QUALITY_REVIEW.md`](../docs/QUALITY_REVIEW.md)
- [`docs/QUETES_BRUME.md`](../docs/QUETES_BRUME.md)
- [`docs/QUETES_ET_EQUIPEMENTS.md`](../docs/QUETES_ET_EQUIPEMENTS.md)
- [`docs/README.md`](../docs/README.md)
- [`docs/REGIONS.md`](../docs/REGIONS.md)
- [`docs/RENDER.md`](../docs/RENDER.md)
- [`docs/ROSEE_EXPANSION.md`](../docs/ROSEE_EXPANSION.md)
- [`docs/SAC_ET_CHARGE.md`](../docs/SAC_ET_CHARGE.md)
- [`docs/SAUVEGARDE_SOLO_CACHE.md`](../docs/SAUVEGARDE_SOLO_CACHE.md)
- [`docs/SKINS_ET_DEPECAGE.md`](../docs/SKINS_ET_DEPECAGE.md)
- [`docs/SPRITES.md`](../docs/SPRITES.md)
- [`docs/SPRITE_AUDIT.md`](../docs/SPRITE_AUDIT.md)
- [`docs/STAGECOACHES.md`](../docs/STAGECOACHES.md)
- [`docs/SUCCES.md`](../docs/SUCCES.md)
- [`docs/TRANSFERT_ONLINE_SOLO.md`](../docs/TRANSFERT_ONLINE_SOLO.md)
- [`docs/TUTORIEL_ADAPTATIF.md`](../docs/TUTORIEL_ADAPTATIF.md)
- [`docs/UTILISATION_BUILDER.md`](../docs/UTILISATION_BUILDER.md)
- [`docs/VERCEL.md`](../docs/VERCEL.md)
- [`docs/VERIFICATION_ANIMATIONS_PROJECTILES.md`](../docs/VERIFICATION_ANIMATIONS_PROJECTILES.md)
- [`docs/VILLAGEOIS.md`](../docs/VILLAGEOIS.md)
- [`docs/ZONE_PASSAGES.md`](../docs/ZONE_PASSAGES.md)
- [`docs/normalisation-111.md`](../docs/normalisation-111.md)
- [`docs/normalisation-recheck-20261204.md`](../docs/normalisation-recheck-20261204.md)
- [`docs/realtime.md`](../docs/realtime.md)

### Archives et dossiers — audit-20261009

- [`docs/audit-20261009/DEPLOYMENT_SETUP.md`](../docs/audit-20261009/DEPLOYMENT_SETUP.md)
- [`docs/audit-20261009/REPORT.md`](../docs/audit-20261009/REPORT.md)

### Archives et dossiers — audit-20261011-followup

- [`docs/audit-20261011-followup/REPORT.md`](../docs/audit-20261011-followup/REPORT.md)

### Archives et dossiers — audit-20261011

- [`docs/audit-20261011/FINAL_REPORT.md`](../docs/audit-20261011/FINAL_REPORT.md)

### Archives et dossiers — audit-20261128

- [`docs/audit-20261128/CHECKLIST.md`](../docs/audit-20261128/CHECKLIST.md)
- [`docs/audit-20261128/CORRECTIONS.md`](../docs/audit-20261128/CORRECTIONS.md)
- [`docs/audit-20261128/NORMALISATION.md`](../docs/audit-20261128/NORMALISATION.md)
- [`docs/audit-20261128/RAPPORT.md`](../docs/audit-20261128/RAPPORT.md)
- [`docs/audit-20261128/RECHECK_NORMALISATION.md`](../docs/audit-20261128/RECHECK_NORMALISATION.md)
- [`docs/audit-20261128/RESSOURCES.md`](../docs/audit-20261128/RESSOURCES.md)

### Archives et dossiers — audit-20261201

- [`docs/audit-20261201/01-MENUS.md`](../docs/audit-20261201/01-MENUS.md)
- [`docs/audit-20261201/02-DIALOGUES.md`](../docs/audit-20261201/02-DIALOGUES.md)
- [`docs/audit-20261201/03-INVENTAIRE.md`](../docs/audit-20261201/03-INVENTAIRE.md)
- [`docs/audit-20261201/04-MONDE-ECONOMIE.md`](../docs/audit-20261201/04-MONDE-ECONOMIE.md)
- [`docs/audit-20261201/05A-COMPLEMENT.md`](../docs/audit-20261201/05A-COMPLEMENT.md)
- [`docs/audit-20261201/05A-ENERGIES-FATIGUE.md`](../docs/audit-20261201/05A-ENERGIES-FATIGUE.md)
- [`docs/audit-20261201/05B-RELIGIONS.md`](../docs/audit-20261201/05B-RELIGIONS.md)

### Archives et dossiers — oracle-test-20261113

- [`docs/oracle-test-20261113/COST_CHECK.md`](../docs/oracle-test-20261113/COST_CHECK.md)
- [`docs/oracle-test-20261113/REPORT.md`](../docs/oracle-test-20261113/REPORT.md)

### Archives et dossiers — render-test-20261114

- [`docs/render-test-20261114/REPORT.md`](../docs/render-test-20261114/REPORT.md)
- [`docs/render-test-20261114/TRAVEL_FIX.md`](../docs/render-test-20261114/TRAVEL_FIX.md)

### Documentation des packages Python

- [`jeuxRPG/README.md`](../jeuxRPG/README.md)
- [`jeuxRPG/_balance/README.md`](../jeuxRPG/_balance/README.md)
- [`jeuxRPG/_balance/samples/README.md`](../jeuxRPG/_balance/samples/README.md)
- [`jeuxRPG/_balance/sets/README.md`](../jeuxRPG/_balance/sets/README.md)
- [`jeuxRPG/_class/README.md`](../jeuxRPG/_class/README.md)
- [`jeuxRPG/_class/_event/README.md`](../jeuxRPG/_class/_event/README.md)
- [`jeuxRPG/_class/_event/confrontation/README.md`](../jeuxRPG/_class/_event/confrontation/README.md)
- [`jeuxRPG/_class/_event/confrontation/encounter/README.md`](../jeuxRPG/_class/_event/confrontation/encounter/README.md)
- [`jeuxRPG/_class/mixins/README.md`](../jeuxRPG/_class/mixins/README.md)
- [`jeuxRPG/_class/mob/README.md`](../jeuxRPG/_class/mob/README.md)
- [`jeuxRPG/_class/place/README.md`](../jeuxRPG/_class/place/README.md)
- [`jeuxRPG/_class/place/jobs/README.md`](../jeuxRPG/_class/place/jobs/README.md)
- [`jeuxRPG/_class/res/README.md`](../jeuxRPG/_class/res/README.md)
- [`jeuxRPG/_class/res/character/README.md`](../jeuxRPG/_class/res/character/README.md)
- [`jeuxRPG/_class/res/character/invocation/README.md`](../jeuxRPG/_class/res/character/invocation/README.md)
- [`jeuxRPG/_class/res/resource_type/README.md`](../jeuxRPG/_class/res/resource_type/README.md)
- [`jeuxRPG/_class/res/team/README.md`](../jeuxRPG/_class/res/team/README.md)
- [`jeuxRPG/_class/skills/README.md`](../jeuxRPG/_class/skills/README.md)
- [`jeuxRPG/_class/stats/README.md`](../jeuxRPG/_class/stats/README.md)
- [`jeuxRPG/_class/sub_character/README.md`](../jeuxRPG/_class/sub_character/README.md)
- [`jeuxRPG/_class/sub_character/invocations/README.md`](../jeuxRPG/_class/sub_character/invocations/README.md)
- [`jeuxRPG/_core/README.md`](../jeuxRPG/_core/README.md)
- [`jeuxRPG/_core/factory/README.md`](../jeuxRPG/_core/factory/README.md)
- [`jeuxRPG/_core/save/README.md`](../jeuxRPG/_core/save/README.md)
- [`jeuxRPG/_function/Character/README.md`](../jeuxRPG/_function/Character/README.md)
- [`jeuxRPG/_function/README.md`](../jeuxRPG/_function/README.md)
- [`jeuxRPG/_function/skill/README.md`](../jeuxRPG/_function/skill/README.md)
- [`jeuxRPG/adventure/README.md`](../jeuxRPG/adventure/README.md)
- [`jeuxRPG/game_engine/README.md`](../jeuxRPG/game_engine/README.md)
- [`jeuxRPG/i18n/README.md`](../jeuxRPG/i18n/README.md)
- [`jeuxRPG/maps/README.md`](../jeuxRPG/maps/README.md)
- [`jeuxRPG/multiplayer/README.md`](../jeuxRPG/multiplayer/README.md)
- [`jeuxRPG/multiplayer/migrations/README.md`](../jeuxRPG/multiplayer/migrations/README.md)
- [`jeuxRPG/multiplayer/web/README.md`](../jeuxRPG/multiplayer/web/README.md)
- [`jeuxRPG/resources/README.md`](../jeuxRPG/resources/README.md)

### Sources et ressources de production

- [`projects/3d/README.md`](../projects/3d/README.md)
- [`projects/README.md`](../projects/README.md)
- [`projects/audio/README.md`](../projects/audio/README.md)
- [`projects/audio/foley/README.md`](../projects/audio/foley/README.md)
- [`projects/authored/README.md`](../projects/authored/README.md)
- [`projects/ui/README.md`](../projects/ui/README.md)
- [`projects/ui/journal/README.md`](../projects/ui/journal/README.md)

### Tests et validation

- [`test/README.md`](../test/README.md)

## Contrôles automatisés

Depuis la racine du dépôt :

```bash
python scripts/check_markdown_docs.py
python -m pytest test/documentation -q
```

Le vérificateur contrôle les liens locaux, les ancres Markdown, les cibles HTML locales et les références Markdown définies. Il ne vérifie pas la disponibilité HTTP des liens externes et ne peut pas valider le sens métier d'une phrase.
