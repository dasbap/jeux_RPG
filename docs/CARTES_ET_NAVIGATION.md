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


## Contrat commun des passages

Le module `jeuxRPG.multiplayer.passage_contract` expose une représentation de
lecture commune aux sorties de carte et aux itinéraires spéciaux. Elle contient
un identifiant stable (identifiant auteur, identifiant de liaison ou identifiant
dérivé de la carte et de la case), un type, une position, une destination, une
case d'arrivée, les conditions d'accès et le sens de circulation.

Les types explicites acceptés pour une sortie sont :

- `physical` : passage physique générique ;
- `door`, `stairs`, `tunnel` : sous-types physiques déclarés par le Builder ;
- `boundary` : passage qui franchit le bord d'une carte, avec ou sans destination locale ;
- `special` : lien spécial, notamment une provenance de déplacement rapide.

Les itinéraires de voyage rapide/diligence sont projetés en liens `special`
avec `route_contract`. Ils conservent leur modèle de transport existant et ne
sont pas convertis en sorties physiques. Le champ `world_exit` reste une
métadonnée historique indépendante du type : il n'est pas assimilé à une sortie
de bord.

Les anciens catalogues sans `type` ni `access` sont interprétés à la lecture
sans ajout ni réécriture : une sortie sur le bord est classée `boundary`, une
sortie intérieure `physical`, un lien rapide `special`, et l'accès est
considéré `open`. Les identifiants manquants sont dérivés de la carte et de la
position. La validation et la sauvegarde conservent les champs historiques.

Le Builder permet maintenant de choisir un type et un état d'accès :
`open`, `blocked`, `locked`, `destroyed` ou `event`. Un accès événementiel
exige un `event_id` et le moteur ne l'autorise que si le drapeau correspondant
est vrai dans `party.flags`. Les états bloqué, verrouillé et détruit refusent
la transition avant toute mutation de l'état du joueur. Les verrouillages de
salle de donjon existants restent appliqués en complément.

Le sens est dirigé par défaut. La représentation indique `bidirectional`
uniquement lorsqu'une sortie inverse est elle-même déclarée ; aucune connexion
de retour n'est créée par la lecture du contrat. Le Builder ne crée une sortie
inverse que lorsque l'option correspondante est explicitement sélectionnée.

### Limites restant à valider

- Les types `door`, `stairs` et `tunnel` sont des métadonnées de classification :
  ils n'introduisent pas encore d'animations, de géométrie ou de règles de
  déplacement distinctes.
- L'état `destroyed` est reconnu et bloque le passage, mais aucun système de
  destruction/réparation en jeu n'est relié à ce champ.
- Le drapeau événementiel est lu dans `party.flags` ; le cycle de vie des
  événements et sa persistance à travers toutes les versions de sauvegarde
  doivent encore être vérifiés.
- La compatibilité de lecture/sauvegarde des anciens catalogues est testée,
  mais une reprise complète après transition réelle, arrêt du serveur et
  rechargement n'est pas démontrée par ces seuls tests.
- La synchronisation de ces états entre plusieurs joueurs, les transitions
  simultanées et la résolution des conflits P2P restent hors de ce contrat
  local et nécessitent un chantier multijoueur dédié.

## Cohérence des catalogues de cartes et d'espèces

La validation d'un catalogue de cartes chargé depuis un répertoire utilise le
catalogue mobs.json présent dans ce même répertoire. Elle ne doit pas comparer
les spawners de cartes exportées avec le catalogue d'espèces global déjà chargé
par un autre contexte (par exemple les fixtures de tests). Si le répertoire ne
contient pas de catalogue d'espèces, les appels de validation en mémoire
conservent le catalogue configuré par défaut.

Cette sélection de catalogue ne relâche aucune règle : chaque spawner doit
toujours référencer une position déclarée dans spawns, une position unique et
une espèce existante dans le catalogue associé. Les tests chargent explicitement
jeuxRPG/maps alors que l'environnement de test pointe vers
test/fixtures/reference_world, puis vérifient qu'une espèce inconnue est
toujours rejetée.

La couverture des types physical, door, stairs, tunnel, boundary et
special vérifie leur validation et la persistance du type et des conditions
d'accès lors d'un cycle sauvegarde/rechargement. Les états blocked, locked,
destroyed et event sont refusés avant mutation lorsqu'ils ne sont pas
autorisés. La bidirectionnalité reste fondée sur une sortie inverse explicitement
déclarée.
