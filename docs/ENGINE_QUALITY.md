# Qualité du moteur

Le moteur Python et ses stubs, dans `jeuxRPG`, suivent une configuration commune dans `pyproject.toml`. Les commandes locales et la CI utilisent Ruff 0.16.10, avec Python 3.11 comme version minimale.

## Règles contrôlées

- Formatage Ruff sur tout le moteur : indentation de quatre espaces, guillemets doubles et découpage uniforme des expressions.
- Imports triés, imports inutilisés supprimés, exports conservés explicitement lorsqu’ils font partie de l’API utilisée.
- Annotations modernes avec les collections natives et les unions `|` ; références anticipées conservées sous forme de chaînes lorsque nécessaire.
- Aucun diagnostic de lint accepté, aucune exception par fichier et aucun `noqa` dans le moteur.
- Complexité cyclomatique maximale de 20 pour chaque fonction, sans budget spécial pour les anciennes fonctions.
- Paramètres mutables interdits ; variables de boucle capturées explicitement et associations de collections vérifiées avec `zip(strict=True)` ou `pairwise` selon leur sens.
- Couverture minimale conservée : 77 % des lignes et 70 % des branches.
- Duplication AST plafonnée à 22 groupes et 24 occurrences supplémentaires, contre 43 et 48 auparavant.

## Réorganisation

Les validations de cartes, classes, objectifs et ressources ont des fonctions distinctes par responsabilité. Le contrôleur sépare les opérations d’édition et de renommage. Les commandes sociales et de session, les actions du combat et la CLI possèdent des traitements spécialisés. Le transport distingue l’origine, l’authentification, l’abonnement WebSocket, les réponses statiques et le traitement des commandes.

Le repos du personnage, le limiteur réseau local, les champs décimaux du contrôleur, les références des groupes de chat et le traitement des ennemis vaincus par les invocations partagent désormais leurs implémentations.

L’initialisation du personnage ne masque plus une erreur du sous-système de navigation. Les tests contrôlent cette propagation, les commandes interactives, les décimaux, les sauvegardes, les autorisations, les combats et les pannes de transport.

Les vues des personnages et du bestiaire ont des fonctions dédiées dans
`tutorial.py` et `world.py`. Leur extraction conserve les contrats des réponses
et la séparation entre données visibles et état autoritaire.

Le lint et le formatage couvrent aussi tous les scripts Python et tests, sans
diagnostic accepté. La CI contrôle `jeuxRPG scripts test` pour empêcher le
retour de la dette de ces répertoires.

## Réduction des dégâts

Les compétences appliquent les faiblesses (×1,8) et résistances (×0,6) du type
de dégâts. Les représentations objet et dictionnaire donnent le même résultat.
Les protections temporaires appliquent ensuite leurs réductions fixes et leurs
coefficients multiplicatifs ; l'Endurance actuelle, buffs et équipement inclus,
réduit enfin les dégâts avec la courbe historique, plafonnée à 90 %.
L'invulnérabilité empêche la perte de PV. Force, Intelligence et Sagesse servent
aux compétences offensives ou de soutien et ne constituent pas une seconde
défense implicite. Les règles d'arrondi restent inchangées.

Les tests `test_damage_reductions.py` vérifient la cohérence de la prévisualisation
avec les PV effectivement perdus, le cumul des protections, l'expiration des
buffs d'Endurance et l'absence de soin produit par une réduction excessive.

## Vérification

```bash
python -m ruff check jeuxRPG scripts test
python -m ruff format --check jeuxRPG scripts test
python -m compileall -q jeuxRPG main.py app.py scripts
python -m pytest -q --cov=jeuxRPG --cov-branch --cov-report=json:coverage.json
python scripts/quality_budget.py --coverage coverage.json
```

La CI complète ajoute trois versions de Python, Redis réel, les éditeurs graphiques sous Windows, les parcours web, l’installation du package et les mesures de performance.

## Interprétation des mesures

Le nettoyage supprime les 457 diagnostics historiques et les 152 anomalies de tri des imports mesurés au départ. Les 31 diagnostics de complexité supérieure à 20 disparaissent également.

Le détecteur de duplication compare des fenêtres de trois instructions identiques, d’au moins vingt nœuds AST. Les fenêtres peuvent se chevaucher et concerner des initialisations ou des structures de données similaires : il ne démontre pas que chaque ressemblance doit devenir une abstraction commune.

