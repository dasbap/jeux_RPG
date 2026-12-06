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
- [~] Les tests vérifient les six marqueurs authored et l'absence de confiance implicite après des services répétés ; ils ne couvrent pas encore tout le parcours acceptation → progression → remise → dialogue suivant.
- [ ] Ajouter un test de parcours complet pour chaque catégorie de jalon, dont une quête remise par un autre joueur.
- [ ] Définir les faits qu'un PNJ a réellement appris et vérifier qu'une réaction ne révèle pas une information inconnue de ce PNJ.
- [ ] Vérifier que la connaissance d'un PNJ et ses réactions restent isolées par joueur.

**Décision à ne pas inventer :** aucun score, seuil, jauge d'amitié ou barème numérique n'est défini. La confiance reste un état qualitatif déclenché par le contenu authored.

## 3. Relations entre factions et réputation

- [x] Les relations entre factions sont définies dans les données de carte et validées à l'initialisation du contenu.
- [x] Les relations authored sont directionnelles : A → B n'implique pas B → A.
- [x] Les états autorisés sont `allied`, `friendly`, `neutral`, `rival` et `hostile`.
- [x] La projection ne montre que les affiliations déjà découvertes par le joueur.
- [x] L'observation des sites visibles alimente les affiliations connues du carnet personnel.
- [x] Les tests couvrent la direction des relations, les affiliations inconnues et l'isolation des découvertes entre joueurs.
- [~] La politique de relations entre factions est statique ; aucun changement dynamique déclenché par un événement n'est implémenté.
- [ ] Ajouter un test de dialogue complet qui vérifie la projection des relations après découverte, puis après reconnexion.
- [ ] Implémenter séparément la réputation individuelle et collective conformément au référentiel : les actes connus d'un aventurier influencent la réputation de sa faction ; la réputation d'une faction peut améliorer celle de l'aventurier dans une mesure limitée.
- [ ] Garantir que la reconnaissance des actes reste locale aux régions où ils sont connus. Le référentiel exclut le partage automatique de la réputation entre régions.
- [D] Aucun coefficient numérique de transfert de réputation n'est défini. Ne pas en inventer ; conserver une représentation qualitative tant qu'une règle de calcul n'est pas arrêtée.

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
- [~] Les tests de monde vivant couvrent les relais et l'accès public ; la validation CI sur la révision indiquée reste en attente.
- [ ] Tester explicitement qu'une nouvelle privée de quête ne quitte jamais son destinataire, y compris via caravane, aventurier, barde, checkpoint et projection journal.
- [ ] Tester qu'un personnage ne connaît une nouvelle qu'après l'avoir effectivement reçue.
- [ ] Tester les limites de rétention, les doublons et les événements reçus dans un ordre différent.

## 5. Conséquences pour le snapshot P2P

- [x] Les carnets et mémoires sociales sont stockés par joueur.
- [x] Le carnet brut est exclu de la vue partagée du moteur.
- [x] La signature de checkpoint suit les modifications du carnet.
- [x] Le snapshot de simulation jeux-rpg-simulation v1 est versionné et backend_only ; il contient l'agrégat privé complet pour restauration backend et ne doit pas être diffusé à un pair/client.
- [x] La projection destinataire npc_notebook est filtrée par joueur et intégrée aux bundles WebSocket ; les données brutes npc_notes restent absentes de la vue.
- [~] La réplication de connaissances privées vers les pairs n'est pas autorisée par le contrat actuel ; définir plus tard un protocole chiffré/opaque si le besoin produit l'exige.
- [ ] Filtrer les événements publics, d'équipe et privés avant toute émission réseau.
- [ ] Prouver qu'un pair ne peut pas demander le snapshot complet d'un autre joueur.
- [ ] Exclure les permissions bancaires temporaires, jetons, secrets d'authentification, comptes et données sociales sensibles du snapshot P2P.
- [ ] Tester snapshot → restauration → projection pour deux joueurs aux connaissances différentes.
- [ ] Versionner le catalogue narratif, les règles de factions, la politique de réputation locale et le format des événements de nouvelles.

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



## 6.1 Revalidation CI sur le SHA final — 6 décembre 2026

