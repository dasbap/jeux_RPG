# Checklist de normalisation P2P — connaissances, factions et nouvelles

**Branche :** `rpg/p2p-hybrid-audit`  
**Révision contrôlée avant correctif :** `9a511fdee7dec13dd2cb1ba6c38b70b4d8825e64`  
**Base historique :** `7da66370ae9d0211c014efb072a8bd1f8c81bf3d`  
**Référentiel métier :** skill `rpg-normalisation-v2`, notamment `references/univers-et-pnj.md` et `references/etat-normalisation.md`.  
**Périmètre :** connaissances individuelles, mémoire PNJ, confiance explicite, relations de factions, réputation, circulation des nouvelles et contraintes de confidentialité pour la future réplication P2P.

Cette checklist remplace les conclusions historiques contradictoires de ses versions précédentes. Elle ne remplace pas le recheck complet des règles générales de normalisation du projet.

## Convention de statut

- [x] Présence vérifiée dans le code et assertion ciblée existante.
- [~] Comportement implémenté ou test ajouté, mais validation CI ou couverture complète encore manquante.
- [ ] À faire, avec critère de sortie.
- [D] Décision de conception différée ; ne pas inventer de règle métier.

Une case [x] ne signifie pas que le parcours complet est validé en production. La CI doit être verte sur le SHA courant avant de déclarer les tests validés.

## 1. Connaissances personnelles et confidentialité

- [x] `npc_notes` partitionne les personnes, aventuriers, bardes et nouvelles par identifiant de joueur.
- [x] `social_memory` partitionne la reconnaissance, les services et la confiance par joueur et PNJ.
- [x] `narrative_state` conserve les quêtes, faits et choix par joueur.
- [x] `tutorial.view()` retire le carnet brut de la projection partagée.
- [x] `tutorial.view()` ne projette que `npc_notes.view(party, player)` dans `npc_notebook`.
- [x] `tutorial.advance()` appelle `npc_notes.observe_fields()` après `fields.reveal()`.
- [x] L'observation s'appuie sur la visibilité du site et ne mémorise que les personnages détectés.
- [x] `realtime_store.progress_signature()` inclut les modifications du carnet pour le suivi des checkpoints.
- [x] Le journal affiche le carnet personnel, les rapports d'aventuriers, les bardes et les nouvelles reçues.
- [~] Le test `test_private_npc_notebook_is_not_in_shared_tutorial_view` couvre la projection moteur et les partitions de deux joueurs.
- [x] Test HTTP et WebSocket avec deux joueurs dans une même session : aucun joueur ne reçoit le carnet, le fait privé ou les nouvelles de l'autre.
- [x] Le test couvre la réponse RPC complète, le bundle WebSocket différentiel et le RuntimeStore reconstruit depuis le snapshot durable.
- [x] Les nouvelles private et team sont rejetées du carnet public ; les nouvelles reported/rumour sont conservées et les doublons par identifiant sont dédupliqués.

**État vérifié :** l'isolation du carnet destinataire est testée via HTTP, WebSocket différentiel et restauration du RuntimeStore. state_bundles.py transporte désormais npc_notebook, mais uniquement la projection déjà filtrée par tutorial.view(party, player).

**Limites restantes :** la chaîne complète de propagation des nouvelles via monde vivant/caravane/aventurier/barde et les changements de provenance restent à vérifier bout-en-bout ; le test d'API ne constitue pas un test de fuite réseau D1/Turso.

## 2. Reconnaissance et confiance des PNJ

