# Rapport de validation documentaire — PR #158

Date du contrôle : 18 décembre 2026  
Révision de départ examinée : `868cfbf48d4dd3cbf1cd826d1228b2078a0d3454`  
HEAD courant de validation : `20bc8f3d68ec5120196dfda61ca9f7e5018601df`

## Résultats

| Contrôle | Résultat | Portée réelle |
| --- | --- | --- |
| Cibles locales des liens Markdown des README modifiés | Réussi | Les liens relatifs vers fichiers/répertoires ont été comparés à l'arbre Git du HEAD de départ ; aucune cible locale manquante détectée. |
| Entrées Python documentées | Vérification statique | Les modules et scripts déclarés dans `pyproject.toml` existent ; les points d'entrée Builder, éditeur de cartes, CLI et serveur ont été comparés au code. |
| Scripts Electron documentés | Vérification statique | Les scripts `start`, `test`, `build:win` et `build:linux` existent dans `desktop/package.json`. |
| Packaging Docker | Vérification statique | Les cibles, étapes Docker et destinations des artefacts ont été comparées à `build-distribution.cmd`, `scripts/build-docker.sh`, `deploy/build/Dockerfile` et `scripts/build_container.py`. |
| Docstrings | Revue ciblée | Les contrats des méthodes inspectées ont été comparés aux signatures et aux branches d'implémentation. Ce contrôle n'est pas un audit exhaustif de toutes les docstrings. |
| Test automatisé | Ajouté | `test/documentation/test_readme_links.py` vérifie les cibles locales des liens dans les README, en ignorant les blocs de code et les URL externes. |
| Cinq workflows CI | En cours sur le HEAD courant | Les cinq workflows doivent terminer sur `20bc8f3...` ; les résultats d'un SHA antérieur ne sont pas réutilisés. Le premier passage de lint a signalé un formatage Ruff, corrigé dans le commit courant. |

## Vérifications statiques détaillées

- Le README racine documente `python main.py` comme démarrage serveur par défaut ; le répartiteur `main.py` confirme ce comportement et ne bascule vers le CLI que pour les options explicitement reconnues.
- `pyproject.toml` déclare les commandes `jeux-rpg`, `jeux-rpg-controller` et `jeux-rpg-map-editor`. Les modules cibles correspondants sont présents.
- Les commandes Builder documentées correspondent aux modules `jeuxRPG.multiplayer.controller` et `jeuxRPG.multiplayer.map_editor`.
- Les commandes npm documentées correspondent aux scripts présents dans `desktop/package.json`.
- Les destinations d'export Windows, Linux et Android décrites dans le README sont cohérentes avec la table `ARTIFACTS` de `scripts/build_container.py`.
- Les liens locaux des README et guides Markdown modifiés ont été contrôlés contre l'arbre Git du SHA de départ ; aucune cible locale manquante n'a été relevée dans ce contrôle.

## Limites non levées

Les éléments suivants ne sont pas déclarés vérifiés :

- Les commandes de démarrage, d'installation et de packaging n'ont pas été exécutées dans un clone local de ce dépôt pendant cette intervention.
- Le lancement graphique Tkinter n'a pas été testé dans une session Windows interactive. La CI Windows ne remplace pas un essai manuel de l'interface.
- Les fragments d'ancre Markdown n'ont pas fait l'objet d'une validation exhaustive.
- Les liens externes n'ont pas été ouverts individuellement ni vérifiés en disponibilité HTTP.
- Les chemins de ressources et leur chargement à l'exécution n'ont pas fait l'objet d'un parcours exhaustif ; seules les références et destinations de packaging examinées ci-dessus ont été contrôlées.
- La comparaison exhaustive de chaque docstring aux valeurs de retour, exceptions, effets de bord et invariants reste à compléter.

## Décision

Le contrôle automatisé des liens relatifs dans les README est ajouté. Son résultat doit être confirmé par la CI du HEAD courant. Les validations manuelles d'exécution, d'interface graphique, d'ancres, de liens externes et de ressources restent ouvertes.

La PR doit rester en brouillon. Aucun merge ni déploiement n'est effectué.
