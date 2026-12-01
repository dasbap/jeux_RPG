# Inventaire des améliorations et corrections locales

Date : 25 novembre 2026. Périmètre : sources du moteur Python, client web,
Worker/Pyodide, Electron, Android, persistance, Builder et validations locales.
Les bases, comptes et services de production ne sont pas utilisés.

## Inventaire par composant

Le dépôt contient 193 modules Python dans `jeuxRPG/`, 143 fichiers de tests
Python, 21 scripts JavaScript publics et 37 cartes dans le monde éditable.
Ces nombres mesurent le périmètre des sources, pas une couverture de tests.

| Composant | Sources principales | État et vérification |
| --- | --- | --- |
| Moteur et règles | `_class/`, `multiplayer/tutorial.py`, `tactics.py`, `free_movement.py` | Autorité conservée dans le moteur ; régressions de contrôles, prédiction et portée vérifiées. Aucune règle de combat changée. |
| Contenu et Builder | `projects/authored/`, `controller_project.py`, `map_editor.py` | Projet valide ; exports cohérents lors de la préparation du client. Les 37 cartes ne sont pas toutes parcourues manuellement. |
| Solo et persistance | `browser_solo.py`, `solo_worker.js`, `solo_transport.js` | Défauts F02, F03, F05 et F07 corrigés ; tests sur Worker simulé puis vrai moteur Pyodide. |
| Interface et préférences | `app_core.js`, `app_session.js`, `app_modes.js`, `app_skills.js` | F04 corrigé ; mémoire de session en cas de stockage refusé. IndexedDB reste la source de la sauvegarde solo. |
| Transport multijoueur | `realtime.js`, `realtime.py` | Reconnexion, repli HTTP, identifiants de commande et polling existants vérifiés ; aucune mutation sociale rejouée arbitrairement. |
| D1 / SQLite | `d1_runtime.py`, `d1_client.py`, `cloudflare/d1-worker.mjs` | Atomicité et rejets de générations vérifiés localement. Risque de capacité M01 à mesurer sur environnement isolé ; aucune conclusion à 40 joueurs réels. |
| Client de bureau | `desktop/main.cjs`, `runtime.cjs` | F01 corrigé ; profil temporaire, réseau bloqué, erreur injectée à la fermeture, sauvegarde et redémarrage testés avec Electron. |
| Android | `android/mobile_bridge.js` | F06 corrigé et couvert sur le vrai script avec pont natif simulé. Pas de validation sur appareil ou APK reconstruit pendant cette intervention. |
| Rendu et navigation | `scene_3d.js`, `motion_client.js`, `app_world.js` | Tests existants de géométrie, caméra fixe, progression des mouvements et bestiaire passants ; architecture WebGL conservée. |
| Qualité et CI | `.github/workflows/tests.yml`, `lint.yml`, `scripts/`, `test/` | Régressions ajoutées à la CI ; dette de lint et grosses fonctions recensées séparément. |

## Défauts corrigés par TDD

| ID | Priorité | Déclencheur et impact | Correction attendue | Preuve prévue |
| --- | --- | --- | --- | --- |
| F01 | Haute | Fermeture Electron après échec ou délai de sauvegarde : la fenêtre ferme malgré l'absence de confirmation. | Garder la fenêtre ouverte par défaut ; proposer une nouvelle tentative ou une fermeture explicitement sans sauvegarde. | Tester succès, rejet, délai, annulation et nouvelle tentative sur le gestionnaire réel. |
| F02 | Haute | Panne du Worker après initialisation : `connected` reste vrai, les requêtes suivantes et la fermeture peuvent attendre sans fin. | Passer en erreur terminale, rejeter les attentes, libérer le Worker et le verrou pour permettre une relance. | Simuler la panne puis interroger, fermer et recréer un transport. |
| F03 | Moyenne | Échec de lecture du compte ou des classes après création du transport solo : le mode est déjà changé et le bouton solo ne réessaie plus. | Préparer le mode avant de le publier et nettoyer une tentative incomplète. | Échecs à chaque étape ; le mode et le compte précédents restent utilisables ; une nouvelle tentative réussit. |
| F04 | Moyenne | Accès `localStorage` ou `sessionStorage` refusé : le client échoue dès son initialisation, ou lors d'une préférence/connexion. | Repli en mémoire pour la session, avec indication visible ; ne pas confondre préférences et sauvegarde IndexedDB. | Refus d'accès et quota ; démarrage, préférences et suppression d'un jeton restent possibles. |
| F05 | Moyenne | Annulation après envoi au Worker : seul le signal déjà annulé est contrôlé ; une requête bloquée ignore ensuite le délai de l'API. | Terminer l'attente du client sur annulation, sans prétendre annuler une commande déjà exécutée. | Annulation avant/après envoi et réponse tardive ; les autres requêtes restent fonctionnelles. |
| F06 | Haute | Retour Android : le bloc `finally` demande la fermeture même si la sauvegarde échoue ; plusieurs appuis peuvent aussi lancer plusieurs fermetures. | Conserver le jeu ouvert sur erreur et regrouper les appuis pendant la sauvegarde. | Échec, nouvelle tentative, appuis simultanés ; un seul message de fermeture après confirmation. |
| F07 | Moyenne | Le Worker démarre mais ne répond jamais à `init` : écran de chargement et verrou solo sans limite. | Borner l'initialisation à 120 secondes, terminer le Worker et libérer le verrou après dépassement. | Horloge simulée, rejet explicite, Worker terminé et verrou libéré, sans attendre deux minutes réelles. |

