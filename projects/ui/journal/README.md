# Assets du journal

Habillage préparé à partir de la maquette Gemini approuvée dans la conversation.
Le fond a été nettoyé par une édition `imagegen` : suppression du contenu de
l’interface et reconstitution du papier, avec conservation du style du livre.
Les découpes ont ensuite été réalisées localement. Les onglets, cadres et
séparateurs sont des SVG natifs utilisant la palette et un échantillon du cuir.
Les icônes proviennent du client existant, sans nouveau pack externe.

**Ouvrir [preview.html](preview.html)** pour examiner l’assemblage et naviguer
entre les dix rubriques. Cette prévisualisation indépendante utilise du contenu
de démonstration ; elle n’accède à aucun compte, serveur ou fichier de sauvegarde.
Le fond et les composants décoratifs sont maintenant intégrés aux sources du
client dans `jeuxRPG/multiplayer/web/journal*`. Le jeu utilise ses données et ses
contrôles réels ; cet aperçu reste une démonstration indépendante. Voir
[l’intégration du journal](../../../docs/JOURNAL_INTERFACE.md). Aucun build
d’application n’a été effectué.

## Fichiers

| Asset | Dimensions | Usage |
| --- | --- | --- |
| `assets/journal-open.png` | 1604 × 906 | Fond complet nettoyé avec les pages et la reliure ; transparence réelle autour du livre |
| `assets/page-left.png`, `page-right.png` | 716 × 828 | Extraits des pages, sans extrémités d’anneaux ; coins détourés |
| `assets/binding.png` | 93 × 828 | Bande centrale détourée |
| `assets/ring.png` | 93 × 25 | Anneau individuel détouré, à conserver proche de sa taille native |
| `assets/paper-texture.png` | 256 × 256 | Échantillon opaque du papier |
| `assets/leather-texture.png` | 240 × 22 | Échantillon opaque du cuir ; ne constitue pas une texture de grande surface garantie sans raccord |
| `assets/bookmark-*.svg` | 220 × 84 | Même silhouette pour les marque-pages brun, bleu et actif |
| `assets/context-tab-*.svg` | 224 × 64 | Onglets supérieurs normal et actif, même géométrie |
| `assets/slot-*.svg` | 128 × 128 | Emplacement normal et sélectionné |
| `assets/button.svg` | 220 × 64 | Encadrement de bouton ; texte ajouté par le code |
| `assets/divider.svg` | 400 × 24 | Séparateur décoratif |
| `assets/icons.svg` | viewBox 24 × 24 | Bibliothèque de symboles issus de `app_world.js` ; utiliser ses identifiants, ce n’est pas une planche d’icônes aplatie |

Le [manifeste](manifest.json) conserve la provenance, les rectangles de découpe,
les dimensions, les sommes SHA-256 et les résultats des contrôles techniques.
Le master [source/journal-cleaned.png](source/journal-cleaned.png) est conservé
sans modification pour permettre une nouvelle préparation.

## Assemblage

- Choisir le fond complet **ou** un assemblage des pages et de la reliure.
  Le fond complet contient déjà les anneaux : ne pas superposer une seconde reliure.
- Placer tous les titres, descriptions, valeurs, filtres, icônes et contrôles en
  HTML/SVG. Ils ne sont pas incorporés dans les textures.
- Conserver les proportions du fond complet. Pour un journal de hauteur variable,
  utiliser les pages et des anneaux répétés à taille constante ; ne pas étirer
  verticalement la reliure avec ses anneaux.
- Utiliser les deux zones de contenu définies dans le manifeste ; le centre
  appartient à la reliure et doit rester libre de texte.
- Les filtres, sous-pages, recherche et pagination se trouvent au-dessus des deux
  pages. Leur contenu dépend du menu actif. Les marque-pages principaux restent
  latéraux et changent de bord selon la rubrique sélectionnée.
- Les marque-pages peuvent être retournés en miroir **sur leur décoration** ;
  conserver les libellés et icônes dans le bon sens.
- Les petits onglets et boutons de l’aperçu utilisent `border-image` pour préserver
  leurs coins lorsque les libellés changent de longueur.
- Les objets de quête et carnets restent hors capacité dans l’exemple. Les poids,
  capacités, tarifs et statistiques encore ouverts ne sont pas fixés par cette
  prévisualisation.

## Contrôles réalisés

- Sept PNG contrôlés, dont cinq avec alpha non opaque et pixels transparents.
- Dix SVG chargés par Chromium ; mêmes dimensions et contours entre les états
  normal/sélectionné des composants.
- Planche des découpes inspectée : correction des anneaux qui débordaient sur
  les pages et de l’excédent de cuir sous l’anneau individuel.
- Aperçu inspecté en 1440 × 960, 1920 × 1080 et 844 × 390 ; aucune erreur de page
  ni débordement horizontal du document dans ces formats.
- Dix rubriques parcourues ; filtres contextuels, recherche, séparation des objets
  de quête, lien vers Équipement, retour, fermeture et réouverture vérifiés.
- Les captures et rapports locaux sont dans `.data/journal-preview/` et
  `.data/journal-assets-sheet-final.png`. Les résultats portables sont dans `checks/`.

Sur un écran de moins de 600 px de large, l’aperçu conserve les deux pages avec
défilement horizontal. Il ne prétend pas résoudre l’intégration responsive du
client final ; le jeu mobile existant se joue en paysage. La pagination est
présente dans l’habillage et désactivée lorsque la démonstration n’a qu’une page.

## Repréparation locale

Depuis la racine, avec Python et Pillow déjà installés :

```powershell
.\.venv-reprise\Scripts\python.exe -X utf8 projects/ui/journal/prepare_assets.py
```

Cette commande ne modifie ni les catalogues Builder, ni le client installé, ni
les sauvegardes. Elle réécrit les assets de ce dossier et remet leur état technique
à non vérifié : relancer les contrôles après toute modification du master.

La provenance est enregistrée pour les futurs usages. Aucune licence CC0 ni
autorisation provenant d’un tiers n’est attribuée artificiellement à ces images.
