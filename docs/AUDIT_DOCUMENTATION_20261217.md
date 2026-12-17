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


## 6. Suivi postérieur à l'instantané initial — 17 décembre 2026

Cette section complète l'instantané initial sans réécrire les constats historiques des sections précédentes. Les statuts ci-dessous correspondent aux HEAD et exécutions GitHub observés lors du contrôle complémentaire ; ils peuvent évoluer après un nouveau push.

| PR | HEAD contrôlé | État CI au contrôle complémentaire |
|---|---|---|
| [#130](https://github.com/dasbap/jeux_RPG/pull/130) — synchronisation `master` vers `prod` | `3dfa3629c4bf57acf76048b39545d44969b26632` | Lint et Installation réussis ; Performance échoue sur `test_persistent_adventure_budget` (112,895 ms mesurés pour un seuil strict inférieur à 10 ms) ; Client Windows en cours ; Tests moteur/POC en attente. |
| [#131](https://github.com/dasbap/jeux_RPG/pull/131) — P2P phase 2 | `70fc3be05b2bb13778fa69f25a8bcd51c9cb5931` | Nouveau HEAD différent du SHA précédemment validé : Performance en cours ; les quatre autres workflows sont en attente ou en file d'attente. Les succès du SHA antérieur ne valident pas ce HEAD. |
| [#141](https://github.com/dasbap/jeux_RPG/pull/141) — assistant IA Builder | `d7e3aac89176ca60cd548d9664376cfd9d04683e` | Installation, Client Windows et Performance réussis ; Tests moteur/POC en cours ; Lint échoue sur le formatage de `test/builder/test_builder_ai.py:237`. |
| [#152](https://github.com/dasbap/jeux_RPG/pull/152) — génération IA de sprites | `38e48a91d488afc05f75ae59e9acc973b6f4da8a` | Les cinq workflows sont terminés avec succès. Les limites UI décrites dans la section 3 restent néanmoins hors du périmètre livré. |
| [#156](https://github.com/dasbap/jeux_RPG/pull/156) — navigation et transitions | `1b2b9040c3ff24a6efb41583e1acccd7ac0045d6` | Lint, Installation, Client Windows et Performance réussis ; Tests moteur/POC en cours. Les issues #153 à #155 restent ouvertes en attente de ce résultat final. |
| [#157](https://github.com/dasbap/jeux_RPG/pull/157) — présent audit documentaire | `c53eacc6ee2c6186433352350bc9bfc863626de2` | Lint, Installation et Performance réussis ; Tests moteur/POC en cours au moment du contrôle. Cette PR n'était pas incluse dans l'instantané initial. |

Évolutions de suivi depuis le premier relevé :

- La PR [#150](https://github.com/dasbap/jeux_RPG/pull/150) a été fusionnée. L'issue [#139](https://github.com/dasbap/jeux_RPG/issues/139) a été rouverte car la CI valide `pre-commit run --all-files`, mais les essais réels d'un commit local bloqué puis d'un commit corrigé accepté ne sont pas encore prouvés.
- L'issue [#120](https://github.com/dasbap/jeux_RPG/issues/120) est clôturée après validation documentée de la phase 2 du runtime hôte ; la matrice transversale [#125](https://github.com/dasbap/jeux_RPG/issues/125) reste ouverte.
- La PR #130 a été renommée et sa description précise désormais qu'il s'agit d'une synchronisation cumulative de `master` vers `prod`, pas d'une fonctionnalité P2P isolée. Son échec Performance interdit de la décrire comme entièrement verte.

Le relevé initial de la section 1 reste une photographie historique. Pour décider de l'état courant, utiliser les HEAD et statuts de cette section, puis vérifier à nouveau GitHub après chaque nouveau push.

## 7. Point d'entrée CLI manquant — contrôle complémentaire du 17 décembre 2026

Le fichier racine `main.py` importe `jeuxRPG.multiplayer.server.main` et démarre donc le serveur web par défaut. Il ne lance `jeuxRPG.cli.main` que si les arguments contiennent l'un des sélecteurs `--battles`, `--floors`, `--interactive`, `--mode`, `--world-save`, `--ticks` ou `--save`.

Le module `jeuxRPG/cli.py` est un moteur de jeu en ligne de commande distinct. Il fournit un mode aventure interactif, des combats automatiques, une simulation de tour et une simulation persistante du monde. Le test `test/server/test_i18n_and_cli.py` couvre le parseur CLI et certains scénarios, mais ne constitue pas un guide d'utilisation.

**Écart confirmé :** le README explique `python main.py` comme démarrage local et ne distingue pas suffisamment ce serveur du jeu CLI. Aucun guide CLI dédié n'a été trouvé dans les chemins documentaires contrôlés. L'architecture ne répertoriait pas non plus ce mode d'exécution séparé.

**Correction ajoutée dans cette branche :**
- création de `docs/CLI.md` ;
- clarification du démarrage web dans le README ;
- ajout du CLI comme mode distinct dans le tableau d'architecture ;
- recommandation de `python -m jeuxRPG.cli --interactive` pour lancer explicitement le jeu terminal, sans dépendre du répartiteur partiel de `main.py`.

**Limite technique à conserver visible :** les options CLI `--class`, `--name`, `--seed`, `--resources`, `--json`, `--interval` et `--no-auto-craft`, utilisées seules avec `python main.py`, ne figurent pas dans la liste de dispatch de `main.py`. Pour ces options, l'invocation directe du module CLI est la voie documentée. Ce relevé n'a pas modifié le code du répartiteur.


## 8. Suivi de la PR documentaire après ajout du guide CLI

La PR #157 a été enrichie avec `docs/CLI.md`, une clarification du README et une mise à jour de l'architecture. Le premier commit introduisant le guide est `c7bbddfda18f93823aae8f78d9400e19e0e5f635` ; les commits suivants ont corrigé le contenu et actualisé le suivi documentaire.

Au contrôle complémentaire, la branche était en retard d'un commit sur `master`. Cette divergence doit être résorbée avant validation finale. Les statuts CI sont propres à chaque SHA et doivent être relus sur la PR ; un succès sur un commit antérieur ne valide pas les commits documentaires ultérieurs.

Le guide CLI a été contrôlé contre `main.py`, `jeuxRPG/cli.py`, `jeuxRPG/multiplayer/server.py`, `pyproject.toml` et `test/server/test_i18n_and_cli.py`. Le test de parseur existant ne valide pas à lui seul l'ensemble des exemples du guide ; une exécution réelle des exemples CLI reste à ajouter ou à effectuer.


## 9. Inventaire global du Markdown et recontrôle — 17 décembre 2026

### Inventaire reproductible

Arbre Git interrogé : `d87fba091a4125eca0cb874bceaf67d4552802f6`, via l'API GitHub `git/trees/{sha}?recursive=1`. La réponse indique `truncated=false` et 1 333 entrées. Le comptage des blobs dont le chemin se termine par `.md` (sans distinction de casse) donne **172 fichiers Markdown** dans l'arbre complet :

| Périmètre | Nombre |
|---|---:|
| Racine du dépôt | 7 |
| `.agents/` (skills et références) | 52 |
| `docs/` | 106 |
| Autres répertoires (`__doc__`, `cloudflare`, `jeuxRPG`, `projects`, `test`) | 7 |
| **Total** | **172** |

Le nombre de 138 Markdown cité dans les sections précédentes correspond au périmètre historique rapporté pour la PR #130 ; il ne correspond pas au nombre total de Markdown présents dans l'arbre de la PR #157 au SHA ci-dessus. Ces deux nombres ne doivent pas être comparés comme s'ils décrivaient le même périmètre.

Cet inventaire est un comptage de chemins, pas un audit sémantique. Il ne prouve ni l'absence de liens cassés, ni l'absence de contradictions ou de doublons. Aucun des 172 fichiers n'est déclaré intégralement contrôlé sur la seule base de ce comptage.

### Vérification ciblée du guide CLI

Le contenu de `jeuxRPG/cli.py` et `main.py` au même SHA a été comparé aux exemples et commandes de `docs/CLI.md`. Les options `--interactive`, `--battles`, `--save`, `--mode`, `--floors`, `--seed`, `--world-save`, `--ticks`, `--interval`, `--resources`, `--json` et `--no-auto-craft` existent dans le parseur. Les commandes interactives documentées correspondent aux gestionnaires présents dans `jeuxRPG/cli.py`. Le dispatch limité de `main.py` est également décrit : l'invocation directe `python -m jeuxRPG.cli` évite cette limite.

**Limite :** cette comparaison est statique. Les exemples CLI n'ont pas été exécutés dans un environnement installé pour ce contrôle ; elle ne vaut pas preuve de rejeu.

### Portée du vérificateur documentaire présent dans le dépôt

`.agents/skills/game-docs/scripts/check_docs.py` décrit un vérificateur de liens et de conventions pour un GDD organisé autour de `GDD.md` et de dossiers de fonctionnalités. Son propre en-tête indique qu'il lit un répertoire documentaire donné et ne lance pas d'autres programmes. Il ne constitue pas, sans adaptation ni invocation documentée sur l'ensemble du dépôt, une preuve d'audit exhaustif des 172 fichiers Markdown.

### CI du HEAD connu et divergence de branche

Sur le HEAD `d87fba091a4125eca0cb874bceaf67d4552802f6`, quatre workflows GitHub Actions ont été retrouvés, tous terminés avec succès :

| Workflow | Exécution |
|---|---|
| Lint et syntaxe | [50074102788](https://github.com/dasbap/jeux_RPG/actions/runs/50074102788) |
| Installation et lancement | [50074102322](https://github.com/dasbap/jeux_RPG/actions/runs/50074102322) |
| Performance du moteur | [50074102592](https://github.com/dasbap/jeux_RPG/actions/runs/50074102592) |
| Tests du moteur et du POC | [50074102323](https://github.com/dasbap/jeux_RPG/actions/runs/50074102323) |

Ces quatre résultats valident uniquement ce SHA. Ils ne constituent pas une exécution de contrôles spécifiques de liens Markdown ou de rejeu des commandes de tous les guides. Aucun workflow Client Windows n'est associé à ce SHA.

Au nouveau contrôle, `master` pointe sur `3dfa3629c4bf57acf76048b39545d44969b26632`, alors que la base enregistrée dans la PR est encore `547c55cb1500b807e2fe2d80fa21b6804a6d0812`. La comparaison de `master` courant avec le HEAD de la PR indique une divergence : **17 commits en avance et 1 commit en retard**. La synchronisation de la branche et une nouvelle CI sur le HEAD résultant restent nécessaires.

### État de clôture

- [x] Inventorier les chemins Markdown de l'arbre complet au SHA indiqué (172 fichiers, arbre non tronqué).
- [x] Comparer statiquement le guide CLI avec son parseur et son point d'entrée.
- [x] Relever les quatre résultats CI du HEAD exact.
- [ ] Auditer le contenu des 172 Markdown, leurs liens et leurs références croisées.
- [ ] Contrôler les commandes, installations, builds et procédures de déploiement, et rejouer celles qui sont exécutables.
- [ ] Synchroniser la branche avec `master` et rejouer la CI complète sur le nouveau HEAD.

L'audit demeure **partiel**. La mission ne doit pas être déclarée terminée avant les éléments non cochés.
