# Architecture et état actuel

Référence d’exploitation mise à jour le 19 novembre 2026. Les rapports d’audit
datés décrivent leurs anciennes révisions ; ils ne remplacent pas ce document.

Ce document décrit l’architecture et les paramètres versionnés. Il ne certifie pas
l’état des déploiements actifs ni la disponibilité publique du service ; consulter
la procédure Vercel et vérifier le tableau de bord externe pour ces états.

## Modes d’exécution

| Mode | Interface et moteur | Persistance |
| --- | --- | --- |
| Production multijoueur | HTML/JavaScript, FastAPI/ASGI Python sur Vercel, WebSocket `/api/ws` et HTTP | Cloudflare D1 via un Worker privé ; SQLite en RAM pendant la simulation |
| Serveur local | Même moteur Python, serveur HTTP local | Fichier SQLite local |
| Solo hors ligne | Interface embarquée, moteur Python exécuté dans le navigateur avec Pyodide | Sauvegarde locale du client, sans accès D1 ni Redis |
| Jeu CLI | Terminal, moteur d'aventure Python `jeuxRPG.cli` sélectionné par `main.py` | Fichier JSON d'aventure, séparé de SQLite multijoueur |

## Jeu en ligne de commande

`python main.py --interactive` lance le moteur d'aventure dans le terminal. `main.py` ne sélectionne ce moteur que si les arguments contiennent l'un des sélecteurs `--battles`, `--floors`, `--interactive`, `--mode`, `--world-save`, `--ticks` ou `--save`. `python main.py` sans ces options démarre le serveur web local. `python -m jeuxRPG.cli` n'est pas un point d'entrée exécutable : le module définit `main()` sans bloc d'appel `__main__`, et aucun script console CLI n'est déclaré dans `pyproject.toml`.

La progression CLI est enregistrée dans un fichier JSON d'aventure, distinct de la base multijoueur. Les options `--class`, `--name`, `--seed`, `--resources`, `--interval`, `--json` et `--no-auto-craft` peuvent accompagner un sélecteur reconnu par `main.py`.

La production a basculé de Turso vers **Cloudflare D1 le 6 novembre 2026**.
Le 13 novembre, le [healthcheck public](https://jeux-rpg.vercel.app/health)
renvoie `status=ok` et `database_backend=d1`. La variable de l’environnement
GitHub `production` est également `RPG_DATABASE_BACKEND=d1`.
Les preuves du transfert sont dans [D1_PRODUCTION.md](D1_PRODUCTION.md).

Le contenu des cartes, PNJ, dialogues, quêtes, équipements et réglages de jeu
provient du Builder. Le projet éditable est dans `projects/authored` et son
export embarqué dans `jeuxRPG/maps`. Voir le [guide du Builder](BUILDER_GUIDE.md).

Une aventure authentifiée peut être [téléchargée pour jouer en solo](TRANSFERT_ONLINE_SOLO.md).
La copie est personnelle et indépendante ; aucun import de sauvegarde locale vers
le monde multijoueur n'est accepté.

Le [cycle jour/nuit](JOUR_NUIT.md) utilise l'horloge persistée du moteur.
La portée de vision, le filtrage des cibles et le contrôle des attaques sont
autoritaires ; le client applique l'éclairage et le masque de visibilité reçus.

## Migration P2P hybride

L'audit initial du runtime actuel et le plan de migration vers un hôte joueur élu sont décrits dans [P2P_HYBRID_MIGRATION.md](P2P_HYBRID_MIGRATION.md). Ce document distingue les faits observés au SHA audité des composants encore à concevoir ; il ne signifie pas que WebRTC, TURN ou l'élection d'hôte sont implémentés. La [checklist détaillée de l'audit](P2P_HYBRID_AUDIT_CHECKLIST.md) suit les mutations, les ticks, la persistance, les tests de référence et les points encore ouverts. La [checklist de normalisation P2P](P2P_HYBRID_NORMALISATION_CHECKLIST.md) couvre la confidentialité des connaissances personnelles, les relations entre factions, la confiance des PNJ et la circulation des nouvelles.

## Simulation, coordination et sauvegardes

Le mode Vercel `d1` recharge l'état partagé depuis D1 à chaque opération,
simule en SQLite en mémoire puis confirme les modifications par comparaison
atomique de version dans D1. Un conflit provoque un rechargement et une reprise
avec le même identifiant de commande. Le chat, les présences, les limites et
les états de combat sont persistés avant la réponse, y compris les positions
qui n'étaient pas des checkpoints de progression. Ce mode n'utilise pas Redis
et ne dépend pas d'un processus persistant sur Render.

Le mode historique `distributed`, conservé comme option de compatibilité,
utilisait Redis pour l'élection et le relais entre instances. Les mesures et
audits de cette ancienne architecture ne décrivent pas le mode transactionnel.