- [x] La reconnaissance d'un PNJ important est enregistrée à l'ouverture du dialogue.
- [x] Les services accomplis sont mémorisés séparément de la reconnaissance.
- [x] Répéter des services ordinaires ne donne pas automatiquement la confiance.
- [x] La confiance est accordée uniquement lorsqu'une quête porte explicitement `trust: true`.
- [x] Les six jalons authored portant actuellement cette propriété sont : `mira_hunt_1`, `trois_silences`, `prix_outil`, `rusk_temoin`, `ceux_qu_on_garde` et `accord_vivants`.
- [x] `narrative._quest_reply()` transmet la propriété authored à `social_memory.service()` lors de la remise de la quête.
- [x] La salutation suivante distingue rencontre, aide et confiance explicitement accordée.
- [x] Un parcours acceptation → progression → remise → dialogue suivant est exécuté pour chacun des six jalons authored.
- [x] Le parcours vérifie aussi qu'un second joueur ne peut pas rendre la quête personnelle du premier ni obtenir sa confiance.
- [x] Les réactions de dialogue fondées sur `requires_facts` sont testées : un joueur ne réagit qu'aux faits qu'il a effectivement entendus ; le second joueur ne reçoit ni le fait ni la réaction.
- [x] Les faits narratifs et réactions déclenchés par une conversation restent partitionnés par joueur.
- [D] Le runtime ne possède pas de mémoire factuelle autonome par PNJ. Les réactions authored sont des conditions sur les faits appris par le joueur, et ne prouvent pas qu'un PNJ a reçu toutes les informations connues du joueur. Aucun transfert automatique de connaissance PNJ n'est autorisé sans contenu/règle explicite.

**Décision à ne pas inventer :** aucun score, seuil, jauge d'amitié ou barème numérique n'est défini. La confiance reste un état qualitatif déclenché par le contenu authored.

## 3. Relations entre factions et réputation

- [x] Les relations entre factions sont définies dans les données de carte et validées à l'initialisation du contenu.
- [x] Les relations authored sont directionnelles : A → B n'implique pas B → A.
- [x] Les états autorisés sont `allied`, `friendly`, `neutral`, `rival` et `hostile`.
- [x] La projection ne montre que les affiliations déjà découvertes par le joueur.
- [x] L'observation des sites visibles alimente les affiliations connues du carnet personnel.
- [x] Les tests couvrent la direction des relations, les affiliations inconnues et l'isolation des découvertes entre joueurs.
- [~] La politique de relations entre factions est statique ; aucun changement dynamique déclenché par un événement n'est implémenté.
- [x] La projection des relations après découverte et après restauration de snapshot est testée pour deux joueurs.
- [x] La réputation individuelle actuelle est calculée uniquement depuis les quêtes terminées du joueur concerné ; aucune quête legacy partagée ne sert de repli.
- [D] La réputation collective de faction et les transferts faction → aventurier / aventurier → faction ne sont pas implémentés. Aucun coefficient ni seuil n'étant défini, ne pas inventer de calcul ; garder les relations diplomatiques directionnelles distinctes de la réputation.
- [D] La reconnaissance régionale des actes n'a pas de modèle de données validé. Règle conservatoire : aucune propagation automatique d'une réputation ou d'un acte reconnu d'une région à une autre. La réputation individuelle actuelle ne constitue pas une réputation collective ou une preuve de reconnaissance régionale.

**Distinction importante :** les relations diplomatiques entre deux factions et la réputation d'un aventurier/faction sont deux systèmes différents. Le code actuel couvre le premier sous forme de politique authored directionnelle ; il ne constitue pas un système complet de réputation.

## 4. Circulation des nouvelles

- [x] Les événements publics du monde vivant sont conservés dans l'état du royaume.
- [x] La caravane transporte les nouvelles publiques entre localités.
- [x] Un aventurier dispose d'événements de départ et d'arrivée et transporte les nouvelles publiques.
- [x] Les bardes racontent périodiquement les nouvelles publiques dans les localités.
- [x] Les rapports conservent une provenance et un niveau de fiabilité ; une rumeur n'est pas transformée en fait.
- [x] `npc_notes.hear()` rejette les rapports sans identifiant/message et ceux dont l'audience n'est pas publique.
- [x] Les imports sont dédupliqués par identifiant et conservent l'heure de réception.
- [x] L'accès aux nouvelles publiques ne dépend pas d'un privilège municipal ou marchand.
- [x] Les tests couvrent les relais par caravane, aventurier et barde, les audiences privée/équipe des nouvelles de quête, la déduplication, la rétention et l'ordre par première occurrence.
- [x] Une nouvelle n'entre dans le carnet personnel qu'après `npc_notes.hear()` ; l'autre joueur conserve un carnet indépendant.
- [x] La provenance, la confiance et l'heure de réception sont conservées lors des relais et de la restauration.
- [D] Les tests ciblés couvrent le stockage et la projection locale ; une preuve de transport D1/Turso inter-région reste hors de ce POC.