Les reproductions de F02, F03 et F04 ont été confirmées en mémoire pendant la
revue initiale. F01 est établi par le chemin de fermeture ; les tests doivent
en reproduire le comportement avant correction. F05 découle du même inventaire
du transport et doit également échouer avant correction.

## Améliorations à mesurer ou à traiter séparément

| ID | Observation | Conséquence et prochaine étape |
| --- | --- | --- |
| M01 | `runtime_snapshot` lit toutes les tables et chaque opération valide une version globale D1. | Risque de coût et de conflits croissant avec l'état global. Mesurer taille des snapshots, p95 et tentatives sur plusieurs instances avant de modifier le modèle transactionnel. Conserver atomicité, autorité serveur et déduplication. |
| M02 | La sauvegarde solo IndexedDB utilise une seule clé `game`. | Prévoir export/import et sauvegarde précédente validée dans une évolution dédiée ; préserver les sauvegardes existantes et vérifier les migrations/corruptions en Pyodide. Ce constat ne prouve pas une corruption actuelle. |
| M03 | 232 diagnostics Ruff dans `scripts/` et `test/`, contre zéro dans `jeuxRPG/` lors de la revue initiale. | Étendre progressivement le lint CI ; séparer imports/style et changements sémantiques. Pas de correction automatique risquée des tests. |
| M04 | Grandes fonctions : `tutorial.view` (292 lignes), `world.view` (247), `map_editor.form` (239). | Extraire par responsabilité lors de leur prochaine modification, avec tests de contrat du résultat ; leur longueur n'est pas une preuve de bug. |
| M05 | Le pilote Electron comptait encore toutes les fiches détaillées du bestiaire et triait les habitats, contrairement au menu actuel documenté. | Attente corrigée : compter les entrées latérales, contrôler le tri des noms et conserver les tests existants de sélection. Aucun changement du bestiaire produit. |
| M06 | La revue initiale n'a pas terminé la suite Python complète. | Compléter les contrôles ciblés et préciser exactement ce qui a été exécuté. Les tests DOM ne remplacent pas une preuve navigateur/Pyodide ou une application empaquetée. |

## Base de comparaison

- 65 tests Python ciblés réussis (D1, solo, sauvegardes, sécurité des comptes,
  narration et équipement), avec un avertissement Starlette/httpx.
- 48 tests JavaScript ciblés réussis ; transport, 500 reconnexions simulées,
  nouvelle tentative UI et Worker D1 sur SQLite local vérifiés.
- Projet `projects/authored` valide ; aucun diagnostic Ruff dans le moteur.
- Ces résultats précèdent les corrections de cette intervention.

## Résultats TDD

### Rouge puis vert

- Première exécution avant correction : 19 scénarios, 12 échecs et 7 succès.
  Les échecs reproduisent fermeture silencieuse, double fermeture Electron,
  panne Worker, annulation ignorée, initialisation partielle et stockage refusé.
- Deuxième cycle : deux nouveaux échecs sur la relance par le bouton Solo et les
  appuis répétés sur Retour Android, puis corrections.
