# Portée des succès

Les succès appartiennent à l’aventure partagée du groupe. Les conversations et
les quêtes narratives restent personnelles.
En solo, le groupe contient un seul personnage. Une mort de créature créditée
au groupe produit un seul événement, y compris si une invocation porte le coup.
Une victoire des gardes sans participation du groupe et l’entraînement n’ajoutent
aucun kill. Chaque événement garde l’identifiant de l’espèce, de la zone et de
la carte. Les variantes de gobelins restent des espèces distinctes : un garde
gobelin n’est pas automatiquement un gobelin des bois. Les anciens identifiants
de renommage restent reconnus, sans fusionner les parents d’héritage des modèles.

L’audit a trouvé un titre trompeur : le succès général de 50 créatures portait
le titre « Fléau des gobelins ». Il devient « Chasseur aguerri » en gardant son
identifiant, les statistiques et les droits déjà acquis. Un nouvel objectif de
50 gobelins des bois utilise explicitement `target: goblin`. Les autres objectifs
généraux de créatures restent cumulés, comme leur nom l’annonce.

Vingt nouveaux succès complètent le catalogue : douze objectifs d’espèce à
5/25 éliminations (rat des champs, loup gris, scarabée des prés, slime bleu, garde
gobelin et golem de pierre), cinquante gobelins des bois, quatre découvertes
(port, grotte de la Cascade, lac et île du Phare), la quête finale du littoral,
dix fabrications et cinq quêtes différentes.

Les sauvegardes qui ne possèdent qu’un ancien total global ne permettent pas
de reconstruire les espèces : ce total reste global. Les compteurs détaillés
existants sont réutilisés ; aucun kill historique n’est attribué arbitrairement
à chaque créature. Les succès déjà obtenus restent obtenus.

Tests : `test_authored_achievements.py` vérifie le catalogue livré, les sept
espèces et la migration des agrégats ; `test_achievement_scopes.py` couvre les
filtres combinés, entraînement, renommages, collisions de titre et victoires.
