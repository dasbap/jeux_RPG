# Directions données par les villageois

Mira indique la sortie sud de Rosée vers le quartier des maisons, puis les dix
cartes de la route jusqu’au port de Brume. Le sujet du camp gobelin décrit le
parcours par les remparts et l’Entrée de la lisière. Les directions ne demandent
plus de lancer un trajet depuis la carte globale. La condition de la forge est
expliquée séparément : terminer et rendre le contrat à Mira ouvre l’atelier.

Le voyageur du spawn et Rusk indiquent le chemin de Rosée ; Garrik et Néran
décrivent les accès à la carrière et le retour ; Sève indique les prairies et
le verger. Oriel explique le lac, le delta, la plage, l’île du Phare et l’auberge.
Élyne distingue le Ravin des Cendres du Ravin des Cascades et décrit l’escalier
vers le fond, l’entrée est de la grotte et le retour vers la corniche.

`scripts.author_directions` produit les phrases à partir des sorties physiques
orientées du Builder : nom de la première sortie, point cardinal et suite des
cartes. Les conseils locaux ajoutent les repères. Les identifiants des sujets,
faits et choix existants sont conservés ; demander un chemin n’accepte aucune
quête. Après modification des cartes, relancer cet auteur, valider le projet
et exporter avec `scripts.export_builder_project`.

`test_authored_directions.py` compare les indications livrées aux passages
actuels et vérifie les retours possibles. `test/checks/verify_directions.py` ouvre tous
les nouveaux sujets avec les commandes solo et contrôle la reprise de la
conversation après sauvegarde. Le pilote navigateur vérifie les trois grands
itinéraires sur ordinateur et mobile, avec défilement du dialogue.