Ces contrôles rendent les exigences de qualité vérifiables et empêchent les régressions mesurées. Ils ne constituent pas une preuve d’absence universelle de bugs ou de dette technique. La couverture reste partielle ; les essais Windows et web sont automatisés, et une recette humaine peut toujours révéler un problème absent des scénarios actuels.


## Hooks Git pre-commit

Installer les outils de développement puis activer le hook dans le dépôt :

```bash
python -m pip install -e ".[dev]"
pre-commit install
```

À chaque commit, le hook exécute `ruff check` puis `ruff format --check` sur les fichiers concernés. Une erreur de lint ou de formatage bloque le commit ; les hooks ne corrigent pas silencieusement les fichiers.

Pour contrôler tout le dépôt manuellement :

```bash
pre-commit run --all-files
```

Pour vérifier un fichier avant de le committer :

```bash
pre-commit run --files chemin/du/fichier.py
```

La version de Ruff est fixée à 0.16.10 dans `pyproject.toml` et dans `.pre-commit-config.yaml`. La CI exécute le même ensemble de hooks sur tous les fichiers.


## Budget de performance de l’aventure persistée

Le scénario `test_persistent_adventure_budget` exécute 100 combats successifs avec `Adventure.encounter(auto_craft=True)`, puis recharge la sauvegarde et vérifie l’égalité de l’état public et de l’inventaire. Le budget est strictement inférieur à 10 secondes et la sauvegarde doit rester inférieure à 1 Mio. Ce test ne doit pas être rendu permissif en diminuant le nombre de combats, en ignorant le test ou en augmentant le seuil.

Commande ciblée :

```bash
python -m pytest -q -m performance test/performance/test_engine_performance.py::test_persistent_adventure_budget
```

Le test enregistre le nombre total de rounds, les durées cumulées de combat/craft, d’auto-craft et de sauvegarde, ainsi que les latences p50, p95 et p99 de chacune de ces opérations sur les 100 combats. Les percentiles utilisent le rang le plus proche (nearest-rank) sur les échantillons triés. Ces mesures distinguent le coût du combat de celui de la fabrication et de la persistance sans modifier les règles du scénario. Le smoke test HTTP expose également p50/p95/p99 pour les réponses client, le traitement serveur et les déplacements ; la cible CI reste strictement inférieure à 500 ms au p95.

**Diagnostic du workflow de la PR #130 au 17 décembre 2026 :** le run `50060596673` sur le commit `3dfa3629c4bf57acf76048b39545d44969b26632` ne contient pas d'échec du budget des 100 combats persistés. Il passe le benchmark Python natif et échoue plus tard dans `test/checks/verify_load.py`, avec un p95 client de 550,51 ms pour une cible stricte inférieure à 500 ms. Le p95 du traitement serveur est de 543,54 ms et celui des déplacements de 565,39 ms ; aucune requête n'échoue et le serveur reste actif. La mesure de 112,895 secondes précédemment associée à ce run n'est pas vérifiée et a été retirée du diagnostic. Le suivi du smoke test est documenté dans l'[issue #160](https://github.com/dasbap/jeux_RPG/issues/160).

**Mesure instrumentée du commit `8f7c380f941084738d09a95e898d8612632a9908` — workflow Performance du moteur, exécution `50068516176` :** 100 combats en 0,401 s, 224 rounds, dont 0,199 s dans `_encounter` (auto-craft inclus), 0,124 s cumulés dans `auto_craft` et 0,102 s dans `save`. La durée totale est sous le budget strict de 10 s. La mesure instrumentée ne reproduit donc pas l’incident de 112,895 s observé sur le workflow de #130 ; le nouveau passage de ce workflow est nécessaire pour déterminer si cet écart provenait d’une surcharge ponctuelle du runner. Les durées de sous-opérations se recouvrent et ne doivent pas être additionnées.


**Rapport du workflow Performance de la PR #161 — 17 décembre 2026**  
HEAD mesuré : `7954f3ca06e6654ba3ee241af35f3dc771123d22`, exécution `50088234412`. L'artefact `performance` contient `performance.xml` et `test/load/ci_smoke.json`. Le XML annonce 5 tests, 0 erreur, 0 échec et 0 test ignoré.