- Troisième cycle : échec sur l'initialisation silencieuse non bornée, puis
  ajout du délai et de son nettoyage.
- Suite finale : 69 tests JavaScript réussis, dont 17 nouveaux tests. Deux des
  nouveaux tests protègent aussi les comportements déjà corrects : refus d'une
  requête déjà annulée et conservation du Worker si sa sauvegarde échoue.
- 40 tests Python ciblés réussis : archive solo, sauvegardes, frontière client /
  moteur, projet éditable, distribution Windows et construction des conteneurs.
- Les nouvelles régressions sont ajoutées au job UI de GitHub Actions ; ce
  workflow est seulement modifié localement, pas exécuté à distance.

### Changements livrés dans les sources

F01 à F07 sont corrigés localement. Le transport rejette les attentes après
panne, libère le verrou et peut être recréé depuis le bouton Solo. Une tentative
incomplète ferme son Worker sans modifier le compte ou le transport précédents.
Les préférences et jetons disposent d'un repli en mémoire avec avertissement
visible ; ce repli ne remplace pas les sauvegardes IndexedDB du personnage.

Electron propose réessayer, rester dans le jeu (choix par défaut), ou quitter
explicitement sans sauvegarder. Une seconde fermeture ne contourne plus
l'attente. Android reste ouvert en cas d'erreur et permet une nouvelle tentative.
Annuler l'attente d'une requête ne signifie pas annuler une mutation déjà envoyée.

### Preuves de bout en bout et limites

- Chromium réel avec moteur Pyodide : parcours final réussi sur serveur local
  isolé. Échec injecté pendant la lecture des classes, fermeture du Worker
  incomplet, nouvelle tentative, création d'un personnage et tutoriel,
  sauvegarde IndexedDB, panne injectée du Worker puis relance par le bouton Solo,
  reprise du même personnage, rechargements, deuxième personnage, changement de
  personnage, verrou entre onglets et retour en ligne vérifiés.
- Un contexte Chromium séparé bloque `localStorage` et `sessionStorage` :
  l'avertissement est affiché et le client termine son initialisation.
- Electron réel en mode source, profil temporaire et réseau bloqué : rendu 3D,
  jeu solo, injection d'une erreur de `flush`, dialogue de fermeture avec choix
  rester, puis sauvegarde réussie et reprise après redémarrage vérifiés. Les
  ressources ont été préparées à nouveau après la dernière correction.
- Trois tests supplémentaires du client préparé passent : ressources locales,
  isolation des fichiers, transmission contrôlée des requêtes et repères de
  cartes. Le Worker D1 passe aussi son contrôle sur SQLite local.
- Dix pilotes existants de transport, reconnexion, polling, menus et reprise
  solo, tactile, orientation, navigation et contrats endgame réussissent.
- 16 tests supplémentaires de livraison et frontière client/moteur passent
  (certains recouvrent la sélection de 40 tests ci-dessus ; ne pas additionner
  ces nombres comme des tests tous distincts).
- Ruff sur `jeuxRPG/`, syntaxe JavaScript et `git diff --check` réussissent.
  Les cartes éditables et leur export n'ont aucun diff.

Les pilotes reproductibles sont `test/e2e/browser/verify_solo_browser.cjs` et
`test/e2e/browser/verify_desktop.cjs`. Ils utilisent leurs propres contextes/profils.
Le Chromium attendu par la version locale de Playwright était absent ; le
headless shell 1248 déjà installé a été fourni explicitement à `chromium.launch`
pour cette vérification. Le test Electron porte sur les sources préparées,
pas sur les exécutables déjà distribués. Aucun APK ou portable n'est reconstruit,
aucune publication ni modification distante n'est effectuée.

Les pistes M01 à M04 restent des travaux distincts : aucune migration D1,
refonte transactionnelle, modification de sauvegarde ou correction automatique
des 232 diagnostics historiques n'est mélangée à ces corrections. Les tests
graphiques complets du Builder et toute la suite Python ne sont pas requis par
les changements JavaScript présents ; leur réussite intégrale n'est pas affirmée.

## Corrections complémentaires du 25 novembre 2026

Cette intervention complète les corrections F01 à F07 ci-dessus.

### Combat et statistiques

