# Tests du client desktop

Ce dossier contient les tests Node.js du client Electron :

- `close.test.cjs` : cycle de fermeture de l'application ;
- `runtime.test.cjs` : comportement du runtime et du routage local ;
- `save_store.test.cjs` : stockage local des sauvegardes ;
- `world-map.test.cjs` : intégration des données de carte dans le client.

Lancer ces tests depuis `desktop/` avec `npm test` ou la commande de test définie dans le `package.json` du client. Les prérequis et effets de préparation sont décrits dans le [README desktop](../README.md).