Le moteur persistant historique charge D1 à sa prise de rôle et enregistre les lots de changements
via `jeuxRPG/multiplayer/d1_client.py` et `cloudflare/d1-worker.mjs`.
Le Worker authentifie les appels serveur, applique les lots atomiques et refuse
les générations de moteur périmées. Les lectures d’état du propriétaire sont
servies en RAM ; elles n’interrogent pas D1 à chaque rafraîchissement.

Dans le moteur persistant historique, la capture planifie normalement une sauvegarde après cinq secondes. Ce délai
ne garantit pas une perte maximale de cinq secondes : une panne peut retarder
la persistance, et les changements uniquement en RAM peuvent être perdus.
Voir [realtime.md](realtime.md) pour les conditions de reprise.

Turso est l’ancien backend et une source de récupération verrouillée.
Son adaptateur et ses outils d’export restent disponibles. Une panne D1 ne
déclenche aucun retour automatique vers Turso. Après des écritures sur D1,
réactiver l’ancienne base sans reprendre ces écritures perdrait la progression.
La compatibilité historique du code sélectionne encore Turso si
`RPG_DATABASE_BACKEND` est absent : la valeur `d1` doit rester explicite en
production et dans toute préproduction D1.

## Capacité et fréquence des états

Le Builder configure actuellement `rules.social.realm_capacity` à **40 joueurs
actifs par serveur logique**. Les WebSockets sont aussi plafonnés par instance
de transport avec cette valeur. Ce sont deux contrôles distincts ; le plafond
des sockets d’une instance n’est pas un compteur global de toutes les instances.
La publication utilise un serveur logique (`RPG_RUNTIME_REALMS=1`).

Le tick de simulation est programmé toutes les 200 ms. Sur le propriétaire,
la diffusion périodique des états est programmée toutes les 150 ms jusqu’à
quatre présences, 500 ms jusqu’à seize, puis une seconde. Les relais restent
à une seconde. Ces intervalles ne garantissent pas la latence sous charge.
Les commandes reçoivent leur réponse dès leur traitement ; les autres joueurs
peuvent attendre la prochaine diffusion pour voir le changement.

## Mesures disponibles et limites

Le [rapport du 11 octobre](audit-20261011/load-40-180s.json) contient un essai
local de 40 utilisateurs pendant 180,59 secondes : 20 sessions de combat
indépendantes et 20 en ville, 7 200 lectures d’état et 900 déplacements,
aucune erreur, latence au 95e percentile de 206,01 ms.

Cet essai utilise HTTP et SQLite local, à une ancienne révision. Il ne mesure
ni 40 WebSockets sur Vercel/Redis/D1, ni 40 joueurs dans un combat commun.
Les recettes D1 réelles prouvent le transfert et la reprise documentés ; elles
ne constituent pas une mesure de charge à 40 joueurs.

Le [contrôle du 25 novembre 2026](audit-20261125/d1-load.json) mesure également
le moteur transactionnel actuel depuis le poste local vers un Worker/D1 réel
et dédié : quarante aventures, quatre coordinateurs indépendants, une rafale
de lectures et commandes avec un délai client de trente secondes. Les
snapshots approchent 1,9 Mo et les requêtes dépassent ce délai. La reprise des
quarante personnages depuis D1 et le nettoyage de la base fictive sont vérifiés.
Le réseau local et les autres validations du poste font partie de cette mesure ;
elle ne représente pas une recette Vercel avec quarante navigateurs.

La capacité de production à 40 joueurs reste donc à mesurer sur la version
actuelle : délai action → affichage chez les autres clients, erreurs,
reconnexions, perte du propriétaire, temps de sauvegarde et consommation des
services Vercel, Redis, Workers et D1. Les tests locaux et les quotas théoriques
ne garantissent pas à eux seuls cette capacité.

## Branches et documentation

Le [relevé de l'état documentaire](ETAT_DOCUMENTATION.md) distingue les rapports historiques, les preuves attachées à un SHA et l'état courant des branches. Il est daté et doit être recalculé après chaque fusion ou publication ; il ne remplace pas les vérifications du code.

`master` contient les changements intégrés ; `prod` désigne la version publiée.
Une modification de `master` ne publie pas automatiquement le site. Le workflow
de publication cible `prod`. Les anciens travaux ont des tags d’archive ; les
branches de migration citées dans les rapports historiques ne sont plus actives.

- [Déploiement et variables](VERCEL.md)
- [Temps réel et sauvegardes](realtime.md)
- [Bascule D1 de production](D1_PRODUCTION.md)
- [Adaptation D1 réalisée](CLOUDFLARE_D1_MIGRATION.md)
- [Worker et outils de recette](../cloudflare/README.md)
