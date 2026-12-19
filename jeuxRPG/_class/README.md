# Modèles métier

Ce répertoire rassemble les classes qui représentent les concepts du jeu : personnages, créatures, lieux, équipes, ressources, statistiques, compétences et événements.

## Organisation

- `character.py` et `universal_character.py` portent les modèles de personnage.
- `mixins/` regroupe des comportements réutilisables (combat, santé, énergie, progression, navigation et altérations).
- `mob/` et `sub_character/` décrivent les créatures et variantes jouables ou non-jouables.
- `place/` contient les modèles de lieux, bâtiments, villages, navigation et métiers.
- `res/` contient les types et définitions de ressources, classes, équipes et statistiques.
- `skills/` contient les modèles de compétences et de leurs effets.
- `_event/` regroupe les événements et rencontres de combat.

Les classes de ce répertoire décrivent le domaine. Les règles d'exécution, la persistance et les services réseau sont gérés dans d'autres sous-packages.

- [Confrontations et rencontres](<escape>_event/confrontation/README.md</escape>)
- [Métiers et PNJ](place/jobs/README.md)
- [Modèles de classes et statistiques](res/character/README.md)
- [Équipes et alliances](res/team/README.md)
- [Invocations](sub_character/invocations/README.md)
- [Types d'état](stats/README.md)
