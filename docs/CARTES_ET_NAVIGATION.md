# Cartes et navigation

Contrôle du 26 novembre 2026 avec les skills `level-design` et `game-ui-ux`,
adaptés au moteur Python/WebGL du projet. Le catalogue du Builder reste la
source des destinations, sorties, coordonnées et sens de circulation.

## Les trois niveaux de carte

| Vue | Usage | Interaction |
| --- | --- | --- |
| Minicarte | Se situer sur le terrain exploré, suivre une cible et voir la caméra | Cliquer sur le terrain recentre la vue ; une sortie rouge permet de marcher jusqu'au passage |
| Carte générale | Comprendre les relations entre zones connues | Clic ou Entrée sélectionne une zone pour la consulter |
| Carte détaillée | Consulter les cartes, lieux et sorties d'une zone | Clic ou Entrée inspecte un point ; les actions dédiées et le double clic permettent de marcher |

La barre **Carte générale / Carte détaillée / Ma zone** permet de passer d'un
niveau à l'autre et de retrouver le lieu courant. Elle reste visible pendant
le défilement. Le fil de navigation distingue la zone consultée du lieu réel du
personnage. Consulter une carte ne déplace pas le personnage.

Une flèche indique un lien à sens unique, dans la vue générale comme dans les
détails. Deux liens opposés regroupés ne sont pas présentés comme un sens unique.
La zone actuelle est marquée « Vous êtes ici » et expose `aria-current`.
Les sorties rouges sont des passages physiques vers une autre zone ; les
sorties jaunes de la minicarte restent des repères internes. Les diligences
suivent leurs lignes dirigées et leurs droits d'embarquement propres.

La carte générale du journal reprend les coordonnées `world_view.position`
du catalogue Builder pour placer les zones ; elle ne recalcule plus une
disposition en branches indépendante du plan d'auteur. Les liaisons sont
tracées entre les positions de leurs zones source et destination. Leur
étiquette cardinale (N, E, S, O) et leur sens de circulation proviennent de la
sortie physique déclarée sur la carte source. La rose des vents fixe le nord en
haut. Les zones explorées, connues mais non explorées et non découvertes
conservent des états visuels distincts.

## Invariant des transitions

Chaque sortie physique est dirigée depuis la carte qui la déclare. Une transition
ne doit jamais déduire une destination inverse depuis l'historique du joueur :
un retour n'existe que si la carte d'arrivée déclare elle-même une sortie vers
la carte de départ. La résolution d'une sortie doit également vérifier qu'elle
appartient à la carte actuellement occupée, afin qu'une ancienne sortie ne
puisse pas être réutilisée après un changement de carte.

Les tests de topologie couvrent une progression répétée dans une même direction
(A → B → C → D), l'absence de retour implicite et l'ajout explicite d'une sortie
inverse. Le test de transition vérifie qu'une sortie conservée depuis une carte
précédente est rejetée sans modifier l'état du joueur.

## Corrections vérifiées

- Avant correction, Entrée sur une zone ou un point lançait un déplacement,
  alors que le clic simple ne faisait que consulter. Le clavier et la souris
  ont maintenant la même action de sélection.
- La minicarte cherchait le cadre d'une ancienne carte SVG. Elle lit maintenant
  la caméra native 3D et sa projection, en conservant la compatibilité SVG.
- Les liens dirigés n'avaient pas de flèche visible. Leur sens est maintenant
  dessiné à partir des données, sans inventer de retour.
- Les commandes de navigation entre vues sont explicites et restent accessibles
  pendant le défilement, y compris en paysage mobile.

Les tests de régression ont échoué avant ces corrections. Les passages directs,
la progression des donjons, le brouillard d'exploration et la caméra fixe sont
conservés. Aucune carte du catalogue n'a nécessité de modification.

## Inventaire des liens

[Le rapport JSON](audit-maps-20261126/links.json) détaille chaque carte, sortie,
coordonnée de départ et d'arrivée, changement de zone et retour direct.

- 37 cartes, regroupées en 7 zones logiques.
- 104 sorties physiques dirigées.
- 6 relais/arrêts et 7 lignes de diligence dirigées.
- 5 itinéraires historiques définis dans les données d'auteur. Ils sont
  distingués des sorties physiques qui alimentent les liens de l'atlas courant.
- Toutes les cartes sont accessibles depuis le départ et disposent d'un chemin
  de retour vers celui-ci dans le graphe physique statique.
- Aucun problème de praticabilité recensé ; sources et export concordent.

L'accessibilité statique ne signifie pas que les portes de donjon sont ouvertes
avant leur combat, ni qu'un arrêt de dépose permet de repartir en diligence.
Un retour indirect ne garantit pas un passage réciproque au même endroit.

## Reproduire

```powershell
python test/checks/verify_optional_content.py --ui-fixtures .data/quest-ui.json
node --test test/e2e/ui/verify_navigation.cjs test/e2e/ui/verify_atlas.cjs
node test/e2e/browser/verify_atlas_browser.cjs .data/quest-ui.json
python test/checks/audit_map_links.py --output .data/map-links.json
python -m pytest -q test/world/test_zone_navigation.py test/world/test_map_playability.py test/builder/test_builder_world_topology.py test/world/test_navigation.py
python test/e2e/browser/verify_coaches_browser.py --passages
```

Résultats : 20 tests Node et 33 tests Python ciblés réussis ; contrôles Chromium
sur bureau, écran large et paysage mobile. Les captures sont dans
`.data/atlas-verification/`. Le scénario de passage réel confirme les trois
sorties rouges de la Lisière, le passage interne jaune, la marche jusqu'à la
grotte, l'arrivée dans la première salle et sa sauvegarde, sans ouverture
automatique de l'atlas.

## Contrat de visibilité de l'atlas

L'atlas mondial n'énumère que les zones correspondant à une carte explorée ou à
une carte connue par un renseignement cartographique. Une zone inconnue ne doit
pas être envoyée au client et ne doit donc pas apparaître comme un nœud
« non découvert ». Les nœuds visibles sont classés en deux états : exploré ou
connu mais non exploré. Cette séparation évite de révéler indirectement les
régions absentes du journal.

Le test navigateur `test/e2e/browser/verify_journal_browser.py` prépare quatre
cartes explorées et un renseignement sur la Lisière. Sur le HEAD
`8e55ad79bf4792df3aed0eb2f8792d60d9c8df96`, le journal renvoyait quatre nœuds
explorés, un nœud connu et aucun nœud inconnu ; les directions, les positions,
les itinéraires et la correspondance des états étaient corrects. L'échec
provenait de l'assertion du test qui exigeait simultanément un nœud inconnu,
contrairement au filtrage volontaire de `cartography.project`.

La régression est couverte en exigeant au moins un nœud exploré et un nœud
connu, et en vérifiant qu'aucun nœud inconnu n'est exposé. Les tests de
navigation continuent également à vérifier les transitions physiques,
l'ouverture de l'atlas sans déplacement, la fermeture à l'arrivée, la
préservation des autres menus, le retour explicite entre pages du journal et
la conservation de l'état de navigation après actualisation.
