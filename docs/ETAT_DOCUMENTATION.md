# État documentaire et qualité du dépôt

> **Instantané historique du 4 décembre 2026 :** les SHA, nombres et états ci-dessous décrivent exclusivement le relevé historique conservé dans ce document. Pour le contrôle transversal du 17 décembre 2026, les PR ouvertes et les corrections documentaires récentes, consulter [l'audit documentaire transversal](AUDIT_DOCUMENTATION_20261217.md). Ne pas interpréter les données historiques comme un état courant de `master`.

**Révision de code auditée :** `a7bb5d9b275df8642d0c072b6b1a4c578b0a3334`  
**HEAD de branche utilisé pour le relevé CI final :** `0fc90402cdf23745d67056040f34a402c8406b7b`  
**Branche :** `rpg/normalisation-111`  
**Date du relevé :** 4 décembre 2026  
**Portée :** inventaire Git, structure documentaire, références des audits, branches et exécutions CI visibles. Ce document ne certifie pas chaque affirmation des 159 fichiers Markdown ni toutes les fonctionnalités du jeu.

> Ce fichier est la synthèse de référence pour l'état documentaire de cette révision. Les audits datés restent des traces historiques : leurs cases cochées et leurs résultats ne sont pas automatiquement reportés sur un commit ultérieur.

## 1. État du dépôt à la révision auditée

| Indicateur | Valeur observée |
| --- | ---: |
| Fichiers suivis dans l'arbre Git | 1 091 |
| Fichiers Markdown | 159 |
| Skills contenant un `SKILL.md` | 19 |
| Workflows GitHub Actions | 11 |
| Fichiers modifiés par rapport à `master` dans la PR 111 | 113 |
| Commits de la PR en avance sur `master` | 77 |
| Commits de retard de la PR sur `master` | 0 |

Sources : arbre Git récursif de la branche et comparaison GitHub de `master` avec `rpg/normalisation-111`, relevés le 4 décembre 2026.

- [PR 111](https://github.com/dasbap/jeux_RPG/pull/111)
- [Contrôles de la PR 111](https://github.com/dasbap/jeux_RPG/pull/111/checks)
- [Workflow de publication](../.github/workflows/deploy-vercel.yml)

## 2. Branches et publication

Au relevé :

| Référence | État observé |
| --- | --- |
| `master` | Référence de développement, commit `483e9a6` |
| `prod` | 87 commits derrière `master`, aucun commit supplémentaire par rapport à celui-ci |
| `rpg/normalisation-111` | Commit `a7bb5d9`, 77 commits devant `master`, aucun retard |

La PR 111 est ouverte et en brouillon au moment du relevé. La branche de normalisation n'est donc pas la version publiée.

Le workflow de déploiement est déclenché sur `prod`. Une modification présente sur `master` ou sur la branche de la PR n'est pas publiée automatiquement. Ne pas annoncer une fonctionnalité comme disponible en production sans vérifier le déploiement correspondant.

Ces nombres sont un instantané du 4 décembre 2026 ; ils doivent être recalculés avant toute fusion ou publication.

## 3. CI : ce qui est démontré

Six exécutions de workflows associées au commit de base `a7bb5d9` ont été relevées avec une conclusion réussie. Après les corrections documentaires, le HEAD est `0fc9040` : cinq exécutions CI étaient visibles lors du relevé final, dont deux en cours et trois en attente. Aucun résultat final n'est revendiqué pour ce nouveau HEAD.

Cela démontre le succès des six exécutions historiques sur le SHA de base uniquement. Cela ne démontre pas :
- que tous les workflows du dépôt ont été exécutés sur ce commit ;
- que tous les parcours manuels, visuels, tactiles ou multi-session ont été réalisés ;
- que la capacité de production à 40 joueurs est garantie ;
- que les anciennes sauvegardes Windows ont été migrées sur des données réelles ;
- que chaque critère métier des audits historiques est satisfait.

La CI doit toujours être citée avec le SHA exact, le nom du workflow et son URL. Un résultat sur un ancien SHA reste une preuve historique.

## 4. Documents de référence

| Document | Rôle et règle d'usage |
| --- | --- |
| [Architecture](ARCHITECTURE.md) | Modes d'exécution, persistance, capacité et limites techniques. |
| [Politique de qualité](ENGINE_QUALITY.md) | Conventions et contrôles qualité du moteur. |
| [Checklist A111](normalisation-111.md) | Historique détaillé des critères de la PR 111. Ses synthèses datées ne décrivent pas automatiquement le dernier commit. |
| [Contre-audit du 4 décembre](normalisation-recheck-20261204.md) | Instantané basé sur `4f6f4f1`, à lire comme preuve historique et non comme audit de `a7bb5d9`. |
| [Installation des skills](../.agents/skills/INSTALLATION.md) | Inventaire local des skills, corrigé pour correspondre à l'arbre Git. |

**Règle de priorité :** pour l'état actuel, utiliser le code et les tests à la révision indiquée, puis ce document pour le statut de l'audit documentaire. Les rapports historiques servent à retrouver le contexte et les décisions, pas à certifier le présent.

## 5. Écarts documentaires confirmés

| Priorité | Écart | Correction attendue |
| --- | --- | --- |
| Haute | L'inventaire des skills ne correspondait pas à l'arbre Git : 19 fichiers `SKILL.md`, dont `rpg-blender-models`, et pas de `AGENTS.md` à la racine. | Inventaire et consignes d'installation corrigés dans [INSTALLATION.md](../.agents/skills/INSTALLATION.md). |
| Haute | La checklist A111 expose plusieurs synthèses sur des SHA antérieurs comme si elles pouvaient être lues sans avertissement temporel. | Conserver l'historique, signaler son périmètre et renvoyer vers cette synthèse. |
| Haute | Le contre-audit du 4 décembre est basé sur `4f6f4f1`, pas sur le HEAD actuel `a7bb5d9`. | Marquer explicitement ce document comme instantané historique. |
| Moyenne | La documentation générale ne donne pas de point d'entrée unique pour distinguer l'état documentaire courant des rapports datés. | Lier cette synthèse depuis le README et l'architecture. |
| À vérifier | Les 159 fichiers Markdown n'ont pas tous fait l'objet d'une vérification sémantique ligne par ligne dans ce relevé. | Poursuivre par lots : liens, affirmations chiffrées, commandes, chemins, statuts et preuves. |
| À vérifier | Les 93 règles historiques de normalisation n'ont pas été rejouées intégralement sur `a7bb5d9`. | Ne déclarer aucune conformité globale avant une revue règle par règle avec preuve sur le SHA courant. |

## 6. Règles de maintenance documentaire

1. Chaque affirmation technique doit avoir une source unique : code, configuration, test ou décision explicite.
2. Chaque résultat de test doit nommer le SHA, la commande ou le workflow et le périmètre réellement couvert.
3. Une case cochée ne signifie pas que tout le parcours est validé : écrire la portée précise de la preuve.
4. Distinguer systématiquement `présent`, `activé`, `testé`, `vérifié manuellement` et `déployé`.
5. Les valeurs métier non décidées restent ouvertes ; ne pas inventer de seuil de confiance, coût, budget ou règle diplomatique.
6. Les rapports historiques ne sont pas réécrits pour faire croire qu'un contrôle ancien a été rejoué. Ils sont datés et reliés à la synthèse courante.
7. Avant une fusion ou un déploiement, mettre à jour le SHA, les comparaisons de branches et les preuves CI.

## 7. Limites de cet audit

Ce relevé est un audit de traçabilité documentaire et de l'état Git/CI. Il ne constitue pas :
- un audit exhaustif de sécurité ;
- une revue de chaque fonction ou de chaque test ;
- une validation visuelle du jeu sur appareils réels ;
- un test de charge de la production Vercel/D1 ;
- une certification de compatibilité des sauvegardes historiques ;
- une validation complète des 93 règles métier.

Les points non vérifiés restent explicitement ouverts.