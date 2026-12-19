# Contrôles visuels manuels de l’assemblage des cartes — T7, T8, T9

Ces contrôles complètent la PR #168 et l’issue #167. Ils s’effectuent dans le
Builder sur une copie jetable du projet. Les tests automatisés vérifient
notamment le magnétisme, le zoom, le panoramique, le défilement horizontal et le
redessin de la grille après redimensionnement, mais ils ne remplacent pas
l’observation visuelle : seul le testeur peut valider T7, T8 et T9.

## Préparation commune

1. Depuis la racine du dépôt, sur la branche `rpg/builder-map-grid-anchors`,
   relever le HEAD testé avec `git rev-parse HEAD`. Noter aussi le système, la
   version de Python, `tkinter.TkVersion` et la résolution de l’écran avec son
   échelle d’affichage.
2. Créer une copie jetable du projet éditable. Le dossier `.data/` est ignoré
   par Git. Ne pas enregistrer dans `projects/authored` ni dans `jeuxRPG/maps`.

   ```powershell
   $copie = Join-Path (Get-Location) '.data\builder-manual-check\projet'
   New-Item -ItemType Directory -Force $copie | Out-Null
   Copy-Item -Recurse -Force projects\authored\* $copie
   python -m jeuxRPG.multiplayer.controller $copie
   ```

   Utiliser l’interpréteur Python du projet qui dispose de Tkinter.
3. Dans **Cartes / zones**, sélectionner une carte puis cliquer **Éditer la
   carte**. Déplier **Cartes, monde et validation** puis cliquer **Assemblage
   des cartes**.
4. Si nécessaire, déplacer la vue avec les barres de défilement, le bouton
   central de la souris ou la molette pour cadrer un bloc lisible et sa grille.
   Dans une copie du catalogue `projects/authored`, on peut par exemple viser
   `cave_1` (`[0, -1000]`) ou `clearing` (`[-60, 64]`). L’étiquette d’un bloc
   affiche son nom, son identifiant et ses coordonnées mondiales `[x, y]`.