## 5. Conséquences pour le snapshot P2P

- [x] Les carnets et mémoires sociales sont stockés par joueur.
- [x] Le carnet brut est exclu de la vue partagée du moteur.
- [x] La signature de checkpoint suit les modifications du carnet.
- [x] Le snapshot de simulation jeux-rpg-simulation v1 est versionné et backend_only ; il contient l'agrégat privé complet pour restauration backend et ne doit pas être diffusé à un pair/client.
- [x] La projection destinataire npc_notebook est filtrée par joueur et intégrée aux bundles WebSocket ; les données brutes npc_notes restent absentes de la vue.
- [~] La réplication de connaissances privées vers les pairs n'est pas autorisée par le contrat actuel ; définir plus tard un protocole chiffré/opaque si le besoin produit l'exige.
- [x] Les audiences publiques, d'équipe et privées sont filtrées avant les projections réseau HTTP/WebSocket et les bundles destinataires.
- [x] Les endpoints de reprise et d'état sont liés au client/joueur authentifié ; aucun identifiant de joueur arbitraire n'est accepté pour lire le snapshot d'un pair.
- [x] Les permissions bancaires, jetons et données sociales brutes sont exclus des projections P2P ; les snapshots backend-only restent refusés comme snapshots de pair.
- [x] Snapshot → restauration → projection est testé pour deux joueurs aux connaissances différentes.
- [x] Les contrats portent des versions explicites : `narrative_catalog.CATALOGUE_VERSION`, `faction_relations.POLICY_VERSION`, `reputation.POLICY_VERSION` et `world_news.EVENT_FORMAT_VERSION` (version initiale 1). Toute évolution incompatible doit incrémenter la version et ajouter une migration ou un refus explicite.

**Politique de versionnement :** les quatre versions initiales sont `1`. Les relations de factions et la réputation restent des contrats distincts. La version 1 de réputation n'autorise aucun transfert collectif ou interrégional ; elle expose uniquement les actes personnels déjà terminés. Les décisions de calcul collectif/régional restent explicitement ouvertes.

## 6. État de validation sur la révision contrôlée

La révision contrôlée avant correctif est `9a511fdee7dec13dd2cb1ba6c38b70b4d8825e64`. Les six propriétés `trust: true` sont présentes dans `projects/authored/content.json` et `jeuxRPG/maps/content.json`. Le seul échec de la suite Python 3.13 (`2,644 passed, 21 skipped, 1 failed`) venait du test qui lisait `content.DATA` alors que le `test/conftest.py` global force le catalogue de référence `test/fixtures/reference_world`. Le test est corrigé pour contrôler explicitement les deux catalogues, sans réduire l'ensemble attendu.

Les jobs UI, Builder et D1 Worker ainsi que lint/syntaxe, installation/lancement, performance moteur et client Windows ont réussi sur la révision examinée. Les suites Python 3.11 et 3.12 ont été annulées. Le build Preview Vercel a réussi, mais le déploiement a été bloqué par le quota quotidien gratuit ; les vérifications navigateur distantes n'ont donc pas été exécutées.

La correction doit encore être confirmée sur le nouveau SHA par la CI. Aucun statut [x] de validation CI globale ne doit être ajouté avant les résultats complets.

## 7. Ordre de travail restant

1. Obtenir une CI entièrement verte sur le SHA courant.
2. Ajouter les tests de confidentialité API/WebSocket et de restauration des carnets.
3. Couvrir le parcours complet d'octroi de confiance et les connaissances réellement acquises par chaque PNJ.
4. Tester la propagation des nouvelles privées/publiques et la connaissance effective des destinataires.
5. Trancher les décisions de réputation et de diplomatie avant d'implémenter des règles dynamiques.
6. Intégrer ces invariants dans le contrat de snapshot de la phase 1, sans commencer la réplication réseau avant la sortie de phase 0.



## 6.1 Revalidation CI intermédiaire — état historique remplacé par 6.2

