# Audit documentaire transversal — 17 décembre 2026

**Dépôt :** [dasbap/jeux_RPG](https://github.com/dasbap/jeux_RPG)  
**Branche de référence :** `master`  
**SHA de référence :** `547c55cb1500b807e2fe2d80fa21b6804a6d0812`  
**Date du relevé :** 17 décembre 2026  
**Périmètre :** README principal, documents d'architecture et de suivi, état des six PR ouvertes au moment du relevé, fichiers modifiés et éléments documentaires associés.

> Cet audit est un instantané. Il ne certifie pas l'ensemble des affirmations de tous les fichiers Markdown. Les résultats CI et les validations ne valent que pour le SHA et le scénario explicitement indiqués.

## 1. État des PR ouvertes

Six PR ouvertes ont été recensées le 17 décembre 2026 :

| PR | Sujet | Fichiers modifiés | État documentaire observé |
|---|---|---:|---|
| [#130](https://github.com/dasbap/jeux_RPG/pull/130) | P2P — titre « Update » | 895 | Description « ajout du p2p » insuffisante au regard du périmètre : 999 611 ajouts et 164 991 suppressions annoncés par GitHub. La PR contient notamment 138 fichiers Markdown et 9 workflows. Audit sémantique exhaustif non réalisé. |
| [#131](https://github.com/dasbap/jeux_RPG/pull/131) | P2P phase 2 — adaptateurs de persistance | 60 | Description détaillée et critères de validation explicites. Le corps de PR référence le SHA validé `c5eb75b47cb622b0355731cc721eb82127d05181`. La progression associée est propre à sa branche et ne décrit pas `master`. |
| [#141](https://github.com/dasbap/jeux_RPG/pull/141) | Assistant IA du Builder | 5 | [La documentation `docs/BUILDER_AI.md`](https://github.com/dasbap/jeux_RPG/blob/builder/ai-agent-141/docs/BUILDER_AI.md) et le guide du Builder décrivent correctement le mode conseil uniquement, le fournisseur configurable et les limites d'exécution observées dans le module. |
| [#150](https://github.com/dasbap/jeux_RPG/pull/150) | Pre-commit et Ruff | 4 | `.pre-commit-config.yaml` et `pyproject.toml` fixent Ruff 0.16.10 et configurent lint/formatage. La documentation décrit les commandes. La PR laisse explicitement à valider le blocage réel d'un commit local et la CI sur son HEAD courant. |
| [#152](https://github.com/dasbap/jeux_RPG/pull/152) | Socle de génération IA de sprites 2D | 3 | [La documentation `docs/SPRITE_GENERATION.md`](https://github.com/dasbap/jeux_RPG/blob/feature/ai-2d-sprite-generation/docs/SPRITE_GENERATION.md) décrit le contrat, le fournisseur et les limites. Le panneau Builder, l'aperçu interactif et la validation avant ajout au catalogue restent explicitement hors de cette étape. Le document est sur la branche de PR, pas sur `master`. |
| [#156](https://github.com/dasbap/jeux_RPG/pull/156) | Cohérence des cartes et transitions | 11 | La PR ajoute un invariant de sortie dirigée et des tests de topologie. La mise à jour de `docs/CARTES_ET_NAVIGATION.md` est sur la branche de PR ; elle n'est pas encore présente sur `master`. |

Les nombres de fichiers et statistiques de la PR #130 sont ceux retournés par GitHub au moment du relevé. Ils ne constituent pas une revue du contenu ni une preuve que chaque fichier est nécessaire.

## 2. Écarts et corrections documentaires identifiés

| Priorité | Document / zone | Constat | Traitement |
|---|---|---|---|
| Haute | `README.md`, section « Audit et restauration » | L'affirmation selon laquelle seules les branches `master` et `prod` restent actives est contredite par les branches de travail des PR ouvertes. | Remplacer par une description distinguant branches de référence, branches de PR et publication. |
| Haute | `docs/ETAT_DOCUMENTATION.md` | Le document affiche encore le relevé du 4 décembre comme synthèse de référence sans rendre assez visible qu'il s'agit d'un instantané historique. | Conserver les chiffres historiques et ajouter un pointeur vers cet audit daté. |
| Moyenne | `docs/ARCHITECTURE.md` | L'introduction du 19 novembre et le paragraphe sur les branches ne reflètent pas les PR de décembre. | Ajouter un statut de suivi daté et renvoyer vers cet audit. |
| Moyenne | `docs/P2P_HYBRID_MIGRATION.md` | L'audit du 5 décembre reste valide pour son SHA, mais sa clôture de phase 0 peut être interprétée à tort comme une livraison P2P complète. | Ajouter une note de suivi séparant phase 0, travaux phase 2 et fonctionnalités P2P non démontrées. |

## 3. Faits techniques documentés et limites

### Assistant IA du Builder — PR #141

Le module observé construit un contexte limité par liste blanche : carte active, dimensions, biome, compteurs, outil actif et capacités de conseil. Le prompt système indique qu'aucun outil d'édition n'est connecté. La documentation ne doit donc pas présenter cette étape comme un agent capable de modifier ou sauvegarder les cartes.

### Génération IA de sprites — PR #152

Le module observé expose un contrat de génération, un adaptateur HTTP et un convertisseur de spritesheet. L'appel réseau est déclenché explicitement. Les tests utilisent un transport simulé. La documentation indique correctement que l'interface utilisateur de génération n'est pas encore intégrée.

### Pre-commit — PR #150

La configuration observée exécute Ruff sans correction automatique et vérifie le formatage. La dépendance de développement fixe Ruff à 0.16.10. Cela prouve la configuration déclarée, pas encore qu'un commit local invalide est effectivement bloqué sur tous les postes.

### Navigation — PR #156

[La documentation de la branche](https://github.com/dasbap/jeux_RPG/blob/rpg/world-map-transition-consistency/docs/CARTES_ET_NAVIGATION.md) décrit le refus des sorties périmées, l'absence de retour implicite et la progression A → B → C → D. Ces affirmations restent à vérifier avec les tests et la CI du HEAD de la PR avant de les reporter comme état intégré à `master`.

### P2P — PR #130 et #131

L'audit initial du 5 décembre reste un instantané du SHA qu'il cite. La progression phase 2 de la PR #131 concerne sa branche. Ni la clôture de phase 0 ni l'existence d'un runtime hôte candidat ne démontrent que WebRTC, TURN, l'élection d'un hôte joueur ou le failover sont livrés et activés en production. Chaque capacité doit être associée à du code, un test et une validation sur le SHA courant.

## 4. Convention de commits documentaire et de tests

Tous les commits de documentation et de tests concernés par cette convention utilisent :

```text
doc(sujet): action
```

Exemples :

- `doc(cartes): couvrir les transitions dirigées`
- `doc(p2p): actualiser le suivi de phase 2`
- `doc(builder): documenter les limites de l'assistant IA`
- `doc(tests): ajouter les scénarios de régression`

Le sujet identifie le domaine concerné ; l'action décrit la modification. Les anciens commits ne sont pas réécrits.

## 5. Limites et suite de l'audit

- Les 138 Markdown de la PR #130 ne sont pas encore tous examinés ligne par ligne.
- Les commandes de test de chaque document ne sont pas toutes rejouées dans cet audit.
- Les statuts CI de tous les HEAD des six PR n'ont pas été collectés et comparés dans ce relevé.
- Les liens internes et externes de tous les fichiers Markdown ne sont pas encore contrôlés automatiquement.
- Les descriptions et checklists des PR doivent être réévaluées après chaque nouveau commit.

Aucune PR n'est fusionnée par cet audit. Les documents historiques doivent rester datés et ne pas être réécrits pour leur attribuer des preuves nouvelles.
