# Quêtes du port et du littoral de Brume

Huit quêtes secondaires s'ajoutent aux 26 quêtes historiques. **Oriel** et
**Élyne** les proposent au port de Brume, à leurs emplacements habituels.
Elles utilisent les mêmes objectifs pour toutes les classes. Les niveaux
indiqués sont des conseils, pas des conditions d'accès aux cartes.

| Quête | Donneur | Objectif | Niveau conseillé | XP |
| --- | --- | --- | ---: | ---: |
| Les repères des marées | Oriel | Examiner les repères du lac, du delta et de la plage | 3 | 250 |
| Les marques des cargaisons | Oriel | Relever les marques des caisses de la plage et de l'Île des Coquillages | 4 | 300 |
| Le carnet et les reflets | Oriel | Comparer le carnet du phare et la tablette du lac | 4 | 350 |
| D'une balise à l'autre | Oriel | Examiner la balise du phare et le registre de l'Île de la Lanterne | 5 | 450 |
| Un chenal encombré | Élyne | Vaincre 3 slimes bleus au Delta des Roseaux | 3 | 350 |
| Les chemins du sable | Élyne | Vaincre 3 Scarabées des prés sur la Plage des Coquillages | 4 | 350 |
| Les eaux de la lagune | Élyne | Vaincre 2 slimes bleus à la Lagune des Roseaux | 5 | 450 |
| La relève du littoral | Élyne | Faire le bilan avec Oriel après les patrouilles et le relevé des balises | 5 | 500 |

Les repères des marées ouvrent les cargaisons et le carnet ; rendre le carnet
ouvre les balises. Rendre la patrouille du delta ouvre celle de la lagune.
La relève demande la remise des patrouilles du delta et de la plage et du
relevé des balises. Remplir un compteur sans rendre sa quête ne suffit pas.

Les huit quêtes donnent **3 000 XP** au total. Les balises donnent le titre
**Éclaireur des Marées** et la relève celui de **Veilleur du Littoral**.
Les récompenses se récupèrent auprès du donneur, une seule fois. Aucune
quête n'est répétable. Les caisses se repèrent sur place : elles ne deviennent
pas des objets d'inventaire et aucun pilotage de bateau n'est nécessaire.

Neuf objets inspectables utilisent les sprites et modèles 3D existants de
bornes, de livres et de caisses. Ils sont accessibles par des chemins ou des
pontons. Le delta et la plage reçoivent chacun trois spawners adaptés à leur
contrat ; les deux slimes de la lagune existaient déjà. Vaincre la même espèce
sur une autre carte ne fait pas progresser ces contrats.

Les sources sont `projects/authored/`, l'export livré `jeuxRPG/maps/`.
`scripts/brume_quest_catalog.py` décrit les textes et objectifs ;
`scripts/author_brume_quests.py` installe le pack une seule fois sans remplacer
l'histoire des Veilleurs. Les quêtes et dialogues restent éditables dans le
Builder. Les lectures déjà effectuées sont reconnues, y compris après reprise.

## Vérification locale

```powershell
python -m pytest -q test/story/test_brume_quests.py test/story/test_narrative.py test/story/test_quest_requirements.py test/story/test_quest_types.py test/builder/test_optional_content.py test/builder/test_export_catalog_history.py test/world/test_brume_coast.py test/world/test_world_expansion.py
python test/checks/verify_brume_quests.py --output .data/brume-quests-fixtures.json
node test/e2e/browser/verify_brume_quests_browser.cjs .data/brume-quests-fixtures.json
```

Les 55 tests ciblés passent. Les huit quêtes sont acceptées, progressées et
rendues via les commandes du moteur. Sont contrôlés : les refus de remise
prématurée, les prérequis, les mauvais lieux de chasse, l'absence de double
récompense, le progrès personnel et la conservation après sérialisation.
Le navigateur vérifie les boutons des deux donneurs, un indice et le journal
avec huit quêtes terminées ; captures dans `.data/brume-quests-preview/`.

Le client Windows est reconstruit. Son archive solo contient les 34 quêtes et
correspond exactement au contenu du Builder. Le portable
`dist/client/Jeux-RPG.exe` passe le chargement hors ligne, la migration et la
fermeture/reprise avec une copie du profil existant : les deux personnages,
leurs niveaux, inventaires et pièces d'or sont conservés.