| Opération (100 échantillons) | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Combat et craft dans `_encounter` | 1,736 ms | 1,897 ms | 1,919 ms |
| Auto-craft | 1,209 ms | 1,269 ms | 1,357 ms |
| Sauvegarde | 0,881 ms | 1,695 ms | 11,970 ms |

Le scénario complet de 100 combats dure 0,4163 s pour 224 rounds. Les durées cumulées instrumentées sont de 0,1543 s pour `_encounter`, 0,0963 s pour `auto_craft` et 0,1861 s pour `save`. Ces mesures de sous-opérations se recouvrent dans le scénario et ne doivent pas être additionnées. Le fichier sauvegardé mesure 14 299 octets. La restauration confirme l'égalité de l'état public et de l'inventaire.

Le smoke test HTTP est fourni dans le JSON séparé de l'artefact (il ne fait pas partie du XML JUnit). Il a produit exactement 50 réponses d'état et 10 déplacements réussis, avec 10 utilisateurs (5 en combat), sur 5,28 s :

| Latence | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Réponse HTTP côté client | 194,87 ms | 277,04 ms | 313,50 ms |
| Traitement serveur (`Server-Timing`) | 179,68 ms | 260,94 ms | 291,25 ms |
| Déplacements | 155,92 ms | 246,16 ms | 246,16 ms |

Les 50 requêtes ont réussi, sans erreur ni conflit inattendu. Le serveur et le ticker sont restés actifs, avec 5 combats maintenus. Le p95 client reste donc strictement sous la cible de 500 ms. Pour ce run, les formules d'index p95 utilisées correspondent au rang nearest-rank avec les tailles d'échantillon observées (50 réponses et 10 déplacements) ; les p50 sont les médianes et les p99 utilisent le rang nearest-rank. Les mesures de latence restent dépendantes de la charge du runner : elles constituent un résultat reproductible par scénario et protocole, pas une garantie de latence identique sur chaque machine.

Les seuils stricts sont inchangés : durée des 100 combats < 10 s, sauvegarde < 1 Mio et p95 client du smoke test < 500 ms. Aucun test n'a été ignoré ou désactivé.


## Rapport actualisé de la PR #161 — 17 décembre 2026

HEAD mesuré : `cdefc1d4f30549e8e2c9742fb7c4f4fa796ea794`, workflow Performance `50108263260`. L'artefact contient `performance.xml`, les rapports JSON natif/Pyodide/comparaison, le smoke HTTP et le benchmark phase 0. Le XML JUnit annonce 6 tests, 0 échec, 0 erreur et 0 test ignoré.

### Aventure persistée — XML JUnit

Les 100 combats ont duré 1,7588 s pour 224 rounds. La sauvegarde fait 14 299 octets et la restauration conserve l'état public et l'inventaire. Les 100 échantillons de chaque opération sont présents, sans échec déclaré.

| Opération | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Combat/craft (`_encounter`) | 1,729 ms | 1,892 ms | 1,945 ms |
| Auto-craft | 1,202 ms | 1,285 ms | 1,357 ms |
| Sauvegarde | 0,900 ms | 108,987 ms | 136,359 ms |

Le p95/p99 de sauvegarde expose quelques pointes isolées ; le budget contrôlé reste celui de la durée totale des 100 combats (< 10 s) et de la taille de sauvegarde (< 1 Mio). Les durées cumulées des sous-opérations se recouvrent et ne doivent pas être additionnées.

### Comparaison P2P — JSON

Les rapports natif et Pyodide contiennent chacun 100 échantillons. Le comparateur publie 200 tentatives, 200 succès et aucun échec. Percentiles nearest-rank :

| Runtime / mesure | p50 | p95 | p99 | Maximum |
| --- | ---: | ---: | ---: | ---: |
| Python natif — CPU/tick | 53,82 ms | 62,08 ms | 129,29 ms | 158,44 ms |
| Python natif — wall/tick | 61,71 ms | 254,95 ms | 877,99 ms | 1 023,79 ms |
| Pyodide — CPU/tick | 28,80 ms | 33,30 ms | 37,90 ms | 81,50 ms |
| Pyodide — wall/tick | 33,70 ms | 38,90 ms | 45,40 ms | 151,60 ms |

Le budget CPU p95 de 100 ms est respecté dans les deux runtimes. Les p99 et maxima sont publiés à titre diagnostique ; ils ne sont pas des budgets supplémentaires. Les pics de latence murale native restent visibles et ne sont pas masqués par le résultat CPU.

