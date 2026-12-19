# Audit initial — portail Vercel et client installé (#181)

Date : 19 décembre 2026  
Branche : `feat/vercel-download-connect-portal`  
HEAD audité : `38b54e8ab489716abf9e69b7bb5ae2dc72919f6b`  
Base : `master`

## Décision

L'implémentation fonctionnelle du portail ne peut pas encore être engagée sans risque d'architecture. L'issue #176, explicitement requise comme source d'architecture par #181, est toujours ouverte, sa checklist d'audit est non cochée et elle ne contient aucun rapport ni commentaire. Les contrats d'invitation et de premier contact des issues #177 à #180 sont également ouverts et non livrés.

Le dépôt permet néanmoins d'établir les faits suivants. Ils permettent de cadrer les prochaines modifications sans inventer de contrat.

## 1. Runtime et frontières observés

- Le client desktop est une application Electron : `desktop/main.cjs`, `desktop/runtime.cjs`, `desktop/package.json`.
- Le client desktop embarque le HTML/CSS/JavaScript du client web, le moteur Python et Pyodide ; `scripts/prepare_desktop_client.py` copie les ressources depuis `jeuxRPG/multiplayer/web`.
- La configuration Electron déclare un protocole interne `rpg://client` dans `desktop/main.cjs`. Le handler de `desktop/runtime.cjs` n'accepte que cet hôte et sert des assets locaux ; ce n'est pas encore un contrat d'invitation externe.
- Le HTML web actuel `jeuxRPG/multiplayer/web/index.html` est une interface de jeu complète : inscription, connexion, solo, création/rejointure, monde, cartes, combats, social et menus. Il charge notamment `solo_worker.js`, `p2p_host_worker.js`, `app_*.js`, les modèles 3D et les transports.
- `app.py` crée l'application ASGI avec `create_app()`. `jeuxRPG/multiplayer/realtime.py` instancie un coordinateur et expose les routes API et WebSocket.
- Le coordinateur de `realtime.py` possède une boucle `ticker` qui appelle `store.tick()`. Le chemin Vercel actuel n'est donc pas simplement un hébergement statique : il contient un runtime de jeu et une boucle de simulation.
- `jeuxRPG/multiplayer/server.py` expose également la page de jeu via `CLIENT_STATIC["/"]` et les ressources du runtime navigateur.

## 2. Distribution

- Aucun GitHub Release n'est publié à la date de l'audit : l'API Releases retourne une liste vide.
- Le workflow `.github/workflows/client-windows.yml` construit un artefact Windows x64, puis le conserve comme artefact Actions pendant 14 jours. Ce n'est pas une release publique durable.
- `desktop/package.json` déclare des cibles Electron Windows x64 portable et Linux x64 (AppImage et tar.gz).
- `scripts/build_container.py` sait exporter Windows, Linux et Android et produit `artifacts.json` et `SHA256SUMS.txt`. La recette de build ne prouve pas qu'une release signée et publiée existe pour chaque plateforme.
- `docs/CLIENT_WINDOWS.md` décrit le client Windows portable et son fonctionnement. Les docs de distribution décrivent aussi Linux et Android, mais aucun artefact public n'est actuellement téléchargeable via GitHub Releases.

Conséquence : aucune plateforme ne peut être présentée comme téléchargeable depuis le portail tant qu'une release réelle avec assets, taille et checksum n'est pas publiée et vérifiée.

## 3. P2P, identité et invitations

- La PR #159 fournit une signalisation WebRTC authentifiée, un stockage persistant D1/SQLite, les contrôles de taille/validation et le transport navigateur. Elle est encore ouverte en Draft et son périmètre documenté repose sur une session et des joueurs authentifiés.
- La PR #131 documente le runtime hôte Pyodide/SharedWorker et la reprise durable, mais elle est encore ouverte et n'est pas fusionnée.
- #177 prévoit le découplage du transport et le mode manuel offer/answer/ICE.
- #178 doit définir le premier contact par invitation avant authentification de session.
- #179 doit raccorder les parcours hôte/invité, reprendre le flux join/resume et arrêter le polling.
- #180 concerne le lobby public, les réservations et quick join.
- Ces issues sont toutes ouvertes. Aucun contrat stable ne permet encore au portail de créer, valider ou transférer une invitation.

Conséquence : ne pas inventer de format d'invitation, de token ou de paramètres deep link. Le schéma interne `rpg://client` ne doit pas être réutilisé comme contrat public sans décision et adaptation explicites.

## 4. Incompatibilités à résoudre avant le changement de route racine

Remplacer simplement `index.html` par un portail casserait le client desktop, car `scripts/prepare_desktop_client.py` embarque le même fichier comme écran principal du jeu.

À l'inverse, conserver l'application Vercel actuelle derrière le portail ne satisfait pas l'interdiction de simulation sur Vercel : `realtime.py` démarre un coordinateur qui exécute `store.tick()`. Il faut donc décider, sur la base de #176 et des contrats #177/#178, quelles fonctions serveur restent nécessaires au premier contact et où elles s'exécutent sans héberger la simulation.

Le changement ne peut pas se limiter à une page statique ni à un rewrite Vercel : il touche la frontière entre portail, API de compte, signalisation et runtime hôte.

## 5. Travaux indépendants et travaux bloqués

### Faisable après décision de distribution

- Concevoir un manifeste versionné strict et un validateur indépendant des releases.
- Interroger les métadonnées publiques GitHub Releases et refuser les URLs, plateformes, tailles ou checksums non conformes.
- Construire une interface portail qui distingue explicitement l'absence de release d'un téléchargement disponible.
- Ajouter des tests de validation de manifeste, d'erreurs GitHub, de redirection et de sécurité.

### Bloqué par dépendances

- Remplacer la racine Vercel et retirer les routes/runtime de jeu : dépend de la décision #176 et de la séparation API/runtime.
- Raccordement d'identité et d'invitations : dépend des contrats #177, #178 et #179.
- Lobby/quick join : dépend de #180.
- Deep link externe et ouverture effective du client : nécessite le contrat d'invitation et l'enregistrement du protocole côté Electron.
- E2E complet navigateur → application installée : nécessite une release réelle et un client installable.

## 6. Garde-fous de livraison

- Ne pas modifier le client desktop partagé en remplaçant son `index.html` par le portail.
- Ne pas afficher de liens de téléchargement fictifs ou déclarer des plateformes supportées sur la seule base de scripts de build.
- Ne pas créer un second système d'identité, un second broker, un nouveau stockage ou un protocole P2P parallèle.
- Ne pas exposer d'invitation, de resume token, de secret d'hôte ou de credentials TURN.
- Ne pas déployer, changer de domaine, modifier les secrets ou toucher aux environnements de production.
- Ne pas merger.

## 7. Suite requise

1. Terminer et publier le rapport d'architecture attendu dans #176.
2. Valider les contrats de signalisation/invitation des #177 et #178.
3. Stabiliser le parcours client hôte/invité dans #179 et les règles de lobby de #180.
4. Publier au moins une release client réelle avec assets et checksums vérifiables.
5. Sur cette base, isoler le portail de l'application de simulation Vercel sans casser le client desktop embarqué, puis exécuter les tests de l'issue #181.

Cet audit est un constat du HEAD indiqué, pas une validation finale de l'issue #181. Aucun comportement fonctionnel n'est déclaré livré.