**SHA :** `a5a399b5e81e0d2edfcd704f25f7dd97d886a5fb`  
**PR :** [#112](https://github.com/dasbap/jeux_RPG/pull/112)

Ce relevé concerne le SHA `a5a399b5e81e0d2edfcd704f25f7dd97d886a5fb`. Il est conservé comme historique ; les preuves plus récentes et les tests ajoutés depuis sont consignés en 6.2.

### Requalification des tâches de normalisation

- Carnet PNJ : isolation API/WebSocket et restauration croisée désormais testées en 6.2.
- Confiance PNJ : les six jalons authored sont présents ; la cohérence de chaque réaction avec les faits effectivement appris par le PNJ reste à tester.
- Relations de factions : les relations directionnelles statiques sont présentes ; les règles diplomatiques dynamiques restent une décision de game design.
- Circulation des nouvelles : les audiences, la provenance observée, les trois transporteurs et la déduplication sont testés en 6.2 ; la rétention longue reste à caractériser.

## 7.1 Ordre de travail restant après CI verte

1. [x] Ajouter les tests d'isolation du carnet par API et WebSocket, puis snapshot/restauration à deux joueurs.
2. Tester les connaissances PNJ à partir des seuls faits réellement appris, sans fuite entre joueurs.
3. [x] Tester la propagation des nouvelles par caravane, aventurier et barde avec audiences publique, équipe et privée.
4. Tester la déduplication, la rétention et l'ordre de réception des nouvelles.
5. Formaliser la séparation entre réputation individuelle, réputation de faction et relations diplomatiques.
6. Reporter les règles diplomatiques dynamiques à une décision de game design explicite.
7. Intégrer ces invariants dans le contrat de snapshot avant toute réplication P2P.


## 6. Vérification API/WebSocket — 6 décembre 2026

**SHA fonctionnel vérifié :** bde8d8f0263dc30eeb8f88bc979ea923c259c730 (la CI finale confirme le commit documentaire).

- [x] Deux comptes réels dans une même session de test.
- [x] Carnets individuels isolés dans la réponse HTTP.
- [x] Aucune clé npc_notes brute dans la projection client.
- [x] Nouvelles publiques retenues ; nouvelles private et team filtrées.
- [x] Provenance reported et rumour conservée dans les rapports reçus.
- [x] Déduplication d'un rapport répété par identifiant.
- [x] Même isolation après réhydratation du RuntimeStore.
- [x] Réponse WebSocket RPC complète et bundle différentiel vérifiés.

**État actualisé en 6.2 :** le relais d'une nouvelle `observed` par caravane, le transport par aventurier/barde, la conservation de provenance et les filtres d'audience sont maintenant testés. La reconnexion réseau longue durée reste non couverte.


## 6.2 Revalidation des relais et de la reprise — 6 décembre 2026

**SHA de code :** `32e10c14ec8782cbba9ff52664759ef4610be6ec`.

- [x] `test_caravan_relay_filters_private_news` valide le trajet événement public observé → cargo de caravane → arrivée dans la localité, avec conservation de `origin`, `carrier`, `source`, `confidence` et `received_at`. Les audiences privée et équipe ne sont pas relayées.
- [x] `test_public_news_travels_by_adventurer_and_caravan` et `test_adventurer_relay_preserves_provenance_and_deduplicates_reports` couvrent le relais d'aventurier, la réception différée et la déduplication.
- [x] `test_bard_repeats_public_news_without_turning_rumours_into_facts` et `test_private_and_team_news_never_enter_public_relay_or_bard_cargo` couvrent le barde et les filtres d'audience.
- [x] `test_private_npc_notebook_and_news_stay_scoped_through_http_websocket_and_restore` vérifie l'isolation de deux joueurs via HTTP, WebSocket RPC, bundle différentiel et restauration du RuntimeStore.
- [x] `test_guard_patrol_tick_replays_from_checkpoint` vérifie le rejeu du tick depuis un checkpoint, avec monde vivant et patrouilles.
- [x] CI complète sur le SHA : Python 3.11/3.12/3.13, Builder, UI, D1 Worker, lint, installation, client Windows et performance réussis.

La propagation publique est couverte sur les trois transporteurs et les données non publiques sont exclues. Les connaissances réellement acquises par chaque PNJ, la rétention longue des nouvelles, la réputation et la diplomatie dynamique restent des sujets distincts de normalisation ; aucune règle métier ou aucun barème n'est inventé.