Les autres budgets de comparaison sont également respectés : mémoire Python native 2 368 092 octets, mémoire Python Pyodide 1 296 243 octets, tas WASM 37 748 736 octets ; enregistrement/reprise sous 8 s et création sous 200 ms pour les deux runtimes.

### Smoke HTTP — JSON

Le scénario de 5,14 s produit 50 réponses d'état et 10 déplacements réussis. Le rapport compte 60 tentatives, 60 succès, 0 échec, 0 réponse incomplète et 0 timeout. Le serveur et le ticker restent actifs avec 5 combats.

| Latence | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Réponse HTTP client (50) | 109,57 ms | 180,64 ms | 202,47 ms |
| Traitement serveur (50) | 104,12 ms | 180,09 ms | 193,53 ms |
| Déplacements (10) | 121,99 ms | 171,91 ms | 171,91 ms |

Le p95 client reste sous le budget strict de 500 ms. Ces résultats remplacent les chiffres historiques du run `50088234412` uniquement pour l'état de mesure de ce HEAD ; les valeurs précédentes restent conservées comme historique.

## Contrat des rapports de benchmarks JSON

Les rapports de performance JSON utilisent le schéma versionné `metadata.schema_version = 1`. Les métadonnées indiquent l'horodatage UTC de génération, la version et l'implémentation Python lorsqu'elles sont disponibles, le système, la version du système, l'architecture, le processeur, le nombre de CPU, l'identifiant du scénario et ses paramètres effectifs. Les scénarios doivent exclure les jetons d'authentification, secrets et données personnelles de leur configuration publiée.

Les échantillons de latence et de durée utilisent la même définition dans Python et dans le navigateur : percentile nearest-rank, avec rang un-based `ceil(n × p / 100)`. Ainsi, p50, p95 et p99 désignent le même rang statistique pour un même ensemble d'échantillons, y compris les petits échantillons. La médiane arithmétique est publiée séparément sous `median` ; elle n'est pas substituée au p50 nearest-rank. Les mesures de dispersion comprennent la moyenne, l'écart-type et la variance de population, ainsi que les valeurs minimale et maximale. Un ensemble vide est représenté avec `sample_count: 0` et des statistiques nulles, jamais par une durée artificielle égale à zéro.

Les compteurs de requêtes distinguent les tentatives, les succès, les échecs, les réponses incomplètes et les expirations. Chaque tentative est classée une seule fois comme réussie ou échouée ; les requêtes incomplètes et expirées sont des sous-catégories des échecs. Le taux d'échec est calculé sur toutes les tentatives, et non uniquement sur les réponses ayant fourni une latence exploitable. Les conflits HTTP 409 du scénario de déplacement restent visibles comme échecs de requête, même lorsqu'ils sont attendus par le scénario. Les latences ne sont calculées que sur les mesures réellement reçues ; les compteurs d'échec rendent explicite ce qui manque.

Les rapports du smoke test HTTP, du runtime P2P natif, du runtime Pyodide et du benchmark P2P phase 0 publient ces informations avec les paramètres de scénario, les nombres d'échantillons et les mesures de dispersion. Le scénario de comparaison P2P utilise 100 ticks : 12 échantillons rendaient p95 et p99 identiques au maximum avec nearest-rank, ce qui ne permettait pas de distinguer correctement les queues de distribution. Tous les ticks mesurés sont conservés ; p99 et maximum restent publiés pour rendre visibles les pointes. Le XML JUnit du benchmark de l'aventure conserve les propriétés détaillées du test et reste livré avec l'artefact de performance. Les durées ne sont jamais normalisées ou simulées pour rendre deux exécutions identiques : la reproductibilité porte sur le scénario, la configuration, les résultats fonctionnels et les règles de calcul, pas sur l'égalité des temps mesurés.

Tests ciblés du contrat statistique et des compteurs :

```bash
python -m pytest -q test/performance/test_metrics.py
python -m pytest -q -m performance test/performance
python test/checks/verify_load.py --seconds 5 --users 10 --combat-users 5 --poll-interval 1 --max-p95 500 --output test/load/ci_smoke.json
```

