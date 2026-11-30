# Vérification des animations et projectiles côté client

## Corrections du 26 novembre 2026

Les constats ci-dessous décrivent l'audit initial, avant correction.
Le client suit désormais la position affichée de la cible pendant le vol des
flèches et orbes. Les flèches ont une hampe, une pointe et un empennage orientés
selon leur déplacement, avec un léger arc. La durée dépend de la distance et
la traînée conserve un court historique du trajet. L'impact reste au point
d'arrivée, même si la cible continue à se déplacer. Si elle disparaît avant
l'arrivée, le projectile rejoint sa dernière position connue.

Les effets de soin, résurrection, renforcement et affaiblissement suivent leur
bénéficiaire ; l'invocation conserve son point au sol. La mêlée suit son
attaquant et s'oriente vers la cible. Les longues incantations actives ne sont
plus écartées après 2,5 secondes de retard. Aucun changement des dégâts ou de
la résolution du combat : ce guidage concerne seulement l'animation client.

Validation locale : 13 tests de régression ajoutés par TDD, 48 tests JavaScript
et 33 tests Python réussis. Le scénario `test/e2e/browser/verify_projectile_browser.cjs`
vérifie le rendu WebGL réel dans Chromium, avec une cible mobile, les deux
types de projectiles, cinq effets de soutien et une interruption d'incantation.
Il utilise des événements contrôlés sans réseau, pas une partie multijoueur
complète. Captures et rapport : `.data/projectiles-realistes/`.

## Audit initial (avant correction)

Date : 26 novembre 2026. Vérification du rendu effectivement utilisé dans
`jeuxRPG/multiplayer/web/scene_3d.js`, sans changement des règles ou des effets.
Les clips GLB/Blender créés séparément ne sont pas encore importés par ce rendu.

## Résultat principal

**Les projectiles ne suivent pas une cible qui se déplace.**

`CombatEffects.draw()` interpole entre `event.source` et `event.destination`.
Ces positions sont celles copiées par le moteur quand il publie l'événement.
L'identifiant `event.target` n'est pas utilisé pour chercher la position courante
ou interpolée de la cible pendant le vol. L'impact utilise également la
destination initiale.

Reproduction avec le code client réel : cible de `[4,0]` vers `[4,2]` pendant le
vol. À temps d'animation identique, la géométrie de la flèche et de l'orbe reste
strictement identique à celle du scénario sans déplacement. Leur impact demeure
centré en `[4,0]`, à deux cases de la cible.

Une capture WebGL distincte montre aussi le cas `[6,3]` vers `[6,5]` :
`.data/projectile-arrow-impact.png`. Le cercle rouge indique la destination
initiale ; la cible apparaît deux cases plus loin.

## Inventaire des effets

| Effet | Comportement constaté |
| --- | --- |
| Mêlée | Pose du bras/arme et arc lumineux ; l'arc utilise les positions au moment du coup. |
| Flèche | Vol linéaire et traînée vers la destination initiale ; aucun suivi de la cible mobile. |
| Orbe magique | Même trajectoire figée et même point d'impact que la flèche. |
| Incantation | L'aura utilise la position affichée du lanceur et disparaît si son état d'incantation est interrompu. |
| Soin / résurrection | Anneau et croix montantes à la destination initiale ; ne suivent pas le déplacement du bénéficiaire. |
| Renforcement | Anneau et flèches ascendantes à la position initiale. |
| Affaiblissement | Particules à la position initiale, sans attache dynamique à la cible. |
| Invocation | Cercle et portail au point publié par le moteur ; un effet placé au sol peut conserver ce comportement intentionnellement. |

Le vol dure environ **0,4225 seconde**, puis l'impact environ **0,2275 seconde**,
pour un effet de 0,65 seconde, quelle que soit la distance. Le déplacement du
lanceur après émission ne change pas le point de départ du projectile.

Autres limites reproduites ou établies par le rendu :

- La forme allongée de la flèche reste orientée sur l'axe Z du monde ; elle
  n'est pas tournée selon la direction du vol.
- Une incantation de six secondes reçue après trois secondes réelles n'est pas
  affichée, même si le lanceur incante encore : `ingest()` ignore globalement
  les événements âgés de plus de 2,5 secondes avant d'examiner leur durée.
- Les événements expirés sont supprimés, les événements déjà reçus ne sont pas
  rejoués et un changement de carte/rencontre réinitialise la file.

## Décisions du moteur

Le moteur a déjà validé l'action et son résultat avant d'émettre ces effets.
L'animation de projectile ne détermine ni collision ni dégâts. Un futur suivi
visuel devra utiliser uniquement les positions déjà connues du client, sans
changer portée, dégâts ou droits d'action côté moteur.

Si un suivi est souhaité pour les attaques ciblées, le client peut rechercher
la cible par identifiant et utiliser `display` pendant le vol, avec la dernière
position connue en repli. Le point de l'explosion doit être figé à l'arrivée
pour éviter qu'elle glisse ensuite derrière une cible en mouvement. Les effets
explicitement placés au sol doivent être distingués des effets attachés à un
personnage. Cette vérification ne modifie pas ce choix de fonctionnement.

## Vérifications exécutées

- 35 tests JavaScript réussis : effets, déduplication, fin d'effet, changement
  de rencontre, contrôles et déplacements.
- 4 tests Python de `test/assets/test_combat_visuals.py` réussis : action autorisée,
  préparation/résolution, interruption, file bornée et visibilité.
- Scénarios numériques avec déplacement de cible pour flèches, magie, soin,
  résurrection, renforcement, affaiblissement et invocation.
- Huit rendus ciblés dans Chromium/WebGL avec les vrais scripts du client,
  sans accès réseau et sans erreur JavaScript. Captures sous
  `.data/projectile-*.png` et relevé `.data/animation-tracking-report.json`.
- Le scénario complet `test/e2e/browser/verify_living_world_browser.py --3d` a validé la
  réponse visuelle au déplacement, le WebGL réel et la caméra fixe, puis a
  expiré en attendant une requête `strike` après le raccourci Espace. Sa partie
  attaque/incantation intégrée n'est donc pas validée par cette exécution.

Aucun fichier du moteur ni du client n'a été modifié pendant cette vérification.
