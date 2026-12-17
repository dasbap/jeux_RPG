# Génération IA de sprites 2D

La génération 2D est séparée de TRELLIS.2 et du pipeline Blender. Le module
`jeuxRPG.multiplayer.sprite_generation` définit un contrat de requête, un
adaptateur HTTP compatible avec les API Images OpenAI et un convertisseur de
spritesheets vers le format déjà validé par `sprite_catalog`.

## Configuration

Définir explicitement les variables d'environnement avant d'utiliser un
fournisseur :

- `RPG_SPRITE_IMAGE_API_URL` : endpoint Images compatible (défaut :
  `https://api.openai.com/v1/images/generations`).
- `RPG_SPRITE_IMAGE_EDIT_API_URL` : endpoint d'édition d'image compatible.
  Par défaut, le fournisseur remplace le suffixe `/generations` par
  `/edits` pour une requête avec référence.
- `RPG_SPRITE_IMAGE_MODEL` : modèle image (défaut : `gpt-image-1`).
- `RPG_SPRITE_IMAGE_API_KEY` : clé API. Elle n'est jamais stockée dans le projet
  ni dans le catalogue d'assets.

Aucune génération n'est lancée à l'import d'un fichier ou à l'ouverture du
Builder. Le panneau IA du Sprite Maker déclenche l'appel uniquement après clic
sur **Générer**. L'appel réseau s'exécute dans un thread de travail ; les
résultats sont récupérés par la boucle Tkinter pour ne pas bloquer l'éditeur.
L'action **Annuler** ferme le panneau et invalide le résultat, qui ne pourra pas
être inséré même si la réponse arrive ensuite. Le fournisseur HTTP peut toutefois
continuer son traitement distant jusqu'à sa réponse ou son délai d'attente ;
annuler côté Builder ne garantit pas l'arrêt ni la non-facturation du service.
Les tests remplacent le transport HTTP par une réponse simulée.

## Interface du Sprite Maker

Le bouton **Générer avec IA…** ouvre un panneau qui permet de choisir le prompt,
le type d'asset, le style, les dimensions finales, la grille, le nombre de
frames, leur durée et la transparence. Les paramètres sont validés avant tout
appel réseau.

Une image de référence PNG peut être sélectionnée. Le programme lit son contenu
localement, refuse les fichiers qui ne sont pas des PNG et limite la taille à
10 Mo. Seuls les octets de l'image sont transmis au endpoint d'édition
configuré ; le chemin local n'est jamais envoyé. Sans référence, le endpoint de
génération standard est utilisé.

Le résultat est affiché dans une fenêtre d'aperçu indépendante. Les frames
défilent selon la durée configurée et l'utilisateur peut **Rejeter** ou
**Valider et insérer au catalogue**. La validation exige une confirmation
explicite. Fermer ou rejeter l'aperçu ne modifie pas le catalogue.

Le panneau propose le remplacement du sprite sélectionné. L'identifiant de la
cible est capturé au lancement de la génération et n'est pas relu au retour
asynchrone : changer la sélection pendant l'attente ne redirige pas le résultat.
Le remplacement réutilise cet identifiant stable ; les associations de corps,
d'arme et de teinte restent donc attachées à cet identifiant. Le validateur du catalogue refuse un
remplacement qui rendrait incohérentes les dimensions d'un équipement associé.
Une nouvelle génération utilise un identifiant libre sans écraser un asset
existant.

## Contrat et import

`SpriteGenerationRequest` borne le prompt, le type d'asset, le style, les
dimensions finales (8, 16, 24 ou 32 px), la grille, le nombre de frames et leur
durée. Le convertisseur exige une grille exacte, refuse les cellules vides,
découpe dans l'ordre gauche à droite puis haut en bas, redimensionne chaque
cellule et limite la palette au format actuel (15 couleurs plus transparence).
Le résultat est validé par le catalogue existant avant d'être proposé à
l'utilisateur. Les assets générés conservent dans le catalogue les métadonnées
`asset_type`, `style`, `prompt` et `generator`. Ces métadonnées sont validées,
sauvegardées avec le projet et restent facultatives pour les anciens sprites.
L'export PNG d'un sprite généré embarque ces champs dans les métadonnées textuelles
PNG, avec le nombre de frames et leur durée. La réimportation les restaure dans
le catalogue ; sans Pillow, l'export PNG reste disponible mais sans métadonnées.

## Vérifications

Les tests couvrent les paramètres invalides, l'appel fournisseur simulé, le
transfert multipart d'une référence PNG, le refus d'une référence invalide, le
découpage des spritesheets, l'aperçu Tkinter sans mutation prématurée du
catalogue et le remplacement en conservant les associations. Les tests vérifient
également l'annulation avant envoi, l'invalidation d'une réponse arrivée dans la
file UI après annulation, la stabilité de la cible si la sélection change pendant
la génération, ainsi que la validation et la persistance des métadonnées. Aucun test
ne nécessite de clé API ni d'accès réseau réel.
