# Audit de performance — clonage de simulation et cache de blueprints

## État de validation

Cette note accompagne la PR #185. Le rapport initial du HEAD `7e6b074bda2182ba3f89ec9451eae095125e119f` a établi une régression native (P50 +13,34 %, P95 +11,45 %, mémoire tracée +35,05 %) malgré l'équivalence des hashes. Le critère A0 (gain P95 d'au moins 15 %) n'était pas satisfait.

Les résultats du nouveau HEAD doivent être considérés comme provisoires jusqu'à la fin des workflows et l'analyse de leurs artefacts. La PR ne doit pas être déclarée prête sur la seule base de budgets absolus.

## Modifications appliquées

- Le cloneur traite directement les conteneurs Python natifs exacts (`dict`, `list`, `set`, `tuple`, `frozenset`) avant les vérifications génériques. Les sous-classes conservent le chemin de compatibilité.
- Le cache ne sérialise plus `content.DATA` et `map_building.MOBS` en JSON et ne recalcule plus leurs SHA-256 à chaque accès. Le contexte est fondé sur l'identité des catalogues, le registre des classes et la version du fichier source (mtime + taille).
- Le cache expose `blueprint.cache_metrics()` : hits, misses, invalidations, constructions, nombre de constructions, taille courante, limite et estimation de mémoire retenue.
- `P2P_DISABLE_BLUEPRINT_CACHE=1` permet d'exécuter exactement le même benchmark avec le cache désactivé, sans changer le résultat fonctionnel.
- Des tests couvrent les hits, les invalidations après remplacement des catalogues, le vidage du cache, l'équivalence sans cache et le maintien des références partagées du cloneur.
- Le workflow compare cinq répétitions natives avec cache et cinq sans cache, et effectue cinq répétitions Pyodide sur le scénario partagé.

## Garanties à conserver

- Équivalence avec `deepcopy` pour les graphes pris en charge.
- Préservation des cycles et des références partagées.
- Isolation récursive des objets mutables entre sessions et entre clones.
- Absence d'appel à `copy.copy` et `deepcopy` dans les ticks contrôlés.
- Identité des hashes aux ticks intermédiaires et à l'état final.

## Lecture des résultats

Les comparaisons à retenir sont :

1. Référence pré-PR : artefact `performance-baseline`.
2. Clonage ciblé sans cache : artefacts `p2p-native-no-cache-*`.
3. Clonage ciblé avec cache : artefacts `p2p-native-benchmark-*`.
4. Pyodide : cinq rapports bruts et leur synthèse agrégée.

Les temps CPU doivent être issus des échantillons sans `tracemalloc`. Les mesures mémoire restent des diagnostics séparés. Le rapport comparatif présente aussi les compteurs hit/miss, les invalidations, le nombre de constructions de blueprints et l'estimation de mémoire retenue. Un cache ne sera conservé que si son gain sur le même scénario compense sa mémoire et son coût de construction/invalidation. Les cinq répétitions Pyodide sont comparées séparément à la référence.

## Décision

Aucune modification de seuil n'est autorisée. Si le P95 natif agrégé n'atteint pas le gain A0 de 15 %, la PR reste bloquée sauf remplacement préalable et argumenté du critère dans la spécification de l'issue #125. Aucun merge n'est autorisé par cette mission.