Les rapports de comparaison incluent `performance_budget.met`, les valeurs mesurées, les limites applicables et la liste des budgets dépassés. Le fichier JSON est écrit avant le code de sortie en échec : une mesure hors budget reste donc disponible comme artefact CI. Aucun budget de performance n'est relevé par cette instrumentation. Un rapport qui contient des échecs, des délais d'attente, des réponses incomplètes ou des échantillons manquants ne doit pas les retirer du taux d'échec ni être présenté comme une exécution entièrement réussie.



## Résilience des benchmarks P2P

Les runners natif et Pyodide publient un rapport JSON dès qu'un tick échoue, devient incomplet ou expire. Le rapport partiel conserve les échantillons réellement collectés et expose explicitement `attempts`, `successful`, `failed`, `incomplete`, `timeouts` et `sample_count`. Les statistiques sont calculées uniquement sur les échantillons disponibles ; un ensemble vide conserve `sample_count: 0` et des valeurs statistiques `null`. La cause de l'échec est conservée dans `error.type` et `error.message`.

Le runner natif exécute le scénario dans un processus enfant unique créé avec le contexte multiprocessing `spawn`, commun à Windows et POSIX. Le processus parent ferme son instance du runtime avant le lancement de l'enfant ; celui-ci ouvre la base SQLite et conserve le même `P2PHostRuntime` pendant les 100 ticks. Cette continuité préserve l'état en mémoire du moteur, notamment son horloge de simulation. Après la fin du scénario, le parent rouvre le runtime pour vérifier les révisions et la reprise des deux clients. L'enfant signale explicitement qu'il est prêt ; chaque commande de tick est ensuite envoyée via IPC et possède son propre délai `measurement_timeout_ms` (10 secondes dans le scénario). Le démarrage de l'enfant possède un garde-fou distinct de 10 secondes, qui ne modifie pas le budget d'un tick.

Si un tick dépasse son délai, si le processus enfant ne répond plus, s'il termine anormalement ou si le parent reçoit une interruption Python, le parent termine l'enfant, attend sa fermeture et utilise `kill()` en dernier recours. Les exceptions transmises par l'enfant et les codes de sortie anormaux restent des échecs explicites. Le nettoyage est exécuté dans un bloc `finally` afin qu'aucun enfant ne soit laissé actif après la fin normale ou l'interruption gérée du benchmark. Le parent conserve les échantillons reçus et écrit atomiquement le rapport JSON partiel avec les compteurs d'échec/timeout avant de terminer le test ; une interruption brutale du processus parent par le système (arrêt forcé sans exécution du code Python) ne peut toutefois pas garantir l'écriture finale du rapport.

Le temps CPU, le temps mural et le pic mémoire sont mesurés dans le processus qui exécute le tick. Le coût de création du processus, l'attente entre les ticks et les diagnostics hors tick ne sont pas inclus dans la latence mesurée. Le watchdog ne peut pas interrompre un appel bloqué indéfiniment dans le processus parent lui-même avant l'envoi de la commande de tick ; il isole spécifiquement le tick natif. Les tests de cycle de vie multiprocessing utilisent `spawn` sur le runner Windows et sur le runner POSIX. Aucun délai, seuil ni budget de performance n'est augmenté.

Le runner navigateur applique le délai configuré aux échanges avec le SharedWorker. Si le worker ne répond pas, le runner écrit le rapport partiel avant de terminer avec un code non nul. Un timeout de transport est compté comme échec et timeout ; une réponse ou un tick incomplet est compté comme échec incomplet. Les erreurs de démarrage, de validation et de stockage conservent leur diagnostic même lorsqu'aucun tick n'a pu être mesuré.

Le comparateur écrit également un JSON de diagnostic avant de terminer en échec lorsqu'un rapport source est incomplet, invalide ou incompatible avec le scénario partagé. Il publie les statistiques disponibles, les compteurs agrégés, les erreurs sources et `comparison_valid: false`. Le champ `performance_budget.met` reste faux : la présence d'un rapport récupérable ne transforme jamais une comparaison invalide en réussite. Le statut du processus reste non nul afin que la CI échoue normalement et conserve les artefacts.

Les tests ciblés couvrent le watchdog natif, les erreurs et timeouts, les échantillons incomplets ou vides et l'écriture du rapport comparatif avant l'échec. Les artefacts JSON et XML sont publiés même lorsque le job benchmark échoue ; leur récupération dépend de la politique d'upload du workflow, qui doit utiliser une condition d'exécution incluant les échecs (`if: always()` ou `if: failure()`).
