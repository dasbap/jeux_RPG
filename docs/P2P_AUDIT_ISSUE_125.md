# Campagne P2P transversale — issue #125

## Exécution

Depuis la racine du dépôt, avec les dépendances de test installées :

    python -m pip install -e ".[test]"
    python scripts/audit/run_p2p_campaign.py

La commande exécute uniquement les tests pytest déjà présents et référencés dans le manifeste. Elle écrit deux rapports dans artifacts/p2p-audit/ : report.md et report.json.

Un test nommé absent ou en échec produit FAIL. Un test réussi produit PASS pour ce test précis, pas pour l'ensemble du scénario distribué.

## Statuts

- PASS : test automatisé exécuté et terminé avec le code retour 0.
- FAIL : test automatisé exécuté et terminé avec un code retour non nul.
- MANUAL_REQUIRED : le scénario n'est pas couvert par cette campagne automatisée et nécessite une preuve dédiée.

Les vérifications navigateur réelles doivent être distinguées des tests Node, jsdom ou des simulations. Une exécution jsdom ne prouve pas le comportement de deux navigateurs indépendants, des politiques de stockage réelles, ni les conditions réseau d'un utilisateur.

## Périmètre automatisé actuel

| ID | Test existant | Limite |
| --- | --- | --- |
| P2P-ISOLATION | test_p2p_commands_cannot_mutate_another_session | Isolation locale de sessions |
| P2P-CONCURRENCY | test_p2p_independent_sessions_progress_concurrently_without_cross_updates | Concurrence locale simulée |
| P2P-ROLLBACK | test_p2p_storage_failure_rolls_back_command_and_allows_idempotent_retry | Échec de stockage injecté, pas crash matériel |

## Scénarios non démontrés

La campagne marque explicitement MANUAL_REQUIRED pour : perte du canal WebRTC, panne TURN, partition réseau, bail/epoch et fencing, crash brutal de l'hôte, réplication et déduplication après transfert, snapshots corrompus/désordonnés, quota navigateur réel, tests multi-navigateurs réels et réconciliation P2P vers runtime serveur.

Ces statuts ne sont pas des échecs de tests : ils indiquent l'absence de preuve automatisée dans ce runner. Ils restent des critères bloquants pour clôturer l'issue #125.

## Règles de preuve

1. Conserver les sorties et versions de navigateur/OS avec chaque exécution manuelle.
2. Pour un scénario réseau, enregistrer les événements de coupure, reprise, pair actif, epoch et séquence de commande.
3. Vérifier l'absence de double application après retry ou changement d'hôte.
4. Vérifier l'état durable après redémarrage du processus, pas uniquement après fermeture propre.
5. Ne pas convertir MANUAL_REQUIRED en PASS sur la seule base d'un test simulé.

## Validation manuelle guidée

Le script `scripts/audit/manual_p2p_validation.py` fournit une procédure par scénario et collecte les preuves sans simuler les conditions réseau ou navigateur.

Initialiser le registre :

    python scripts/audit/manual_p2p_validation.py init

Lister les scénarios :

    python scripts/audit/manual_p2p_validation.py list

Pour chaque scénario, exécuter les étapes et critères affichés dans le registre JSON, puis enregistrer le résultat. Exemple :

    python scripts/audit/manual_p2p_validation.py record --case P2P-TRANSPORT-LOSS --status PASS --confirm 1 --confirm 2 --confirm 3 --evidence artifacts/p2p-audit/webrtc-loss/logs.txt --environment "Windows 11; Chrome version; deux profils indépendants" --validated-by "Nom ou identifiant opérateur" --notes "Coupure réseau contrôlée, reconnexion observée"

Les valeurs de `--evidence` sont des références fournies par l'opérateur (chemins de fichiers ou URL). Le script ne vérifie pas leur contenu ni leur authenticité. Il impose au minimum une référence de preuve et la confirmation de tous les critères d'acceptation numérotés pour enregistrer PASS. Les indices `--confirm` correspondent à l'ordre des critères affichés pour le scénario.

Statuts autorisés : `PASS`, `FAIL`, `BLOCKED`, `NOT_RUN`. `BLOCKED` indique que la procédure n'a pas pu être menée à terme. Un scénario ne peut pas être considéré comme validé si son statut est `NOT_RUN` ou `BLOCKED`.

Générer le rapport Markdown :

    python scripts/audit/manual_p2p_validation.py report

Le registre est conservé dans `artifacts/p2p-audit/manual-evidence.json` et le rapport dans `artifacts/p2p-audit/manual-evidence.md`. Ces artefacts doivent être joints à la PR ou à l'issue avec les captures et journaux originaux. Ne pas déposer de secrets, jetons ICE privés, identifiants de compte ou données personnelles dans les preuves.

### Précautions de validation

- TURN : confirmer explicitement que le candidat ICE sélectionné est relayé avant de provoquer la panne ; une simple panne réseau ne prouve pas un scénario TURN.
- Fencing : relever l'epoch et démontrer le rejet d'une mutation émise par l'ancien hôte.
- Crash : arrêter brutalement le processus ; une fermeture propre ne valide pas ce scénario.
- Réplication : corréler les commandes par identifiant et séquence sur plusieurs pairs, avant et après transfert.
- Snapshot : conserver les fixtures invalides et comparer l'état actif avant/après restauration.
- Quota : provoquer une vraie erreur de stockage dans un profil de test ; une exception mockée n'est pas une preuve.
- Navigateurs : utiliser des contextes réellement indépendants et noter les versions exactes ; jsdom ne suffit pas.
- Réconciliation : corréler les journaux client et serveur et vérifier les effets métier, y compris les retries.