`Advantage.get_resilience()` renvoyait les faiblesses ; l'égalité comparait les
retours de `list.sort()`. Les résistances retournées et la comparaison des
profils sont corrigées, avec des tests sur les trois types de dégâts et les
représentations objet/dictionnaire. La construction et la lecture des objets
de protection temporaire sont également corrigées.

L'Endurance actuelle, buffs et équipement compris, garde sa courbe et son
plafond historiques de 90 %. Les tests couvrent le cumul des protections,
l'expiration du buff, l'absence de soin par réduction excessive et la
cohérence entre prévisualisation et perte réelle de PV. La correction modifie
le résultat historique du Chevalier dans la Tour facile : le scénario de
graine 0 atteint désormais l'étage 50 ; son ancienne attente est remplacée.
Les tables de progression et les coefficients d'équilibrage restent identiques.

### Récupération solo

Les écritures IndexedDB conservent atomiquement une copie précédente. Les
imports passent par une nouvelle instance du moteur, avec contrôle de taille,
intégrité SQLite, relations et migrations de schéma avant remplacement. Une
version plus récente est refusée. Les données principales illisibles sont
conservées séparément lors d'une récupération depuis la copie précédente.

Les commandes d'export, import et restauration sont disponibles dans le menu
des personnages ; l'import reste accessible à l'accueil. L'export capture
aussi la progression en mémoire si IndexedDB refuse une écriture. Electron
autorise uniquement les exports locaux bornés avec dialogue d'enregistrement.
Android utilise le sélecteur de documents système, sans ouvrir l'accès du
WebView aux fichiers de l'appareil.

### Mesures et maintenance

- M01 : [mesure réelle D1](audit-20261125/d1-load.json) sur un nouveau Worker et
  une nouvelle base dédiés. Une aventure répond en environ 1,2 s au p95 sur
  trois opérations ; les deux rafales de 40 requêtes sur quatre coordinateurs
  produisent 39 à 40 dépassements du délai client de 30 s. Les snapshots
  approchent 1,9 Mo. Les 40 personnages sont relus depuis D1 après l'essai et
  la base fictive est nettoyée. Le poste local partagé et son réseau font
  partie de cette mesure ; la capacité Vercel/WebSocket reste à valider.
- M02 : export/import, copie précédente et récupération ajoutés ; le format
  SQLite des sauvegardes et ses migrations existantes sont conservés.
- M03 : les 232 diagnostics historiques des scripts/tests sont supprimés.
  Les expressions des affectations inutilisées restent évaluées ; les
  imports nécessitant une configuration de catalogue sont chargés au bon
  point d'entrée. Le lint et le formatage de la CI couvrent maintenant tout
  `jeuxRPG scripts test`.
- M04 : les vues des personnages et du bestiaire sont extraites dans des
  fonctions dédiées ; la préparation des fixtures du pilote de charge est
  séparée de son exécution. Les API des réponses sont conservées.

### Vérifications et limites

- Suite Python finale : **2 239 réussites, 8 tests ignorés**, un avertissement
  de dépréciation Starlette/httpx déjà présent.
- 24 tests JavaScript ciblés et deux contrats des ressources desktop réussis.
- Chromium et Electron réels : export/import depuis l'interface, refus d'un
  import invalide, sauvegarde, fermeture et reprise vérifiés sur profils isolés.
- Worker Pyodide réel : restauration, export, protection de la copie précédente,
  corruption, version future et export de secours après refus d'écriture vérifiés.
- Ruff, formatage des 399 fichiers Python concernés, compilation Python et
  budget de qualité réussis. Le pilote SQLite de charge remanié passe aussi
  un essai de quatre clients, douze états et deux déplacements, sans erreur.
- Android : pont JavaScript testé et classe Java compilée contre Android 35
  et AndroidX WebKit 1.14.0. Le téléchargement du plugin Gradle n'a pas abouti
  dans l'environnement de vérification ; aucun APK n'est reconstruit et aucun
  essai du sélecteur de fichiers sur appareil n'est affirmé.

Les ressources desktop et Android sont préparées depuis les sources finales.
Les cartes éditables et exportées n'ont aucun diff. Les exécutables distribués
ne sont pas reconstruits. La publication distante concerne exclusivement le
nouveau Worker de charge, lié à sa base isolée ; le jeu de production et les
42 comptes présents dans l'ancienne cible de test ne sont pas modifiés.