5. Conserver les captures dans `.data\builder-manual-check\captures\` avec des
   noms explicites, par exemple `t7-avant.png` et `t7-apres.png`. Relever aussi
   par écrit les coordonnées et tailles demandées pour chaque contrôle.

## T7 — Panoramique et défilement horizontal

1. Cadrer l’assemblage de façon à voir au moins un bloc, son étiquette de
   coordonnées et plusieurs lignes de grille. Relever l’identifiant et les
   coordonnées du bloc témoin, la position approximative des curseurs de
   défilement horizontal et vertical, ainsi que la taille de la fenêtre.
   Capturer l’état initial (`t7-avant.png`).
2. Déplacer le curseur de la barre de défilement horizontale vers la droite,
   puis vers la gauche, jusqu’aux deux extrémités de la barre.
3. Sur une zone vide du canevas, maintenir le bouton central de la souris et
   glisser vers la droite, puis vers la gauche ; refaire un glissement
   horizontal avec un décalage vertical pour vérifier les deux axes. Relâcher.
4. Pendant et après chaque déplacement, comparer la position des blocs, des
   liaisons et de la grille.
5. Zoomer à la molette, puis refaire un défilement horizontal et un panoramique
   au bouton central.

**Résultat attendu**

- Les blocs, leurs étiquettes, les liaisons et la grille se déplacent ensemble
  dans la fenêtre ; la grille reste alignée sur les cases et couvre toute la
  zone visible, sans bande vide ni décalage après le défilement ou le
  panoramique.
- La barre horizontale ne déplace que l’axe horizontal et suit le panoramique.
- Les coordonnées affichées des blocs ne changent pas : seul le viewport change.
  Le défilement horizontal et le panoramique ne déplacent aucune carte et ne
  modifient ni `world_origin` ni les autres données du projet.
- Après le zoom, le point du monde situé sous le pointeur reste le même.

**À noter**

- Coordonnées avant/après du bloc témoin (identiques attendues) et d’un bloc
  voisin ; position des barres de défilement avant/après.
- Captures : avant, après défilement horizontal à droite, après défilement
  horizontal à gauche ou au retour, après panoramique au bouton central. Ajouter
  une capture après zoom si un écart est observé.

## T8 — Glissement d’une carte avec conservation des coordonnées mondiales

1. Relever l’étiquette `[identifiant] [x, y]` du bloc témoin avant le
   déplacement, ainsi que les coordonnées d’un bloc voisin. Capturer l’état
   initial (`t8-avant.png`).
2. Cliquer sur le bloc (de préférence sur une zone vide du bloc, pas sur une
   liaison), maintenir le bouton gauche, déplacer la souris de quelques cases
   vers la droite et vers le bas, puis relâcher. Observer le déplacement du
   bloc et de son étiquette pendant le glissement.
3. Relire l’étiquette après le relâchement. Relever les coordonnées avant et
   après, puis calculer l’écart en cases. Vérifier que les coordonnées sont
   entières et que l’écart correspond au déplacement effectué.
4. Vérifier que le bloc voisin n’a pas bougé et que la grille reste alignée sur
   le bloc déplacé.
5. Déplacer la vue (barre de défilement ou bouton central) et zoomer : relire
   l’étiquette, qui doit conserver les mêmes coordonnées mondiales.
6. Dans la copie jetable, cliquer **Enregistrer**, fermer puis rouvrir
   l’assemblage (ou relire le JSON de la copie) pour vérifier que
   `world_origin` vaut les coordonnées relevées. Ne pas enregistrer dans les
   fichiers suivis du dépôt.
7. Facultatif : après un second glissement, cliquer **Annuler** pour vérifier le
   retour aux coordonnées précédentes.

**Résultat attendu**

- Un glissement décale uniquement le bloc choisi, d’un nombre entier de cases
  (magnétisme sur la grille), y compris après un zoom ou pour des coordonnées
  négatives ou éloignées.
- Après relâchement, l’étiquette affiche les nouvelles coordonnées mondiales
  entières ; elles restent identiques après panoramique, défilement et zoom.
- Après enregistrement dans la copie jetable, `world_origin` correspond aux
  coordonnées affichées. Les autres blocs, les liaisons et les téléportations ne
  sont pas déplacés par ce glissement.

**À noter**

- Identifiant du bloc, coordonnées avant `[x, y]`, coordonnées après `[x, y]`,
  écart constaté en cases, coordonnées du bloc voisin avant/après.
- Captures : avant, pendant le glissement si possible, après relâchement, après
  panoramique ou zoom, et après réouverture si la copie a été enregistrée.

## T9 — Redimensionnement de la fenêtre avec recalcul du viewport

1. Ouvrir l’assemblage dans une fenêtre non maximisée. Cadrer un bloc et sa
   grille, relever la taille de la fenêtre, les coordonnées du bloc témoin et
   l’étendue visible de la grille (première et dernière lignes visibles, ou
   simplement la zone couverte). Capturer l’état initial (`t9-avant.png`).
2. Réduire la largeur de la fenêtre en tirant un bord ou un coin, puis
   l’agrandir au-delà de sa taille initiale. Refaire de même pour la hauteur.
   Tester aussi la maximisation puis la restauration si elle est disponible.
3. Après chaque redimensionnement, observer la grille et les blocs, puis
   déplacer les barres de défilement horizontale et verticale et zoomer à la
   molette dans la nouvelle zone visible.
4. Relire les coordonnées du bloc témoin et comparer la taille de la fenêtre et
   l’étendue visible de la grille avant et après.

**Résultat attendu**

- La zone visible est recalculée après chaque redimensionnement : la grille est
  redessinée sur toute la nouvelle largeur et la nouvelle hauteur, sans bande
  vide, sans ligne coupée ni décalée par rapport aux blocs.
- Les barres de défilement s’adaptent à la nouvelle taille ; le défilement
  horizontal et vertical ainsi que le zoom continuent de suivre correctement le
  viewport.
- Les blocs restent à leurs coordonnées mondiales et à leur place relative dans
  la grille ; aucun `world_origin` n’est modifié par le redimensionnement.

**À noter**

- Dimensions de la fenêtre avant/après (par exemple `1150 × 760`, puis largeur
  réduite, puis agrandie), étendue visible de la grille avant/après,
  coordonnées du bloc témoin avant/après.
- Captures : avant, après réduction, après agrandissement, après
  maximisation/restauration, et après défilement ou zoom dans la fenêtre
  redimensionnée.

## Modèle de compte rendu pour l’issue #167

Copier le bloc ci-dessous dans l’issue #167 et le compléter après le contrôle
visuel. Ne cocher OK qu’après l’observation ; tant que le contrôle n’est pas
fait, les cases restent vides. Ne pas déclarer T7 à T9 validés sans captures et
sans relevés.

```markdown
## Contrôle visuel manuel — T7, T8, T9 (PR #168)

- Date :
- Testeur :
- HEAD testé :
- Environnement : Windows …, Python …, Tkinter …, résolution et échelle d’écran …
- Catalogue : copie jetable de `projects/authored` dans `.data/builder-manual-check/projet` (JSON suivis inchangés)

### T7 — Panoramique et défilement horizontal

- Résultat :
  - [ ] OK
  - [ ] KO
- Observation :
- Coordonnées du bloc témoin avant / après :
- Position des barres de défilement avant / après :
- Captures :

### T8 — Glissement d’une carte avec conservation des coordonnées mondiales

- Résultat :
  - [ ] OK
  - [ ] KO
- Observation :
- Bloc déplacé :
- Coordonnées avant : `[x, y]`
- Coordonnées après : `[x, y]`
- Écart constaté : … cases
- Coordonnées du bloc voisin avant / après :
- Captures :

### T9 — Redimensionnement de la fenêtre avec recalcul du viewport

- Résultat :
  - [ ] OK
  - [ ] KO
- Observation :
- Taille de la fenêtre avant / après :
- Coordonnées du bloc témoin avant / après :
- Étendue visible de la grille avant / après :
- Captures :

### Synthèse

- Contrôles OK :
- Contrôles KO :
- Suites à donner :
```
