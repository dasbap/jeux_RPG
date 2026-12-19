# Campagne P2P transversale — issue #125

## Exécution complète

Depuis la racine du dépôt :

    python -m pip install -c constraints.txt '.[test]'
    npm install --prefix .ui-test jsdom@26.1.0 playwright@1.56.1 axe-core@4.10.3
    .ui-test/node_modules/.bin/playwright install chromium firefox webkit
    python scripts/audit/run_p2p_campaign.py

Le runner exécute :
- tous les modules pytest P2P, temps réel, persistance, sécurité et benchmarks listés dans le manifeste ;
- les harness Node de transport et d'hôte P2P ;
- le test navigateur de transport WebRTC ;
- le runtime P2P SharedWorker dans Chromium, Firefox et WebKit via Playwright.

Les rapports JSON et Markdown sont écrits dans artifacts/p2p-audit/. Chaque suite est rapportée séparément avec sa commande, son code retour et sa sortie. Une suite absente ou en échec produit FAIL ; aucune suite non exécutée ne peut être marquée PASS.

## Limites terrain restantes

La CI automatise les tests disponibles dans le dépôt. Elle ne remplace pas :
- une panne TURN réellement provoquée après preuve que le chemin actif est relayé ;
- une partition réseau entre machines indépendantes et la preuve de fencing d'un ancien hôte ;
- un crash brutal d'un processus ou d'une machine hôte avec reprise par un autre pair ;
- l'épuisement physique du quota, l'éviction effective et les profils privés ;
- les essais sur machines et profils navigateur réels indépendants.

Ces cas restent MANUAL_REQUIRED. Les mocks, injections d'erreur, tests Node et navigateurs Playwright ne doivent pas être présentés comme des pannes physiques.

## Statuts

- PASS : suite automatisée exécutée et terminée avec code retour 0.
- FAIL : suite automatisée exécutée et terminée avec code retour non nul.
- MANUAL_REQUIRED : essai terrain non démontré par les tests automatisés disponibles.

La campagne est bloquante si une suite automatisée échoue. Elle ne valide pas à elle seule tous les critères de l'issue #125. L'issue reste ouverte tant que les scénarios terrain et les critères des phases 3 à 6 ne disposent pas de preuves vérifiées.
