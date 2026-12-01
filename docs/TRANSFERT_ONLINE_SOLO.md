# Télécharger une aventure en ligne pour jouer en solo

Dans la partie en ligne, ouvrir **Options → Télécharger pour jouer en solo**.
Le menu indique le personnage sélectionné. Le fichier `.sqlite3` obtenu peut
ensuite être ouvert avec **Solo → Importer** sur ordinateur, navigateur ou Android.
L'import demande confirmation car il remplace les personnages solo de cet appareil.
Télécharger le fichier seul ne modifie aucune sauvegarde solo existante.

La copie contient un seul personnage : classe, niveau, XP, ressources, équipement,
inventaire, monnaie en bronze, quêtes personnelles, succès, découvertes, position,
état des cartes et auberges avec le point de réapparition actif. Les échéances et
l'heure du monde sont conservées. Les succès déjà partagés par le groupe gardent
leurs compteurs existants.

Les autres joueurs et leurs invocations sont retirés des cartes courantes et
mémorisées. Le personnage et ses références reçoivent une nouvelle identité locale.
Les comptes, mots de passe, jetons de connexion en ligne, messages, guildes et
journaux de commandes du serveur ne sont jamais copiés. La simulation économique
globale démarre comme un monde solo indépendant.

La partie en ligne reste sur le serveur. Les actions effectuées ensuite en solo
restent locales. Aucune API ne permet d'importer une sauvegarde ou un personnage
local dans le monde en ligne ; changer de mode retrouve le personnage du serveur.
Le jeton du fichier solo n'authentifie pas le joueur sur le serveur.

## Implémentation et vérification

`GET /api/account/export-solo` exige une session de compte valide et un personnage
sélectionné, avec un maximum de six demandes par minute et une copie de 32 Mio.
Le transport JSON contient le fichier SQLite encodé en base64 ; le client le
télécharge comme fichier SQLite. La réponse est privée et non mise en cache.
Le même gestionnaire sert HTTP local, WSGI et FastAPI/ASGI, y compris le RPC
du moteur partagé. Aucun état sérialisé provenant du client n'est accepté en retour.

Tests ciblés :

```powershell
.venv-reprise/Scripts/python.exe -m pytest test/persistence/test_online_save_export.py test/persistence/test_online_save_transport.py test/persistence/test_browser_solo.py -q
node --test test/e2e/ui/verify_online_save.cjs test/e2e/node/verify_solo_transport.cjs
.venv-reprise/Scripts/python.exe test/e2e/browser/verify_online_save_browser.py
```

Le dernier pilote crée un compte et une base temporaires, télécharge réellement
la copie, l'importe avec l'interface et le Worker Pyodide existant, puis recharge
la page avec l'API en ligne bloquée. Il vérifie monnaie, inventaire, contrôles sur
ordinateur et téléphone, absence d'écriture en ligne et état du serveur conservé.
Il ne construit pas le client et ne touche pas au profil personnel.
