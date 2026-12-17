# Client Android

Ce répertoire contient le projet Android natif qui héberge le client web de Jeux RPG dans une activité paysage.

- `app/` contient le manifeste, l'activité Java et les ressources Android.
- `mobile_bridge.js` relie le client web aux fonctions natives de requête API et d'import/export des sauvegardes.
- Les fichiers Gradle définissent le projet et sa configuration de construction.

Le bridge n'est actif que lorsque l'interface native `rpgNativeApi` est disponible. Les changements de protocole doivent rester synchronisés avec `MainActivity.java` et les tests du client mobile. Le client utilise HTTPS pour les communications réseau ; ne pas activer le trafic HTTP en clair sans décision de sécurité explicite.
