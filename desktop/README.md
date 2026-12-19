# Client de bureau

Ce répertoire contient le client Electron pour Windows et Linux.

- `main.cjs` configure l'application, sa fenêtre et les intégrations Electron.
- `runtime.cjs` fournit le protocole local et le routage des ressources.
- `save_store.cjs` gère le stockage local des sauvegardes.
- `build.cjs` prépare les ressources puis lance Electron ou electron-builder.
- `test/` contient les tests Node.js du runtime, des sauvegardes et du cycle de fermeture.

Depuis ce répertoire, `npm start` prépare le client puis le lance ; `npm test` prépare les ressources et exécute les tests. `npm run build:win` construit le client Windows depuis Windows ; `npm run build:linux` lance la construction Linux. Les scripts de construction produisent des fichiers dans `dist/` et peuvent télécharger ou installer des outils : lire les scripts avant une exécution en environnement contraint.