**SHA :** `a5a399b5e81e0d2edfcd704f25f7dd97d886a5fb`  
**PR :** [#112](https://github.com/dasbap/jeux_RPG/pull/112)

Les six workflows associés à cette révision sont terminés avec succès : moteur/POC, performance, Vercel Preview et parcours navigateur, lint/syntaxe, installation/lancement et client Windows. La suite Python 3.11 et 3.13 rapporte chacune `2,645 passed, 21 skipped`; le job Python 3.12 est également en succès. Les jobs UI, Builder et D1 Worker sont réussis.

La validation CI globale peut donc être cochée pour cette révision. Cela ne valide pas automatiquement les comportements qui ne disposent pas encore de tests spécifiques.

### Requalification des tâches de normalisation

- Carnet PNJ : la partition par joueur et l'exclusion du carnet brut de la vue partagée sont présentes. Le test d'isolation complet par API/WebSocket et la restauration croisée restent à prouver.
- Confiance PNJ : les six jalons authored existent et le test vérifie les catalogues livrés et authored. La cohérence de chaque réaction avec les faits effectivement appris par le PNJ reste à tester.
- Relations de factions : les relations directionnelles statiques sont présentes. Les règles diplomatiques dynamiques et l'impact éventuel d'événements restent des décisions, pas des fonctionnalités à inventer.
- Circulation des nouvelles : les trois voies de transport public sont présentes. La frontière public/équipe/privé, les destinataires, la déduplication et la connaissance effective après réception doivent être vérifiés par des tests ciblés.

La CI verte ne permet pas de déclarer terminés ces tests de confidentialité et de propagation. Les statuts fonctionnels de la checklist restent donc inchangés tant qu'une preuve spécifique n'est pas ajoutée.

## 7.1 Ordre de travail restant après CI verte

1. Ajouter les tests d'isolation du carnet par API et WebSocket, puis snapshot/restauration à deux joueurs.
2. Tester les connaissances PNJ à partir des seuls faits réellement appris, sans fuite entre joueurs.
3. Tester la propagation des nouvelles par caravane, aventurier et barde avec audiences publique, équipe et privée.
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

**Non validé :** nouvelle de provenance observed comme rapport transporté, propagation du monde vivant entre localités, arrivée réelle via caravane/aventurier/barde et reconnexion réseau longue durée. Ces cas restent ouverts ; aucun résultat n'est inféré du test de partition locale.


## 6.2 Revalidation des relais et de la reprise — 6 décembre 2026

**SHA de code :** `32e10c14ec8782cbba9ff52664759ef4610be6ec`.

- [x] `test_caravan_relay_filters_private_news` valide le trajet événement public observé → cargo de caravane → arrivée dans la localité, avec conservation de `origin`, `carrier`, `source`, `confidence` et `received_at`. Les audiences privée et équipe ne sont pas relayées.
- [x] `test_public_news_travels_by_adventurer_and_caravan` et `test_adventurer_relay_preserves_provenance_and_deduplicates_reports` couvrent le relais d'aventurier, la réception différée et la déduplication.
- [x] `test_bard_repeats_public_news_without_turning_rumours_into_facts` et `test_private_and_team_news_never_enter_public_relay_or_bard_cargo` couvrent le barde et les filtres d'audience.
- [x] `test_private_npc_notebook_and_news_stay_scoped_through_http_websocket_and_restore` vérifie l'isolation de deux joueurs via HTTP, WebSocket RPC, bundle différentiel et restauration du RuntimeStore.
- [x] `test_guard_patrol_tick_replays_from_checkpoint` vérifie le rejeu du tick depuis un checkpoint, avec monde vivant et patrouilles.
- [x] CI complète sur le SHA : Python 3.11/3.12/3.13, Builder, UI, D1 Worker, lint, installation, client Windows et performance réussis.

La propagation publique est couverte sur les trois transporteurs et les données non publiques sont exclues. Les connaissances réellement acquises par chaque PNJ, la rétention longue des nouvelles, la réputation et la diplomatie dynamique restent des sujets distincts de normalisation ; aucune règle métier ou aucun barème n'est inventé.
