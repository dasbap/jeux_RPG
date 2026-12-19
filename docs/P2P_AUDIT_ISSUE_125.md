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
