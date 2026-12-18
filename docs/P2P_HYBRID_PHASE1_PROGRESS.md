# Phase 1 P2P hybride — extraction du moteur et prototype local

**Branche :** `rpg/p2p-hybrid-audit`  
**PR :** [#112](https://github.com/dasbap/jeux_RPG/pull/112)

Cette phase prépare un moteur de simulation indépendant du transport. Elle ne bascule pas encore l'autorité des sessions vers un joueur et n'introduit pas WebRTC.

## 1. Contrats indépendants

- [x] `SimulationState` porte session, révision, tick logique, horloge de jeu et données métier.
- [x] `Command` représente une intention identifiée sans dépendance HTTP/WebSocket.
- [x] `Event` représente un événement séquencé par session.
- [x] `TickContext` injecte l'horloge, le delta et la source aléatoire.
- [x] `PersistencePort` définit le chargement, l'enregistrement et l'ajout d'événements.
- [x] Tests de validation des identifiants, compteurs, mappings et valeurs temporelles finies.

## 2. Adaptation de GameService

- [x] `GameService.command` authentifie et valide la commande avant de construire un `Command`.
- [x] `GameService` délègue l'exécution des commandes d'aventure à `SimulationEngine.execute_command`.
- [x] `GameService.tick` passe par `SimulationEngine` et un `TickContext`.
- [x] Les événements de session passent par des objets `Event`.
- [x] Le runtime historique conserve ses transactions et son ordre d'exécution.
- [ ] Valider tous les chemins de commande et les sessions multi-joueurs dans la CI complète.

## 3. Extraction progressive de SQLite

- [x] Ajouter `SQLiteSimulationStore` comme adaptateur du port de persistance.
- [x] Extraire le chargement et l'enregistrement de l'état de tutoriel.
- [x] Extraire l'ajout et la rétention des événements de session.
- [x] Refuser les écritures sur une révision périmée.
- [ ] Extraire les autres familles métier sans déplacer les contrôles d'identité et d'autorisation.
- [ ] Établir des adaptateurs de persistance alternatifs avant toute suppression de l'ancien chemin.

La première famille extraite est l'avancement de l'aventure via `tutorial.advance`. Les patrouilles de gardes restent coordonnées par l'adaptateur de service car elles ont des effets sur le monde persistant.

## 4. Équivalence et parité des commandes

- [x] Test de caractérisation comparant l'ancien appel direct à `tutorial.advance` et le nouveau `SimulationEngine`.
- [x] Comparaison de l'état complet, des messages et de l'état RNG.
- [x] Refus des ticks non monotones et des horloges qui reculent.
- [x] Tests P2P du cycle duel, de l'idempotence, du conflit de request_id et du refus d'un client non authentifié.
- [x] Tests P2P des commandes de déplacement, d'inventaire et d'achat/vente avec vérification de l'état SQLite.
- [x] Ajouter un scénario P2P initial d'artisanat, déséquipement et rééquipement avec contrôle de l'inventaire et de l'équipement persistés.
- [ ] Ajouter les scénarios de parité manquants pour combat tactique, échanges entre comptes et économie du monde vivant.
- [ ] Comparer les résultats autoritaires, événements, révisions, RNG et effets persistés pour chaque famille.
- [ ] Obtenir une CI complète verte sur le SHA final de cette phase.

## 5. Runtime hôte Pyodide

- [x] Ajouter `P2PHostRuntime`, isolé dans une base SQLite.
- [x] Conserver les jetons d'authentification internes dans le runtime hôte ; ils ne sont pas renvoyés aux clients locaux.
- [x] Ajouter un SharedWorker Pyodide utilisant l'archive du moteur existante.
- [x] Sérialiser les mutations reçues des ports clients sur une file unique.
- [x] Ajouter la route statique du worker et sa politique CSP.
- [x] Deux clients locaux partagent une session et voient les mêmes révisions et événements.
- [x] La reconnexion sur un nouveau port est couverte.
- [x] Fermeture idempotente et erreurs contrôlées après fermeture.

## 5.1 Persistance navigateur et reprise durable

- [x] SQLite fichier-backed avec journal `DELETE` et synchronisation `FULL` ; `:memory:` reste le défaut.
- [x] Monter IDBFS dans le SharedWorker, restaurer IndexedDB avant l'ouverture de SQLite et synchroniser après les mutations validées.
- [x] Refuser les requêtes lorsque la synchronisation durable échoue, en passant le runtime en état dégradé.
- [x] Persister l'identifiant client, le joueur associé, l'empreinte SHA-256 du jeton de reprise, son expiration et son état de révocation.
- [x] Révoquer les jetons et les renouveler à chaque reprise.
- [x] Remplacer le jeton interne du joueur après reprise ; il n'est jamais communiqué au navigateur.
- [x] Ajouter les tests de jeton invalide, expiré, révoqué et réutilisé après rotation.
- [x] Étendre le test SharedWorker pour reprendre une session après création d'un nouveau runtime Pyodide et restauration IDBFS.
- [ ] Valider la CI complète sur le SHA final.
- [ ] Tester une interruption brutale pendant `syncfs` et une base SQLite incomplète.
- [ ] Mesurer quotas, latence, migrations et compatibilité des navigateurs cibles (Chromium, Firefox et Safari).
- [ ] Documenter les limites transactionnelles de la synchronisation IDBFS.

Le jeton de reprise a une durée de validité de 30 jours. Il est stocké sous forme d'empreinte, renouvelé lors d'une reprise réussie et invalidé par rotation ou révocation.

## 6. Deux clients locaux avant WebRTC

- [x] Deux ports clients sur un même SharedWorker.
- [x] Deux joueurs distincts, création et adhésion à une session.
- [x] Démarrage, commande de jeu et état partagé.
- [x] Reconnexion sur un nouveau port avec un jeton de reprise aléatoire de 256 bits.
- [x] Reprise après redémarrage complet du worker et création d'un nouveau runtime Pyodide.
- [x] Refus d'un jeton invalide et refus de réutilisation d'un ancien jeton après rotation.
- [x] Échec de synchronisation simulé : le worker refuse ensuite les requêtes.
- [x] Ajouter les tests de commandes simultanées dans un duel et de rejeu concurrent d'un même request_id.
- [x] Tester l'isolation d'une corruption JSON dans une session face à la lecture d'une autre session indépendante.
- [x] Tester la progression concurrente de plusieurs sessions indépendantes.
- [x] Tester l'interruption de synchronisation, la reprise après redémarrage et le rejeu idempotent après accusé perdu.

Ce prototype valide plusieurs clients locaux connectés à un hôte partagé dans un même navigateur. Il ne valide ni une connexion réseau entre machines, ni l'élection d'un hôte, ni la réplication P2P.

## Invariants conservés

- Les clients envoient des intentions ; ils ne valident pas les règles métier.
- L'authentification, les permissions et la validation restent dans `GameService`.
- Le snapshot `jeux-rpg-simulation` v1 reste `backend_only` ; il n'est pas exposé aux clients.
- Le runtime D1 conserve ses transactions et son fencing.
- Aucun test n'est ignoré, neutralisé ou transformé en succès artificiel.
- Les tests Tk Windows restent bloquants tant que l'environnement Tcl/Tk Windows ne fournit pas `init.tcl`.
- Le déploiement Vercel de production reste manuel (`workflow_dispatch`).
- La PR #112 reste ouverte et non fusionnée.

## Validation complémentaire — 8 décembre 2026

Le test des migrations de schéma couvre maintenant l'échec au milieu d'un script : une table créée avant l'instruction invalide doit être annulée, la version de schéma doit rester à zéro et la connexion doit sortir de toute transaction ouverte. Cela vérifie le rollback atomique du mécanisme SQLite existant.

Le SharedWorker distingue désormais une erreur IndexedDB nommée `QuotaExceededError` des autres erreurs de persistance. Le client reçoit `storage_quota_exceeded` avec une explication exploitable ; le runtime reste en état dégradé et refuse les opérations suivantes. Le test Node/Pyodide injecte cette panne et vérifie le refus persistant. Ce test simule le signal d'épuisement du quota ; il ne remplace pas un test d'épuisement réel dans un navigateur.

## État de validation

Les cases décrivent les tests et changements ajoutés, pas leur réussite en CI. Les tests de reprise durable, de parité métier, de concurrence multi-sessions, de corruption isolée et de récupération après accusé de synchronisation perdu sont présents. Un test de concurrence supplémentaire garantit qu'un identifiant client local ne peut être enregistré qu'une seule fois et que le rejet est atomique. Le test navigateur utilise maintenant deux pages clientes réelles dans Chromium et Firefox, vérifie les mutations partagées, ferme les deux ports, redémarre le worker puis reprend les deux clients. Les latences de création/reprise et les estimations de quota/usage sont journalisées. La CI complète du nouveau HEAD reste à valider ; aucun test n'a été ignoré ou neutralisé. Restent notamment les mesures de quotas sous pression, Safari, l'interruption au milieu d'une écriture SQLite et la preuve de migrations transactionnelles.

## Mise à jour — 7 décembre 2026, couverture complémentaire

Le test P2P de combat tactique vérifie maintenant le refus hors portée sans mutation SQLite, puis les dégâts, l'événement et la révision après une frappe valide. La matrice P2P inclut aussi le refus explicite d'un échange entre deux clients locaux non associés à des comptes, et une contribution au monde vivant qui vérifie en une commande la dépense du joueur, les réserves de la ville, le checkpoint, l'événement et la révision. Le SharedWorker du navigateur active désormais le monde vivant.

Un test supplémentaire fait progresser deux sessions indépendantes en parallèle. Le parcours IDBFS simule un échec de synchronisation, redémarre un runtime Pyodide distinct et vérifie que l'inscription non confirmée n'a pas été persistée. Ces scénarios sont ajoutés sur le HEAD `908d002df1d1cf2012266d7a3f87cee723e2db3f` ; la CI complète est en cours. Aucun test n'a été ignoré ou neutralisé.

Restent à valider avant clôture : CI complète verte sur un même SHA, couverture nominale/refusée plus systématique des commandes, mesure des quotas/latences IDBFS et compatibilité navigateur au-delà du test Node/Pyodide.


## Mise à jour — 8 décembre 2026, robustesse et navigateur réel

L'enregistrement d'un client P2P vérifie maintenant l'unicité de son identifiant à l'intérieur de la transaction SQLite. Un test concurrent vérifie qu'une seule inscription est validée, que l'autre reçoit un refus métier et qu'aucun joueur orphelin n'est créé. Un autre test vérifie qu'une base fichier-backed corrompue est rejetée sans être réinitialisée ni écrasée.

Le test navigateur P2P a été étendu : deux pages réelles partagent un même SharedWorker, créent et rejoignent une session, exécutent une commande et observent la même révision. Après fermeture des deux ports et création d'un nouveau SharedWorker, les deux clients reprennent leur session avec rotation de jeton. Le parcours est lancé sous Chromium et Firefox. Les durées de création/reprise et les estimations de quota/usage sont émises dans les logs CI.

Ces changements sont implémentés sur le HEAD courant. Ils ne valent pas validation avant la fin de la CI complète. Les quotas sous pression, Safari, l'interruption au milieu d'une écriture SQLite et les migrations transactionnelles restent des critères ouverts.

## Mise à jour — 8 décembre 2026, couverture WebKit et charge multi-sessions

Le test de persistance navigateur accepte maintenant Chromium, Firefox et WebKit. Le workflow installe WebKit et exécute le même parcours de deux clients, mutation partagée, fermeture du worker et reprise durable dans ce moteur. Le test relève également l'état de persistance exposé par StorageManager lorsqu'il est disponible. Cela ajoute une validation du moteur WebKit, sans prétendre remplacer une validation sur Safari macOS/iOS.

Un scénario de charge déterministe ajoute six sessions de duel indépendantes, douze clients et des créations, adhésions, démarrages et attaques concurrentes. Chaque session doit conserver sa propre révision et ses événements. Le test d'authentification de l'inventaire construit maintenant des paramètres structurellement valides pour chaque commande avant de vérifier le refus 401 d'un client non enregistré.

Ces scénarios sont ajoutés au code et au workflow ; ils n'ont pas encore été exécutés. Les critères de parité détaillée événements/RNG/effets persistés par chaque famille et la validation de quotas réellement épuisés restent à confirmer après exécution.


## Validation CI complète — 9 décembre 2026

Le commit `63e37bf889e3163babcb92bab14d54ff605a0a3e` passe l'ensemble des workflows de validation sur un SHA unique :
- Tests du moteur et du POC : Python 3.11, 3.12 et 3.13, Builder Windows et UI navigateur.
- D1 Worker.
- Lint et syntaxe.
- Installation et lancement.
- Client Windows.
- Performance du moteur.

Le test de rollback de migration qui avait échoué sur le commit précédent a été corrigé : le script SQL temporaire utilise désormais de véritables retours à la ligne, et l'instruction invalide provoque bien l'échec attendu. La CI complète confirme le rollback atomique.

L'issue #115 (reprise durable et rotation des jetons) est clôturée après validation de ses critères.

La phase 1 reste ouverte. Les points non validés sont la matrice exhaustive de parité métier (notamment commandes tactiques et comparaisons systématiques événements/RNG/effets persistés) et les limites de persistance navigateur (quota réellement épuisé, Safari natif, interruption physique pendant une écriture). Aucun test n'a été supprimé, ignoré ou neutralisé.

## Mise à jour — 9 décembre 2026, finalisation de l'architecture de simulation

L'implémentation de la couche de simulation a été renforcée avant la campagne de validation :

- SimulationEngine accepte maintenant un port de règles injecté. Le moteur n'impose plus tutorial comme dépendance unique ; l'adaptateur historique reste le défaut pour préserver le comportement actuel.
- GameService et P2PHostRuntime exposent cette injection sans déplacer l'authentification ni les contrôles d'autorisation hors du service.
- Les commandes d'aventure enregistrent maintenant leur transition par SQLiteSimulationStore ; le service ne réécrit plus directement le snapshot et la révision sur ce chemin.
- Les commandes et ticks travaillent sur une copie de l'état métier. Une transition ne modifie donc pas l'objet d'entrée et conserve les métadonnées de simulation hors du groupe.
- Les commandes doivent utiliser le tick courant ; les ticks d'avancement doivent progresser exactement d'une unité et l'horloge ne peut pas reculer.
- SQLiteSimulationStore.save_state encadre désormais l'écriture du snapshot et l'incrément de révision dans une transaction ou un savepoint atomique. Une erreur sur la seconde écriture annule la première.
- append_events valide et écrit un lot d'événements dans une seule transaction, avec séquence strictement croissante, horloge finie et rollback intégral en cas d'événement invalide.
- Des tests ciblés ont été ajoutés pour l'injection des règles, l'isolation des états d'entrée, le tick des commandes, le rollback d'une sauvegarde et l'atomicité d'un lot d'événements.

Ces changements complètent l'architecture et les mécanismes de persistance ; ils ne constituent pas encore une validation. La campagne de tests doit être exécutée sur le HEAD final avant de clôturer les issues #114, #116 et #117. Les limites physiques de navigateur (quota réellement épuisé, Safari natif, coupure pendant syncfs) restent des validations environnementales, pas des critères à déclarer réussis par simulation logicielle.


## État de sortie d'implémentation — 9 décembre 2026

L'implémentation fonctionnelle de la phase 1 est considérée comme achevée sur la branche : contrats et moteur de simulation injectables, persistance SQLite atomique, runtime hôte local et SharedWorker IDBFS, reprise durable avec rotation/révocation des jetons, commandes métier déléguées au service autoritaire existant, commandes tactiques de déplacement, ordres d'unités et compétences, ainsi que mécanismes de concurrence et de panne contrôlée.

La dernière CI a révélé une régression dans `RuntimeStore.capture` : une session explicitement marquée dirty pouvait être ignorée si sa signature de progression restait identique. La capture force maintenant la persistance des tables de session pour toute session explicitement dirty. Le test de patrouille qui avait révélé le problème sert de régression.

**Reste avant clôture : uniquement la campagne de validation et ses éventuelles corrections** : matrice nominale/refusée complète par commande, comparaison résultats/événements/RNG/révisions/effets persistés, scénarios navigateur de quota et de coupure, tests de panne/concurrence, puis CI complète verte sur un même SHA. Les limites matérielles non simulables (quota réellement saturé, Safari natif, coupure physique arbitraire) devront être rapportées comme limites de validation, pas comme fonctionnalités implémentées ni comme tests réussis. Aucun test n'est neutralisé. La PR #112 reste ouverte et non fusionnée.
