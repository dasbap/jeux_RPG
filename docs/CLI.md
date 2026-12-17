# Jeu en ligne de commande (CLI)

Le dépôt contient deux expériences distinctes :

- **Le RPG web/multijoueur**, expérience principale du projet : interface navigateur, serveur Python, sauvegardes locales ou D1 selon le mode d'exécution.
- **Le jeu CLI**, moteur d'aventure Python historique utilisable dans un terminal : combats, exploration, inventaire, artisanat et simulation du monde. Il n'ouvre pas le client web et n'est pas le lanceur du serveur multijoueur.

## Lancer le jeu CLI

Depuis la racine du dépôt, après installation des dépendances :

```bash
python -m jeuxRPG.cli --interactive
```

Sous Windows PowerShell, la commande est identique :

```powershell
python -m jeuxRPG.cli --interactive
```

Le mode interactif affiche une invite `rpg>`. Saisir `quitter` pour terminer. La progression de l'aventure est sauvegardée dans `.data/adventure/player.json` par défaut.

Le point d'entrée historique `main.py` est partagé avec le serveur web :

- `python main.py` démarre le serveur HTTP local et affiche l'adresse `http://127.0.0.1:8080`.
- `python main.py --interactive` sélectionne le jeu CLI.
- Pour les autres options CLI, préférer `python -m jeuxRPG.cli`. Cette commande évite l'ambiguïté du répartiteur de `main.py`, qui ne reconnaît qu'un sous-ensemble des options CLI pour choisir le lanceur.

## Commandes interactives

| Commande | Fonction |
| --- | --- |
| `combat` | Lance une rencontre et affiche son résultat |
| `personnage` | Affiche les caractéristiques du personnage |
| `inventaire` | Affiche matériaux, objets et équipement |
| `recettes` | Liste les recettes et les ingrédients disponibles |
| `craft <recette>` | Fabrique un objet |
| `equiper <objet>` | Équipe un objet |
| `retirer <slot>` | Retire l'objet d'un emplacement |
| `carte` | Affiche la carte connue |
| `chemins` | Liste les chemins accessibles |
| `voyager <chemin>` | Voyage par un chemin |
| `auberge <jour|nuit>` | Se repose à l'auberge |
| `observer` | Observe la zone et sauvegarde l'état |
| `explorer <repere>` | Explore un repère |
| `recolter` | Récolte les ressources disponibles |
| `dormir <jour|nuit>` | Se repose au camp |
| `recruter <pnj>` | Recrute un travailleur |
| `camp <nom>` | Établit un camp portant ce nom |
| `fonder` | Améliore le village |
| `relier <zone>` | Relie une zone |
| `relais <chemin>` | Construit un relais sur un chemin |
| `halte <chemin>` | Voyage en s'arrêtant à un relais |
| `attendre <heures>` | Avance l'horloge du monde |
| `quitter` | Quitte le mode interactif |

Les noms de recettes, objets, chemins, repères, PNJ et zones doivent correspondre aux identifiants connus par le catalogue chargé.

## Modes non interactifs

### Aventure et combats automatiques

```bash
python -m jeuxRPG.cli --battles 10 --save .data/adventure/test.json
```

Exécute dix rencontres, avec sauvegarde dans le fichier indiqué. Sans `--battles`, le mode aventure automatique continue jusqu'à interruption.

### Simulation de tour

```bash
python -m jeuxRPG.cli --mode simulation --floors 5 --seed 42
```

Produit un rapport JSON de simulation de tour. `--floors` seul sélectionne également ce mode par défaut.

### Simulation du monde sans joueur

```bash
python -m jeuxRPG.cli --mode world --world-save .data/world/world.json --ticks 24
```

Avance le monde pendant le nombre d'heures indiqué par `--ticks`. Sans cette option, la simulation continue jusqu'à interruption. `--interval` règle la pause entre deux ticks en secondes (0,5 par défaut).

## Options principales

| Option | Rôle |
| --- | --- |
| `--class` | Classe initiale (défaut : `Knight`) |
| `--name` | Nom du personnage (défaut : `Héros`) |
| `--seed` | Graine aléatoire (défaut : `42`) |
| `--mode adventure` | Mode aventure |
| `--mode simulation` | Simulation de tour |
| `--mode world` | Simulation persistante du monde |
| `--floors` | Nombre d'étages pour la simulation |
| `--battles` | Nombre de combats automatiques |
| `--interactive` | Active l'invite de commandes |
| `--save` | Fichier de sauvegarde d'aventure (défaut : `.data/adventure/player.json`) |
| `--world-save` | Fichier d'état de la simulation du monde |
| `--ticks` | Nombre d'heures simulées en mode monde |
| `--interval` | Pause entre les ticks ou les combats, en secondes |
| `--resources` | Fichier ou dossier de ressources JSON |
| `--json` | Affiche les résultats des combats automatiques en JSON |
| `--no-auto-craft` | Désactive la fabrication automatique après les combats |

L'aide complète du parseur est disponible avec :

```bash
python -m jeuxRPG.cli --help
```

## Limites et séparation avec le RPG web

Le CLI utilise le moteur `jeuxRPG.adventure` et ses propres sauvegardes JSON. Il ne partage pas automatiquement les personnages, comptes, sessions, inventaires ou sauvegardes du RPG web/multijoueur. Le fichier `.data/adventure/player.json` est distinct de la base locale multijoueur `.data/multiplayer.sqlite3`.

Pour lancer l'expérience navigateur locale, utiliser `python main.py`, puis ouvrir `http://127.0.0.1:8080`. Pour comprendre les modes web, solo navigateur et serveur, consulter [l'architecture](ARCHITECTURE.md).
