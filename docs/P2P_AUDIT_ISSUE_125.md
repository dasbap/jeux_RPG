# Campagne P2P transversale — issue #125

## Périmètre automatisé

Le runner déclare 18 modules pytest : les 17 modules P2P initiaux et le nouveau module de tests du registre manuel. Sept suites agrégées sont exécutées : pytest, deux harness Node, le transport WebRTC direct/TURN et trois moteurs Playwright (Chromium, Firefox, WebKit).

Les rapports JSON et Markdown sont générés dans artifacts/p2p-audit/. Chaque suite conserve sa commande, son code retour, sa durée, son environnement et sa sortie. Le JSON contient le manifeste attendu et un contrôle d'intégrité : une suite manquante, dupliquée ou inattendue rend la campagne non valide. La campagne retourne un code non nul si une suite échoue ou si le manifeste est incomplet.

## Configuration TURN

Le workflow installe coturn, le démarre sur 127.0.0.1:3478 avec un compte dédié à la CI et attend que le port soit disponible. Le test WebRTC direct reste exécuté, puis le scénario TURN impose iceTransportPolicy=relay et vérifie les statistiques ICE pour confirmer qu'une paire sélectionnée ou nominée utilise un candidat relay. Un simple serveur TCP ouvert ne suffit donc pas à valider le scénario.

## Registre de validation manuelle

Le script manual_p2p_validation.py expose init, list, record et report. Il refuse les registres absents, illisibles, malformés ou dont la structure/scénarios ne correspondent plus au manifeste.

Un statut PASS exige tous les critères confirmés, un validateur, un environnement et au moins un fichier de preuve réellement présent. Chaque preuve est enregistrée avec son chemin résolu et son empreinte SHA-256. Les scénarios ne sont pas cochés automatiquement par la campagne CI.

## Résultat de la première exécution corrigée

Run GitHub Actions 50501413070, HEAD ff8f287dd5a9462dd43edd24c0ff2175a00b1612 : 6 suites sur 7 PASS. Les 18 modules pytest ont produit 274 tests réussis ; les deux harness Node et les trois moteurs Chromium, Firefox et WebKit ont réussi. L'intégrité du manifeste était complète.

Le seul échec concernait le scénario TURN : un candidat relay UDP était collecté, mais aucune paire ICE n'était sélectionnée et la connexion passait à failed/disconnected. La comparaison avec le workflow de performance déjà fonctionnel a identifié l'option coturn manquante --allow-loopback-peers. Cette option est maintenant ajoutée au serveur TURN de la campagne ; une nouvelle exécution complète est requise pour valider la correction.

## Limites terrain restantes

Les neuf scénarios suivants restent MANUAL_REQUIRED tant que les essais physiques et leurs preuves ne sont pas collectés :

- P2P-TRANSPORT-LOSS : perte réseau physique et reconnexion entre machines indépendantes.
- P2P-TURN-OUTAGE : panne du relais après preuve du chemin relayé et observation de la récupération.
- P2P-LEADER-FENCING : partition réseau réelle, élection et rejet de l'ancien hôte.
- P2P-HOST-CRASH : crash brutal de processus ou machine et reprise par un autre pair.
- P2P-REPLICATION : réplication et déduplication sur plusieurs pairs réels après transfert.
- P2P-SNAPSHOT-RECOVERY : restauration vérifiée sur des snapshots invalides et cohérents.
- P2P-QUOTA : quota de stockage navigateur réellement atteint et comportement après redémarrage.
- P2P-BROWSER : essais sur machines et profils physiques indépendants.
- P2P-SERVER-RECONCILIATION : réconciliation métier vers un runtime serveur réel.

Les simulations Playwright, harness Node, mocks et erreurs injectées restent des validations automatisées, pas des preuves de pannes physiques.

## Statuts et décision

- PASS : suite automatisée réellement exécutée avec code retour 0, ou scénario terrain dont toutes les conditions de preuve ont été satisfaites.
- FAIL : exécution terminée avec code non nul ou critère terrain échoué.
- MANUAL_REQUIRED : scénario terrain non encore prouvé.

La campagne ne clôt pas l'issue #125 et ne valide pas à elle seule tous les critères des phases 3 à 6. L'issue reste ouverte et la PR reste Draft tant que les scénarios terrain et les conditions de revue ne sont pas satisfaits.
