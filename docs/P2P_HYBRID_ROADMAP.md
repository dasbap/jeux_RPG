# Feuille de route — P2P hybride

Dernière mise à jour : 7 décembre 2026  
Branche de travail : `rpg/p2p-hybrid-audit`  
PR de référence : [#112](https://github.com/dasbap/jeux_RPG/pull/112)

## État de départ

Le prototype local dispose d'un `P2PHostRuntime`, d'un SharedWorker Pyodide et d'un test de deux clients partageant une session. Un client peut reprendre sa connexion sur un nouveau port tant que le même worker reste vivant, avec un jeton aléatoire de reprise de 256 bits. Les jetons internes du moteur ne sont pas transmis au navigateur.

La CI complète du commit `698215510cebae4338af99d80d8df242ac32b2c9` est verte :
- Tests du moteur et du POC
- Client Windows
- Lint et syntaxe
- Installation et lancement
- Performance du moteur

La tâche 1.1 (cycle de vie) est terminée et l'issue #113 est clôturée. Le prototype 1.2 remplace la base mémoire du SharedWorker par SQLite fichier-backed sur IDBFS. Le test Node/Pyodide restaure la base dans un nouveau contexte worker ; la CI du HEAD actuel reste à confirmer. La reprise durable 1.3 vient d'être implémentée : empreinte du jeton en base, expiration de 30 jours, révocation, rotation et remplacement du jeton interne. Ses tests doivent encore passer la CI.

## Ordre d'exécution

Les estimations sont des charges de travail indicatives, pas des dates calendaires garanties. Chaque étape est terminée uniquement après ses critères d'acceptation et une CI complète verte.

| Ordre | Sujet | Estimation | Dépendance | Suivi |
|---|---|---:|---|---|
| 1 | Cycle de vie de l'hôte local | 0,5–1 j | Aucune | **Terminé** — [Issue #113](https://github.com/dasbap/jeux_RPG/issues/113) |
| 2 | Étude et prototype de persistance navigateur | 2–4 j | #113 | **Prototype et tests Chromium/Firefox présents, validation quota/migrations partielle** — [Issue #114](https://github.com/dasbap/jeux_RPG/issues/114) |
| 3 | Reprise durable et rotation des jetons | 2–3 j | #114 | **Implémentation et scénarios de reprise présents, CI du HEAD à confirmer** — [Issue #115](https://github.com/dasbap/jeux_RPG/issues/115) |
| 4 | Parité des commandes métier | 2–4 j | #113, progression possible en parallèle de #114 | **Couverture des familles principales ajoutée, matrice de parité complète à valider** — [Issue #116](https://github.com/dasbap/jeux_RPG/issues/116) |
| 5 | Pannes, concurrence et reprise | 2–3 j | #114, #115, #116 | **Concurrence, corruption isolée et récupération testées ; quota/crash/charge à compléter** — [Issue #117](https://github.com/dasbap/jeux_RPG/issues/117) |
| 6 | ADR WebRTC et modèle d'autorité | 2–3 j | #114 à #117 | **Différé après la phase 1** — [Issue #118](https://github.com/dasbap/jeux_RPG/issues/118) |

## Jalons et critères de passage

### Jalon A — Hôte local fiable
- Fermeture idempotente et erreurs contrôlées après fermeture.
- Aucune exception SQLite brute renvoyée au client.
- Tests nominaux et de fermeture.

### Jalon B — État durable
- Choix technique vérifié sur les navigateurs cibles.
- Preuve automatisée de persistance après fermeture et réouverture.
- Transactions, migrations et quotas documentés.

### Jalon C — Reprise sécurisée
- Reprise après redémarrage complet.
- Jetons stockés sous forme d'empreintes, expirables, révocables et renouvelables.
- Tests de jeton invalide, expiré et révoqué.

### Jalon D — Parité et robustesse
- Matrice de commandes déplacement, combat, inventaire et économie.
- Vérification des événements, révisions, RNG et effets persistés.
- Tests de concurrence, rejeu, perte de worker et corruption.

### Jalon E — Décision réseau
- ADR sur WebRTC, signalisation, ICE/STUN/TURN, NAT, identité et autorité.
- Modèle anti split-brain avec epoch/bail et scénario de failover.
- Go/no-go explicite avant tout transport réel.

## Règles non négociables

1. Ne pas supprimer, ignorer ou transformer un test bloquant en test optionnel pour obtenir une CI verte.
2. Les tests Tkinter restent exécutés par le Builder Windows ; si `init.tcl` manque, corriger l'environnement ou le problème d'installation, pas le test.
3. Ne pas dupliquer les règles métier dans JavaScript : le moteur reste l'autorité de simulation.
4. Ne pas introduire WebRTC, ICE/TURN ou une élection d'hôte avant la validation des jalons A à D.
5. Conserver le déploiement Vercel de production manuel uniquement.
6. Ne pas fusionner la PR #112 automatiquement ; la décision de fusion reste distincte de la validation technique.

## État de la phase 1 au 7 décembre 2026

La tâche 1.1 (#113) est clôturée. Les tests de reprise après redémarrage complet et de rotation des jetons sont maintenant ajoutés, ainsi que des tests P2P de duel, déplacement, inventaire, économie PNJ, artisanat et équipement. Un test vérifie aussi qu'une session corrompue ne bloque pas la lecture d'une autre session. La première CI a révélé deux assertions de test erronées, corrigées sur le HEAD `267270bc1ec45fada00670b6ae146597b26c2764`. Une nouvelle CI complète est en cours sur les modifications suivantes ; aucun test n'a été désactivé.

La phase 1 reste ouverte : la couverture initiale P2P comprend maintenant déplacement, inventaire, achat/vente, artisanat et équipement, ainsi qu'un test d'isolation après corruption d'une session. Restent les scénarios tactiques, les échanges entre comptes, l'économie du monde vivant, la comparaison systématique des événements/RNG/effets persistés, les tests multi-sessions concurrentes et l'interruption pendant la synchronisation. Le choix IDBFS reste provisoire tant que les quotas et navigateurs cibles n'ont pas été testés.

## Prochaine action immédiate

Obtenir une CI complète verte sur le HEAD, corriger les éventuels échecs sans neutraliser de tests, puis terminer les matrices de parité (#116) et de panne/concurrence (#117). Ne pas commencer l'ADR WebRTC (#118) avant la sortie de phase 1.

## Mise à jour — 7 décembre 2026

La couverture P2P comprend maintenant une frappe tactique avec refus hors portée et contrôle de l'état SQLite, des événements et des révisions ; le refus d'un échange entre clients locaux sans comptes ; une contribution au monde vivant avec contrôle des mutations joueur/ville ; et la progression simultanée de deux sessions indépendantes. Le SharedWorker active maintenant le monde vivant. Le test IDBFS vérifie qu'un échec de synchronisation suivi d'un nouveau runtime ne restaure pas une inscription non confirmée.

Ces ajouts sont présents sur le HEAD `908d002df1d1cf2012266d7a3f87cee723e2db3f`. La CI complète est en cours. La phase 1 reste ouverte tant que la CI complète n'est pas verte et que les limites de quota, de latence et de compatibilité navigateur ne sont pas mesurées/documentées.


## Mise à jour — 8 décembre 2026

Le P2P refuse désormais atomiquement les inscriptions concurrentes portant le même identifiant client. Le test navigateur exerce deux clients simultanés, vérifie les mutations et événements partagés, puis redémarre le worker et reprend les deux identités. Chromium et Firefox sont ciblés ; les latences et estimations de stockage sont journalisées. Un test protège également une base hôte corrompue contre une réinitialisation silencieuse.

La phase 1 reste ouverte tant que la CI complète du HEAD n'est pas verte et que les limites restantes (quota sous pression, Safari, interruption au milieu d'une écriture SQLite, migrations transactionnelles et parité exhaustive des commandes) ne sont pas traitées ou explicitement bornées.

## Mise à jour — 8 décembre 2026, couverture additionnelle avant validation

Le workflow CI ajoute désormais le parcours de persistance SharedWorker sous WebKit en plus de Chromium et Firefox. Un scénario de charge déterministe couvre six sessions indépendantes et douze clients avec créations, adhésions, démarrages et attaques concurrentes. L'inventaire d'authentification construit des paramètres valides pour chaque commande avant de vérifier le refus des clients non enregistrés.

Ces ajouts sont du code et des scénarios de validation, pas des résultats de test. La phase 1 ne sera déclarée terminée qu'après exécution complète de la CI sur un SHA unique et traitement de tout échec sans neutralisation de tests. Safari natif, les quotas réellement épuisés et l'interruption physique au milieu d'une écriture SQLite restent des limites explicites.


## Mise à jour — 9 décembre 2026

La CI complète est verte sur le commit `63e37bf889e3163babcb92bab14d54ff605a0a3e` : tests Python 3.11/3.12/3.13, Builder Windows, UI navigateur, D1 Worker, lint, packaging, dépendances Windows et benchmarks. Le test de rollback de migration a été corrigé puis validé sur ce SHA.

L'issue #115 (reprise durable et rotation des jetons) est clôturée. Les issues #114, #116 et #117 restent ouvertes :
- #114 : le test WebKit Linux ne remplace pas Safari natif et le quota réel du navigateur n'est pas épuisé artificiellement.
- #116 : la parité nominale/refusée et les comparaisons systématiques événements/RNG/effets persistés doivent encore couvrir les familles métier restantes.
- #117 : le test de charge six sessions/douze clients est désormais exécuté dans la CI verte ; les scénarios de panne physique et d'éviction réelle restent à borner.

La phase 1 n'est pas déclarée terminée. L'ADR WebRTC (#118) reste différé.

## Mise à jour — 9 décembre 2026, fin de l'implémentation avant campagne de tests

La couche de simulation est désormais injectable depuis GameService et P2PHostRuntime, tout en conservant tutorial comme adaptateur de règles historique par défaut. Les transitions isolent leur état d'entrée, conservent les métadonnées et appliquent des règles strictes de progression des ticks. Les commandes d'aventure passent par SQLiteSimulationStore au lieu de réécrire directement l'état et la révision.

L'adaptateur SQLite garantit maintenant l'atomicité du snapshot et de la révision, ainsi que l'atomicité des lots d'événements. Les commandes tactiques move/attack/hold et unit_skill sont présentes dans le moteur ; les scénarios ajoutés couvrent les ordres valides, les refus et les effets persistés.

Les tests ciblés correspondants sont ajoutés, mais la campagne de validation globale doit être exécutée après cette passe d'implémentation. Les issues #114, #116 et #117 restent ouvertes ; aucun résultat de CI ou de navigateur n'est anticipé. Aucun test n'est neutralisé. WebRTC (#118) reste différé.


## Sortie d'implémentation de la phase 1 — 9 décembre 2026

Les composants fonctionnels prévus pour la phase 1 sont implémentés : hôte local, stockage IDBFS, reprise durable, injection des règles de simulation, adaptateur SQLite transactionnel, commandes d'aventure et commandes tactiques existantes (déplacements, ordres d'unités, compétences), ainsi que les mécanismes de concurrence et de récupération après erreurs contrôlées. Les règles métier restent dans le service Python autoritaire ; le worker JavaScript ne les duplique pas.

La capture D1/Turso a été corrigée pour ne pas écarter une session explicitement marquée dirty lorsque sa signature de progression est inchangée. Le test des patrouilles de garde avait détecté cette perte de lot durable.

**Il ne reste que la validation** : exécuter la matrice exhaustive des commandes et refus, comparer systématiquement réponses, événements, RNG, révisions et données persistées, vérifier les scénarios de panne navigateur, puis obtenir une CI complète verte sur un même SHA. Les quotas réellement saturés, les coupures physiques arbitraires et Safari natif sont des validations d'environnement à documenter ; aucun résultat n'est présumé. Ne pas commencer la phase WebRTC (#118) avant la clôture validée de la phase 1.

## Revalidation du HEAD — 14 décembre 2026

- HEAD de branche contrôlé : `8a14001da6a487037b6671507f49159e5bb61db2`.
- Les cinq workflows associés à ce SHA sont verts : tests du moteur et du POC, client Windows, performance du moteur, lint/syntaxe, installation/lancement.
- Cette CI valide les modifications présentes sur ce SHA, mais ne clôt pas la phase 2 : l'audit des frontières SQLite/services/runtime/configuration et les mesures CPU par tick/session sur plusieurs tailles de charge restent à produire.
- Le benchmark natif/Pyodide actuel est reproductible et valide le scénario terrain à deux clients ; il ne suffit pas à démontrer le comportement lorsque le nombre de sessions et d'entités augmente.
- Aucun WebRTC, transport réseau, bascule d'autorité ou déploiement de production n'est activé. La phase 3 reste bloquée jusqu'à la validation formelle de la phase 2.
