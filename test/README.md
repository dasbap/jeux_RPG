# Tests et vérifications

Tout ce qui vérifie le jeu vit ici. `scripts/` ne garde que les outils (création de contenu, build, déploiement).

## Organisation

| Dossier | Contenu | Lancement |
| --- | --- | --- |
| `combat/` | combat, tactique, compétences, créatures, équilibrage | `pytest` |
| `world/` | cartes, zones, trajets, monde vivant, jour/nuit, diligences | `pytest` |
| `economy/` | banques, monnaie, équipement, artisanat, charge portée | `pytest` |
| `story/` | quêtes, récit, journal, bestiaire, tutoriel, progression | `pytest` |
| `builder/` | éditeur de monde, contenu écrit, catalogues | `pytest` |
| `server/` | contrôleur, temps réel, comptes, sécurité, concurrence | `pytest` |
| `persistence/` | sauvegardes, migrations, D1, sauvegarde en ligne, solo navigateur | `pytest` |
| `deploy/` | conteneur, distribution Windows, Vercel, Oracle, santé du déploiement | `pytest` |
| `assets/` | modèles Blender, sprites, musique, aperçus de cartes | `pytest` |
| `support/` | aides partagées entre tests (`world_checks.py`) | importé par les tests |
| `fixtures/` | monde de référence et données de test | lu par les tests |
| `performance/`, `load/` | budgets de performance et scénarios de charge | voir ci-dessous |
| `checks/` | vérifications Python en ligne de commande (`verify_*`, `audit_*`) | `python test/checks/<nom>.py` |
| `e2e/ui/` | vérifications d'interface sous jsdom | `node test/e2e/ui/<nom>.cjs` |
| `e2e/browser/` | vérifications Playwright/Chromium et leurs lanceurs Python | `python test/e2e/browser/<nom>.py` |
| `e2e/node/` | vérifications Node sans navigateur (audio, 3D, transport, Worker D1) | `node test/e2e/node/<nom>.cjs` |
| `e2e/support/` | modules partagés par les vérifications Node | importés par elles |

Un dossier de domaine ne contient que des fichiers `test_*.py`. Les noms de fichiers de test restent uniques dans tout `test/` :
`conftest.py` ajoute chaque dossier au chemin d'import, ce qui permet de continuer à écrire `from test_controller import ...`.

## Lancer

```bash
python -m pytest                      # toute la suite Python
python -m pytest test/combat          # un domaine
python -m pytest test/world/test_fields.py::test_nom
```

Les vérifications d'interface ont besoin des dépendances Node installées comme dans la CI :

```bash
npm install --prefix .ui-test jsdom@26.1.0 playwright@1.56.1 axe-core@4.10.3
export NODE_PATH="$PWD/.ui-test/node_modules"        # PowerShell : $env:NODE_PATH = "$PWD\.ui-test\node_modules"
python test/checks/verify_http_ui.py                   # pilote HTTP : lance le serveur puis les scripts e2e
RPG_VERIFY_HUD_LAYOUT=1 python test/checks/verify_http_ui.py   # ajoute l'étape Playwright (Chromium requis)
node --test test/e2e/ui/verify_atlas.cjs test/e2e/ui/verify_navigation.cjs
```

Les scripts `.cjs` ne se lancent jamais avec `python`, et plusieurs ont besoin du serveur ou de fixtures : passer par le pilote ou par la commande de la CI correspondante dans `.github/workflows/`.

## Règles pour ajouter un test

- Un test pytest va dans le dossier de son domaine, pas à la racine de `test/`.
- Un script `verify_*`/`audit_*` est un test : il va dans `checks/` (Python) ou `e2e/` (Node/navigateur), jamais dans `scripts/`.
- Une vérification Python importée par du code hors `test/` (par exemple `scripts/verify_backup.py`) reste dans `scripts/`.
- Les chemins vers la racine du dépôt se calculent depuis `__file__` / `__dirname` en tenant compte de la profondeur du dossier.
