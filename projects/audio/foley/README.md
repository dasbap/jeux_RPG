# Bruitages recomposés

Ces effets remplacent les anciennes rampes de fréquence électroniques. Les
recettes combinent des prises CC0 découpées, filtrées, transposées, inversées
ou décalées. Les sons d'eau, les résonances de pierre et les frottements d'ailes
complètent les prises par des textures originales déterministes.

## Sources

| Prises | Auteur | Source et licence annoncée |
| --- | --- | --- |
| Lames, frottements, bois, pas | Kenney Vleugels | [RPG Audio](https://kenney.nl/assets/rpg-audio), CC0 |
| Métal, pierre, cloche et impacts | Kenney Vleugels | [Impact Sounds](https://kenney.nl/assets/impact-sounds), CC0 |
| Cri de loup fantastique | CaveboyTup | [Wolf Monster Sound](https://opengameart.org/content/wolf-monster-sound), CC0 ; l'auteur décrit une transformation d'un souffle de cheval |
| Cor | Eldritch Grim | [War Horns](https://opengameart.org/content/war-horns), CC0 |
| Sanglier | fvcalderan | [Boar](https://opengameart.org/content/boar-0), CC0 ; voix humaine transformée par l'auteur |
| Rat | Iwan « qubodup » Gabovitch | [Squeaky Rat](https://opengameart.org/content/squeaky-rat), CC0 ; sources d'origine créditées sur la page |
| Oiseaux | isaiah658 | [Ambient Bird Sounds](https://opengameart.org/content/ambient-bird-sounds), CC0 |

Les WAV présents sont des extraits mono à 22 050 Hz des fichiers amont. Le
manifeste `sources.json` conserve les pages, auteurs, licences, empreintes amont,
positions d'extraction et empreintes des extraits. Les licences des packs Kenney
sont également conservées. Les pages ont été vérifiées le 27 novembre 2026.

Les grognements du loup restent réservés au loup. Les golems n'utilisent aucune
voix animale. Les reptiles fantastiques combinent une voix de sanglier fortement
ralentie et des frottements ; il ne s'agit pas d'un enregistrement zoologique.
L'incantation et la magie sont des créations composites de souffle, frottement
et cloche, sans paroles ni extrait de musique tiers. Le cor est un court extrait
retravaillé de la prise CC0, avec des fondus.

## Recomposer sans construire le jeu

```powershell
.venv-reprise/Scripts/python.exe -m pip install --target .data/audio-tools numpy soundfile
.venv-reprise/Scripts/python.exe -m scripts.compose_foley
.venv-reprise/Scripts/python.exe -m pytest -q test/assets/test_foley_pack.py
node --test test/e2e/node/verify_audio.cjs
node test/e2e/browser/preview_entity_audio.cjs
```

`recipes.json` définit les superpositions. Le compositeur vérifie les sources,
écrit les WAV dans `.data/foley-composed/` et intègre les PCM dans `audio.js`.
Le client décode ces PCM en mémoire, réutilise les buffers et les fait passer
par le bus Effets avec une variation de vitesse de ±3 %. Il ne télécharge aucun
son pendant la partie et ne dépend pas des outils de composition.

L'aperçu Web Audio fidèle au jeu est `.data/entity-audio/index.html`. Les niveaux,
fondus et correspondances sont contrôlés automatiquement ; le caractère naturel
des timbres doit aussi être jugé à l'écoute sur le poste joueur.
