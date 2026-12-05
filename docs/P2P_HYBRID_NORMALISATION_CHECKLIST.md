# Checklist de normalisation P2P — connaissances, factions et nouvelles

**Date :** 5 décembre 2026  
**Base de code :** \`7da66370ae9d0211c014efb072a8bd1f8c81bf3d\`  
**Référentiel :** archive Library \`agents.zip\` du 3 décembre 2026, skill \`rpg-normalisation\` et références \`univers-et-pnj.md\`, \`economie-et-services.md\`, \`application-et-controles.md\`, \`etat-normalisation.md\`.  
**Périmètre :** connaissances individuelles, reconnaissance PNJ, relations de factions et circulation des nouvelles, avec leurs conséquences pour les snapshots P2P. Cette liste ne remplace pas le recheck complet des 93 règles de normalisation générale.

## Contexte des passes de normalisation précédentes

Les documents [normalisation-111.md](normalisation-111.md) et [normalisation-recheck-20261204.md](normalisation-recheck-20261204.md) décrivent déjà les tranches A111-07 : reconnaissance individuelle, relations dirigées et nouvelles publiques de raid. Leurs validations sont historiques et rattachées à leurs propres SHA ; elles ne remplacent pas la contre-vérification du code de cette PR.

La reconnaissance individuelle est bien active par `social_memory` : `narrative.interact()` appelle `social_memory.recognize_person()` à l'ouverture d'un dialogue important, et la remise d'une quête appelle `social_memory.service()`. Le message distingue première rencontre, rencontre précédente et service rendu. Ce mécanisme n'est pas un score de confiance.

Le carnet distinct `npc_notes` est une autre couche : `npc_notes.observe_fields()` sait enregistrer les personnes visibles, mais aucun appel runtime vers cette fonction n'a été trouvé. Ses fonctions `remember()` et `hear()` ne sont donc pas alimentées par le parcours normal. `npc_notes.view()` n'est pas raccordé à la projection du moteur ou au client.

La projection de `faction_relations.local_relations()` est présente dans la vue de conversation, mais elle dépend des affiliations connues dans `npc_notes`. Sans activation de l'observation, cette connaissance ne se remplit pas pendant le jeu normal. La caravane transmet bien les événements publics de raid ; les canaux par aventuriers et bardes restent à réaliser.

## Convention de statut

- [x] Comportement vérifié par lecture de code et assertions ciblées.
- [~] Structure présente, mais activation ou intégration incomplète.
- [ ] À faire, avec critère de sortie.
- [D] Différé ou bloqué par une règle ou une décision non définie.

Une fusion ou une structure de données présente ne suffit pas à déclarer une fonctionnalité active.

## 1. Connaissances personnelles et confidentialité

- [x] Le carnet PNJ est partitionné par joueur dans \`npc_notes[player]\`.
- [x] La mémoire sociale est partitionnée par joueur et PNJ dans \`social_memory[player][npc]\`.
- [x] Les quêtes narratives et les services accomplis sont stockés par personnage.
- [x] Les tests vérifient l'isolation du carnet et de la mémoire entre deux joueurs.
- [x] Correctif sur cette PR : \`tutorial.view()\` exclut le carnet brut, qui contenait les partitions de tous les joueurs.
- [x] Correctif sur cette PR : \`progress_signature()\` inclut le carnet PNJ afin que les modifications soient prises en compte par les checkpoints.
- [x] Test de régression ajouté pour la vue partagée et test de signature de persistance ajouté.
- [~] \`npc_notes.observe_fields()\` sait enregistrer les personnes visibles par chaque personnage, mais aucun appel runtime n'a été trouvé ; \`remember()\` et \`hear()\` n'ont pas d'appel hors tests.
- [~] \`npc_notes.view()\` est testé mais aucun appel depuis la projection du moteur ou le client n'a été trouvé. Le carnet existe en code, mais son parcours utilisateur n'est pas activé.
- [ ] Ajouter un point d'activation déterministe après mise à jour de la vision, sans révéler les PNJ hors champ ni les informations privées.
- [ ] Exposer uniquement \`npc_notes.view(party, player)\` au personnage concerné ; ne jamais renvoyer le dictionnaire brut à tous les membres.
- [ ] Ajouter un test API/transport vérifiant qu'un joueur ne reçoit pas les observations, quêtes, affiliations ou rumeurs personnelles d'un autre.

## 2. Reconnaissance et confiance des PNJ

- [x] Les PNJ importants peuvent être reconnus et les services accomplis sont enregistrés.
- [x] Les PNJ ordinaires ne reçoivent pas de mémoire personnelle dans le comportement testé.
- [x] Le carnet affiche une estimation de familiarité fondée sur les quêtes terminées ; il ne s'agit pas d'un score de confiance.
- [x] Un test vérifie que répéter des services ne transforme pas automatiquement cette estimation en confiance acquise.
- [~] La mémoire des services existe, mais aucun modèle de confiance du PNJ ni réaction de dialogue conditionnée par cette confiance n'a été trouvé.
- [ ] Définir les réactions qualitatives attendues des PNJ importants : informations réservées, demandes d'aide, reconnaissance et refus de divulguer des secrets.
- [ ] Relier les réactions à des faits réellement connus par le PNJ et à des services identifiés, sans faire d'un service une preuve automatique de confiance.
- [ ] Tester qu'un PNJ ne connaît pas les actes d'un joueur qu'il n'a pas appris et que les autres joueurs ne récupèrent pas cette mémoire.

**Décision à ne pas inventer :** le référentiel ne fixe aucun barème numérique, seuil de confiance ou système d'amitié. Ne pas ajouter de jauge, de points ni de seuils arbitraires.

## 3. Relations entre factions

- [x] Les relations sont configurées dans les données du monde et validées.
- [x] Les relations sont directionnelles ; les valeurs reconnues sont \`allied\`, \`friendly\`, \`neutral\`, \`rival\` et \`hostile\`.
- [x] La projection ne révèle que les affiliations déjà connues du joueur ; elle n'infère pas une faction inconnue.
- [x] Les tests couvrent la direction des relations, les affiliations découvertes et l'isolation entre joueurs.
- [~] La projection est appelée dans les dialogues, mais elle dépend du carnet PNJ. Comme l'observation automatique n'est pas activée, le parcours normal ne remplit pas encore cette connaissance.
- [ ] Activer la découverte locale puis vérifier que la relation n'apparaît qu'après observation ou information reçue.
- [ ] Définir si les relations restent statiques ou évoluent ; actuellement la politique est authored et aucune diplomatie dynamique n'a été trouvée.
- [ ] Distinguer réputation individuelle, réputation de faction et connaissance locale ; ne pas propager automatiquement une réputation à toutes les régions.

## 4. Circulation des nouvelles

- [x] Les événements publics de raid (\`raid_warning\`, \`raid_start\`, \`raid_end\`) sont publiés dans les nouvelles locales.
- [x] Le marchand itinérant charge les nouvelles de sa ville au départ et les transmet à son arrivée.
- [x] Les nouvelles importées portent une date de réception et sont dédupliquées par identifiant.
- [x] Le test \`test_public_news_travels_only_on_caravan_arrival\` vérifie le délai de transport et l'exclusion d'un événement privé de quête.
- [~] La circulation actuelle est limitée aux événements publics transportés par la caravane.
- [ ] Ajouter, selon le référentiel, les relais par aventuriers voyageurs et les exploits racontés par les bardes dans les tavernes et places publiques.
- [ ] Distinguer faits observés, nouvelles rapportées et rumeurs ; une rumeur ne doit pas être déclarée automatiquement fausse.
- [ ] Conserver origine, date de l'événement, date de réception, région, audience et identifiant pour éviter les doubles transmissions.
- [ ] Tester la propagation régionale sans révéler un secret de quête ni une information à un personnage qui ne l'a pas entendue.

## 5. Conséquences obligatoires pour le P2P

- [x] Les données de carnet et de mémoire sociale sont par joueur dans l'agrégat d'aventure.
- [x] Le carnet brut est maintenant exclu de la vue partagée.
- [x] La signature de checkpoint suit maintenant les modifications du carnet.
- [ ] Le snapshot hôte doit séparer explicitement état commun du monde et partitions privées par joueur.
- [ ] Les messages P2P doivent distinguer événements publics, événements d'équipe et connaissances privées.
- [ ] Les projections envoyées à un pair doivent être calculées pour le destinataire, pas copiées depuis l'état complet de l'hôte.
- [ ] Les permissions bancaires temporaires ne doivent jamais être présentes dans les snapshots pair-à-pair ; la règle métier limite une autorisation à l'achat et au montant annoncés, puis l'expire après paiement.
- [ ] Versionner le format de snapshot, l'identité de catalogue et les règles de simulation ; rejeter une reprise incompatible plutôt que fusionner silencieusement les états.

## 6. Ordre de traitement proposé

1. Activer le carnet PNJ et sa projection personnelle, avec tests de vision, d'isolation, de persistance et de transport.
2. Définir les réactions qualitatives de confiance des PNJ importants, sans score numérique non validé.
3. Activer les relations de factions après découverte et préciser les éventuelles évolutions diplomatiques.
4. Étendre les nouvelles aux aventuriers et bardes, avec provenance, audience, déduplication et délai.
5. Intégrer ces agrégats dans le format de snapshot P2P, avec filtres de confidentialité et tests de restauration.

## 7. Conclusion

Les fondations de mémoire personnelle, relations dirigées et nouvelles de caravane sont présentes et plusieurs invariants sont testés. L'audit révèle toutefois que le carnet PNJ n'est pas activé dans le parcours runtime, que les relations de factions dépendent donc d'une connaissance non alimentée automatiquement, que la confiance ne pilote pas encore les dialogues et que les nouvelles ne circulent que par la caravane pour les raids publics.

Cette checklist constitue le nouveau suivi ciblé issu du skill \`rpg-normalisation\`. Elle ne marque pas comme terminées les fonctionnalités simplement présentes dans des modules ou tests.
