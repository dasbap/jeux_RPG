# Cycle jour/nuit et visibilité

Le monde utilise l'horloge existante du moteur, commune aux joueurs d'une même
base et persistée en solo. Une journée complète dure **1 200 secondes réelles**
(20 minutes). Un monde neuf commence à midi. Changer de carte ou recharger la
sauvegarde ne remet pas le cycle à zéro ; l'heure se recalcule depuis cette
horloge, y compris après une période hors ligne.

| Heure fictive | Ambiance |
| --- | --- |
| 05:00–07:00 | Aube progressive |
| 07:00–18:00 | Jour |
| 18:00–20:00 | Crépuscule progressif |
| 20:00–05:00 | Nuit |

Le rayon habituel de 12 cases passe à **5 cases la nuit**. Le rayon change
progressivement pendant les transitions. Les souterrains conservent leur
éclairage local et un rayon de six cases, indépendamment de l'heure extérieure.
Les alliés vivants et les invocations de propriétaires vivants conservent leur
vision partagée, avec les mêmes réductions de portée.

Les lumières peuvent révéler une cible au-delà de ce rayon nocturne, jusqu’à la
portée diurne habituelle, si la cible est éclairée et si aucun obstacle ne coupe
la vue depuis l’observateur ni depuis la lumière. Le premier obstacle rencontré
reste visible comme décor : maisons, murs et rochers ne disparaissent pas avec
les ennemis cachés derrière eux.

Les maisons faites de plusieurs tuiles de toit s’affichent comme un bâtiment
entier dès qu’un morceau du toit ou un mur adjacent devient visible. Le masque
visuel conserve leur silhouette complète au lieu de couper la façade. Cette
extension reste graphique : les cellules de visibilité autoritaires, les clics
sur les entités et la validation des attaques ne révèlent pas les occupants
cachés derrière le bâtiment.

## Torches et patrouilles

Les rues de Rosée et de Brume et le camp gobelin possèdent 39 torches fixes.
Les gardes commencent leur tournée d’allumage au crépuscule et leur tournée
d’extinction à l’aube. Ils doivent atteindre chaque torche ; les combats et
les blessures gardent la priorité. Les flammes et les halos sont animés en 3D,
avec un rendu SVG de secours. En plein jour, aucune torche n’émet de lumière.

L’état des torches est sauvegardé avec la carte et partagé avec la patrouille
persistante quand celle-ci est attachée. Les anciens mondes commencent avec
des torches éteintes. Le Builder propose le décor « Torche » et le réglage
booléen `torch_bearer` des espèces. Les gardes, éclaireurs et archers gobelins
livrés l’utilisent : leur lumière suit leur déplacement, leur détection est
supérieure à celle d’une nuit sans torche, et reste inférieure à celle du jour.
Leur torche occupe la main libre ; un bouclier est rangé pendant son port.

Vérifications sans build : `python test/checks/verify_torches.py`,
`node test/e2e/browser/verify_torches_browser.cjs` et
`node test/e2e/node/verify_torches_pyodide.cjs`. Captures : `.data/torches/`.

Le moteur utilise ce rayon pour révéler le terrain et filtrer les ennemis,
leurs intentions, les événements de combat et les corps accessibles au ciblage.
Les obstacles continuent de bloquer la ligne de vue. Une attaque, compétence
offensive ou commande d'attaque d'invocation doit viser une cible visible ;
connaître son identifiant ne permet pas de contourner ce contrôle.
Une tentative refusée ne consomme ni énergie ni nouveau délai de compétence.

Le client retire les cibles disparues de la liste et de la sélection. En WebGL,
un masque issu des cellules visibles assombrit les zones hors de vue ; les
acteurs masqués ne sont ni dessinés ni sélectionnables au clic. Le rendu SVG
de secours applique aussi la visibilité et une ambiance nocturne. L'heure et
la phase apparaissent dans le HUD. La minicarte conserve les découvertes passées,
mais les ennemis non visibles n'y apparaissent pas.

## Réglages du Builder

Dans **Monde → Paramètres du monde** :

- `day_cycle_real_seconds` : durée complète en secondes réelles ; 1 200 par
  défaut dans le projet livré. Zéro désactive le cycle ; sinon 60 à 86 400.
- `night_vision_factor` : fraction du rayon diurne, entre 0,1 et 1 ; valeur
  livrée 0,42. Le résultat est arrondi à une case entière, avec un minimum de 1.

Ces deux champs sont facultatifs pour les anciens catalogues : leur absence
préserve la visibilité historique et désactive le cycle. Les anciennes
sauvegardes utilisent directement les réglages du catalogue courant.
Le moteur convertit une seule fois son temps accéléré en secondes réelles
pour calculer le cycle ; les délais de combat conservent leurs unités.

## Vérification

```powershell
python -m pytest -q test/world/test_day_night.py test/combat/test_tactics.py
python test/checks/verify_day_night.py --output .data/day-night-fixtures.json
node test/e2e/browser/verify_day_night_browser.cjs .data/day-night-fixtures.json
node test/e2e/browser/verify_desktop_day_night.cjs
```

La suite générale passe : **2 294 tests Python réussis**, huit ignorés, un
désélectionné. Le test graphique `tk_editor` reste exclu pour son plantage connu
dans `PhotoImage.write` sous ce Python Windows. Les tests ciblés vérifient le
cycle, la reprise, les limites du Builder, les murs, la vision partagée et les
refus d'attaque ou de compétence sans consommation. Les 35 tests JavaScript du
rendu, des modèles et des raccourcis passent également.

Le navigateur mesure une image nocturne plus sombre, vérifie la disparition
des ennemis et de leur sélection, la sélection d'une cible proche et le rendu
SVG de secours. Aperçus : `.data/day-night-preview/index.html`.

Le test Windows utilise un profil isolé et le vrai moteur Pyodide hors ligne :
vision 12/5, requête directe contre une cible cachée refusée, cible proche
acceptée et nuit conservée après fermeture puis redémarrage.
Le portable `dist/client/Jeux-RPG.exe` passe aussi la migration hors ligne et
la fermeture/reprise d'une copie du profil existant : ses trois personnages,
leurs niveaux, inventaires et pièces d'or sont conservés. Les contrôles
supplémentaires de navigation, d'atlas et du journal passent également.
