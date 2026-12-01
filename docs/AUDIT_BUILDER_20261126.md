# Inventaire du Builder et des fonctionnalités locales

Audit du 26 novembre 2026, sur `projects/authored` et son export `jeuxRPG/maps`.
Les opérations utilisent des copies et des bases de test. Aucun service distant
n'est modifié. L'[inventaire détaillé JSON](audit-builder-20261126/inventory.json)
contient chaque quête, espèce, placement, matériau, recette et panoplie avec ses liens.

## Données contrôlées

| Élément | Nombre | Contrôle |
| --- | ---: | --- |
| Cartes | 37 | Validation du projet et de la praticabilité |
| Espèces | 58 | Héritage, classe, butin et associations visuelles |
| Placements directs de créatures | 172 | Espèce, position et carte |
| Identifiants de sites / PNJ | 25 | Emplacements et donneurs des quêtes |
| Quêtes | 26 | Donneur, objectif, prérequis et récompense |
| Succès | 13 | Références et prérequis croisés |
| Matériaux | 177 | Sources de loot, achats et utilisation par la forge |
| Recettes d'équipement | 14 | Coûts, classes, emplacement et panoplie |
| Panoplies | 1 | Pièces distinctes, compatibilité et paliers cumulés |

Les cinq catalogues source et export sont identiques après comparaison JSON.
Le validateur du projet et l'inventaire des références ne signalent aucune
anomalie dans les données actuellement livrées. Toutes les recettes ont des
sources de matériaux configurées ; les objectifs de chasse ont des placements
directs et leurs donneurs sont présents.

La forge propose dix pièces d'armure et quatre armes : une épée pour le
Chevalier, un arc pour l'Archer, et deux bâtons/sceptres pour Mage, Prêtre et
Nécromancien. Le Chevalier voit onze recettes compatibles. Les quatre nouvelles
espèces de contrats alimentent leurs fabrications et perfectionnements.

La panoplie de la Lisière contient six emplacements distincts, accessibles aux
cinq classes jouables. Ses paliers 2/4/5 sont réalisables. À cinq ou six pièces,
les bonus cumulés sont +12 PV, +3 endurance, +2 force, +2 intelligence et
+3 sagesse. L'amélioration ne recompte pas les paliers.

## Constats à conserver dans l'inventaire

- Treize espèces n'ont pas de placement direct sur les cartes. Leur présence
  dans le catalogue ne prouve pas une apparition jouable ; les arrivées
  dynamiques et scénarios particuliers restent à distinguer des placements.
- Cent soixante-cinq matériaux ne sont utilisés ni par les recettes actuelles
  ni par leurs coûts rares d'amélioration. Cela ne constitue pas une erreur de
  référence et ne justifie pas de supprimer leurs identifiants.
- `oreille_gobelin` n'a aucune source directe de drop ou d'achat recensée. Aucune
  recette actuelle ne l'exige ; il est conservé pour la compatibilité des données.
- Le contrôle des acquisitions porte sur les drops et achats déclarés. Il ne
  mesure ni le temps de farm, ni l'équilibrage, ni tous les événements scriptés.

## Bugs reproduits et corrigés pendant cet audit

### Cycle entre quête et succès

Le Builder acceptait une quête exigeant un succès décerné après cette même quête,
ainsi qu'un cycle transitif passant par une autre quête. Ces contrats étaient
impossibles à débloquer. Le contrôle parcourt maintenant le graphe des quêtes
et des succès ciblant explicitement une quête. Les compteurs généraux de succès
restent autorisés, sans supposer qu'ils dépendent de chaque quête du jeu.

Deux reproductions échouaient avant correction ; elles passent ensuite, avec
un troisième test pour les dépendances valides. Les catalogues livrés ne
contenaient pas ce cycle.

### Scénario de contrôle UI des quêtes et de la forge

Le pilote `verify_quest_ui.cjs` ne chargeait pas les fonctions des sprites dans
le contexte JavaScript du client et s'arrêtait sur `entitySprite` absent. Il
comptait également dix recettes, avant l'ajout des armes par classe. Il charge
désormais ses dépendances ensemble et vérifie les identifiants des recettes
compatibles provenant du scénario. La forge verrouillée/déverrouillée, les
filtres, le suivi des quêtes et les paliers de panoplie sont vérifiés.

## Vérifications reproductibles

```powershell
.venv-reprise/Scripts/python.exe test/checks/audit_builder_content.py --output .data/builder-inventory.json
.venv-reprise/Scripts/python.exe -m pytest -q test/builder/test_builder_requirement_cycles.py test/builder/test_builder_content_inventory.py test/story/test_quest_requirements.py test/economy/test_equipment_sets.py test/combat/test_class_weapons.py
.venv-reprise/Scripts/python.exe test/checks/verify_optional_content.py --ui-fixtures .data/quest-ui.json
node test/e2e/ui/verify_quest_ui.cjs .data/quest-ui.json
.venv-reprise/Scripts/python.exe -m ruff check jeuxRPG scripts test
```

Le premier passage de la suite Python complète a réussi : 2 256 tests passants,
8 ignorés. Le passage final, nouveaux contrôles inclus, réussit également :
**2 261 tests passants, 8 ignorés**. Ruff ne signale aucun diagnostic et les
budgets de qualité passent. Un avertissement de dépréciation Starlette/httpx
provient des dépendances de test.
Le parcours de contenu actuel et sa vérification DOM ont également réussi.
Le contrôle DOM ne remplace pas une manipulation exhaustive de tous les
formulaires graphiques du Builder.

## Découpage Git demandé

Les lots comprennent aussi les modifications déjà présentes avant cet audit :
skills du projet ; réductions de dégâts ; qualité et fixtures ; préférences
du client ; sauvegardes solo ; fermeture/export Windows ; sauvegardes Android ;
mesures D1 ; projectiles ; modèles et animations Blender ; dépeçage ; audit du
Builder. Les fichiers communs sont indexés par partie lorsque nécessaire.

| Commit local | Fonctionnalité |
| --- | --- |
| `e51e64d` | Skills adaptés au moteur maison |
| `0679053` | Résistances et réductions de dégâts |
| `b83e99f` | Qualité Python, outils et fixtures |
| `012a2f4` | Préférences lorsque le stockage est refusé |
| `8a42e0e` | Sauvegardes solo et récupération des anciennes bases |
| `b35579b` | Fermeture et export Windows |
| `3175c07` | Sauvegardes Android |
| `270bc53` | Outils de mesure des coordinateurs D1 |
| `6f296c3` | Projectiles suivant les cibles mobiles |
| `e2217da` | Modèles Blender, raccords des armes et morts sur le dos |
| `a5c71d3` | Ciseaux pour le dépeçage |
| Présent commit | Inventaire du Builder et cycles quêtes/succès |

Les exécutables, caches, profils de sauvegarde, captures et sorties `dist/`
restent locaux. Les sauvegardes automatiques Blender et scènes pilotes sont
exclues ; les deux scènes Blender éditables principales sont conservées.
Aucun push ou déploiement n'est effectué par cette demande de commits locaux.
