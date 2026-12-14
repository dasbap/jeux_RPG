# Bibliothèque audio / Foley

Cette bibliothèque regroupe les prises originales, les bruitages Kaino SFX et les recettes recomposées du jeu.

## Organisation

```text
foley/
├── recordings/
│   ├── kaino/
│   │   ├── ambience/
│   │   ├── combat/
│   │   ├── creatures/
│   │   ├── interface/
│   │   ├── interactions/
│   │   ├── magic/
│   │   └── movement/
│   ├── kenney/
│   │   ├── impacts/
│   │   └── rpg/
│   └── opengameart/
│       ├── creatures/
│       ├── fantasy/
│       └── nature/
├── recipes.json
├── sources.json
├── catalog.json
└── README.md
```

- `recordings/` contient les fichiers audio, classés par provenance et usage.
- `sources.json` est le registre de provenance et d'intégrité utilisé par le compositeur.
- `catalog.json` est l'index lisible par les outils : catégories, tags, chemins et licences.
- `recipes.json` définit les effets recomposés utilisés par le jeu.

## Ajouter un son

1. Place le fichier dans le sous-dossier correspondant à sa provenance et à son usage.
2. Ajoute une entrée dans `sources.json` avec un identifiant stable, un chemin relatif, l'auteur, la page source, la licence et une empreinte.
3. Ajoute son entrée dans `catalog.json` (catégorie et tags).
4. Utilise son identifiant dans une recette de `recipes.json`.

Les chemins sont relatifs à ce dossier. Les identifiants de source ne dépendent pas du nom de fichier : tu peux renommer ou déplacer un WAV en ne mettant à jour que son champ `file`. L'empreinte embarquée dans `audio.js` décrit la dernière composition publiée ; ajouter un son au catalogue sans l'utiliser dans une recette ne nécessite pas de reconstruire les PCM.

## Écrire une recette

Chaque clé de premier niveau de `recipes.json` est un effet. Une recette est une liste de couches. Une couche peut être simplement une chaîne d'identifiant :

```json
{
  "custom_impact": [
    "kaino_sword_hit_1",
    {
      "source": "impactMetal_light_000",
      "gain": 0.25,
      "offset": 0.04
    }
  ]
}
```

Les paramètres de couche sont facultatifs. Valeurs par défaut : `gain=1`, `speed=1`, `offset=0`, `low=30`, `high=10000`, `reverse=false`, `start=0`, `seconds=null`.

Les effets peuvent être ajoutés librement : le compositeur et les tests parcourent les recettes présentes, sans liste fixe de 47 noms.

## Provenance et licences

Les sources Kenney et OpenGameArt conservent leurs auteurs, pages et licences dans `sources.json`. Les fichiers Kaino SFX sont enregistrés avec leur provenance CC0 et leur identifiant Git blob pour vérifier l'intégrité sans recalculer une empreinte manuelle. Ne pas supprimer les informations de provenance.

## Recomposer et vérifier

```powershell
.venv-reprise/Scripts/python.exe -m pip install --target .data/audio-tools numpy soundfile
.venv-reprise/Scripts/python.exe -m scripts.compose_foley
.venv-reprise/Scripts/python.exe -m pytest -q test/assets/test_foley_pack.py
node --test test/e2e/node/verify_audio.cjs
node test/e2e/browser/preview_entity_audio.cjs
```

Le compositeur vérifie les licences et les empreintes, génère les WAV dans `.data/foley-composed/` et met à jour les PCM intégrés dans `audio.js`. Les dépendances de composition ne sont pas nécessaires au client.
