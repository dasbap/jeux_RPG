# Campagne P2P transversale — issue #125

## Résultat final de la campagne automatisée

HEAD validé : 5055b7804c7158f250730afcf694fca10345b1e1

Run GitHub Actions : 50502516621 — conclusion success.

- 7 suites automatisées sur 7 : PASS.
- 18 modules pytest exécutés, 274 tests réussis, 1 avertissement de dépréciation Starlette/httpx.
- Deux harness Node : PASS.
- Transport WebRTC direct et TURN : PASS.
- Moteurs Playwright Chromium, Firefox et WebKit : PASS.
- Manifeste : complet, chaque suite exécutée exactement une fois.
- Rapport JSON et rapport Markdown publiés dans l'artefact p2p-audit-report.

Durées relevées : pytest 47,272 s ; Node transport 0,026 s ; Node host 33,875 s ; WebRTC direct/TURN 3,597 s ; Chromium 32,215 s ; Firefox 35,747 s ; WebKit 40,344 s.

## Diagnostic de l'échec initial et correction

Le run initial 50499024748 présentait huit erreurs Ruff et un échec WebRTC/TURN. La campagne ne disposait pas d'un serveur TURN fonctionnel.

Après provisionnement de coturn, le run 50501413070 collectait bien un candidat relay, mais aucune paire ICE n'était sélectionnée. La comparaison avec le workflow de performance qui validait déjà le relais a identifié l'option manquante --allow-loopback-peers : les pairs de test communiquent via loopback et coturn rejetait ce trafic relayé.

L'option a été ajoutée au serveur TURN de la campagne. Le run 50502057981 a alors obtenu 7/7 PASS. Le runner a ensuite été renforcé avec une limite de 180 secondes par suite, un code retour 124 sur timeout et des marqueurs START/END par suite. Le run final 50502516621 sur le HEAD indiqué ci-dessus confirme à nouveau 7/7 PASS.

## Périmètre automatisé

Le manifeste du runner contient 18 modules pytest : les 17 modules P2P initiaux et le nouveau module de tests du registre manuel. Sept suites agrégées sont exécutées : pytest, deux harness Node, le transport WebRTC direct/TURN et trois moteurs Playwright (Chromium, Firefox, WebKit).

Les rapports JSON et Markdown sont générés dans artifacts/p2p-audit/. Chaque suite conserve sa commande, son code retour, sa durée, son environnement et sa sortie complète. Le JSON contient le manifeste attendu et un contrôle d'intégrité : une suite manquante, dupliquée ou inattendue rend la campagne non valide. Le processus retourne un code non nul si une suite échoue ou si le manifeste est incomplet.

## Configuration TURN

Le workflow installe coturn, arrête le service système éventuel, puis démarre un serveur local authentifié sur 127.0.0.1:3478 avec allow-loopback-peers. Il attend que le port soit disponible. Le test TURN impose le transport relayé et vérifie une paire ICE sélectionnée/nominée avec un candidat relay ; l'ouverture du port seule ne constitue pas une validation.

## Registre de validation manuelle

Le script manual_p2p_validation.py expose init, list, record et report. Le chargement contrôle la structure et les définitions de scénarios. Un statut PASS exige tous les critères confirmés, un validateur, un environnement, un horodatage et au moins un fichier de preuve existant. Les preuves sont enregistrées avec leur chemin résolu et leur empreinte SHA-256, qui est revérifiée au chargement. Un registre absent, illisible, malformé ou incohérent est refusé.

Exemples :

    python scripts/audit/manual_p2p_validation.py init
    python scripts/audit/manual_p2p_validation.py list
    python scripts/audit/manual_p2p_validation.py record --case P2P-TRANSPORT-LOSS --status PASS --environment "lab physique" --validated-by "Nom" --evidence artifacts/preuves/transport.mp4 --confirm 1 --confirm 2 --confirm 3
    python scripts/audit/manual_p2p_validation.py report

Ne pas utiliser PASS pour une preuve simulée, un mock, une injection d'erreur ou un test Playwright qui ne démontre pas le scénario physique.

## Limites terrain restantes

Les neuf scénarios suivants restent MANUAL_REQUIRED tant que les essais physiques et leurs preuves ne sont pas collectés et enregistrés :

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

La campagne automatisée est verte, mais les neuf scénarios terrain restent à valider. Elle ne clôt pas l'issue #125 et ne suffit pas à elle seule à valider tous les critères des phases 3 à 6. La PR reste Draft tant que les validations terrain et les conditions de revue ne sont pas satisfaites.
