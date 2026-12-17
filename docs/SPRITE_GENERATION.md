# Génération IA de sprites 2D

La génération 2D est séparée de TRELLIS.2 et du pipeline Blender. Le module
`jeuxRPG.multiplayer.sprite_generation` définit un contrat de requête, un
adaptateur HTTP compatible avec l'API Images d'OpenAI et un convertisseur de
spritesheets vers le format déjà validé par `sprite_catalog`.

## Configuration

Définir explicitement les variables d'environnement avant d'utiliser un
fournisseur :

- `RPG_SPRITE_IMAGE_API_URL` : endpoint Images compatible (défaut :
  `https://api.openai.com/v1/images/generations`).
- `RPG_SPRITE_IMAGE_MODEL` : modèle image (défaut : `gpt-image-1`).
- `RPG_SPRITE_IMAGE_API_KEY` : clé API. Elle n'est jamais stockée dans le projet
  ni dans le catalogue d'assets.

Aucune génération n'est lancée à l'import d'un fichier ou à l'ouverture du
Builder. L'appel réseau n'a lieu qu'à l'appel explicite de
`OpenAICompatibleImageProvider.generate`. Les tests remplacent le transport
HTTP par une réponse simulée.

## Contrat et import

`SpriteGenerationRequest` borne le prompt, le type d'asset, le style, les
dimensions finales (8, 16, 24 ou 32 px), la grille, le nombre de frames et leur
durée. Le convertisseur exige une grille exacte, refuse les cellules vides,
découpe dans l'ordre gauche à droite puis haut en bas, redimensionne chaque
cellule et limite la palette au format actuel (15 couleurs plus transparence).
Le résultat est validé par le catalogue existant avant d'être retourné.

Cette première étape fournit le contrat et le cœur d'import. Le panneau de
génération, l'aperçu interactif et la validation utilisateur avant ajout au
catalogue restent à intégrer dans le Builder ; l'issue #151 reste donc ouverte.
