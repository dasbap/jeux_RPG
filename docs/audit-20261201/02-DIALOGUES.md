# Lot 02 — Dialogues et PNJ

Base : `d0e9bf4eaadedc8a85fb2457cf6ee6755f5dabb3`, avec le lot 01 indépendant.

## Périmètre et état

| Case | État après application (validation locale attendue) | Preuve / limite |
| --- | --- | --- |
| P03 | Partiel | `author_directions.py`, `brume_quest_catalog.py`, `normalise_rpg_content.py` et répliques de `narrative.py` examinés ; autres auteurs, chaînes JavaScript et moteur à inventorier |
| P04 | Partiel | Lecture contextuelle des entrées narratives des huit personnes et des seize objets inspectables ; les répliques de toutes les quêtes, des sites et du moteur restent à relire |
| P05 | Correction proposée | `prix_outil` : demande de témoignage et réponse dans le monde, sans référence aux choix de l'interface |
| P06 | Déjà réalisé dans la base | `brume_slimes_delta`, `brume_scarabees_plage`, `brume_slimes_lagune` : réplique active RP dans le catalogue et les auteurs |
| P07 | Déjà réalisé dans la base | `patrouille_veteran` propose de reprendre la patrouille ; aucune mention de contrat facultatif répétable |
| P08 | Ouvert | Pas de changement global des formes d'adresse ; rang et rôle à inventorier |
| P13/P14 | Partiel | Relevé ci-dessous, pas de nouveau modèle de persona ni de savoir |
| P22/P23 | Partiel | Demande d'autorisation du charbon à Mira et accès aux lieux formulés dans l'univers ; parcours de paiement et de dialogue à contrôler |
| P25/P26 | Partiel | Indices de quête et indications physiques corrigés sur les passages ciblés ; audit exhaustif restant |
| P27–P30 | Ouvert | Aucun changement de reconnaissance, faction ou circulation des nouvelles |

## Relevé des interlocuteurs narratifs

| Interlocuteur | Domaine observé dans les répliques | Informations et orientation | Suite |
| --- | --- | --- | --- |
| Voyageur du sentier (`clearing:0`) | Tournée et chemin | Voix entendue, Rosée | Réplique finale raccourcie ; vérifier registre par rôle |
| Mira | Protection de Rosée, réserve de charbon | Patrouilles, Garrik, campement, auberge, port | L'indication d'auberge n'utilise plus d'icône d'interface |
| Garrik (`forge`) | Forge, métal, outil de la Veille | Mira, Néran, carrière | Autorisation dans le monde, explication du métier sans plaisanterie |
| Sève | Cueilleurs, récoltes et verger | Comportement des animaux, prairies | Ne pas assimiler l'espèce à l'hostilité ; revoir le registre en contexte |
| Néran | Extraction et chantier | Garrik, Mira, route de Rosée | Mise en garde sur le gardien reformulée sans humour |
| Rusk | Ancien membre du groupe du chef | Cargaison, voix, archiviste de Brume | Accueil reformulé ; ne pas inventer d'autres faits |
| Oriel | Archives et repères du port | Veille, cargaisons, îles, auberge | Directions d'auberge et de plage fondées sur les lieux physiques |
| Élyne | Garde, évacuation, littoral | Sanctuaire, chef gobelin, chemin du ravin | Demandes de chasse ciblées, sans mention du comptage des objectifs |

Les seize autres entrées narratives (`borne_veille`, `ancien_chargement`,
`inscription_veille`, `stele_aline`, `stele_tovan`, `stele_isel`, `poste_veille`,
`brume_repere_lac`, `brume_repere_delta`, `brume_repere_plage`,
`brume_caisse_plage`, `brume_caisse_ile`, `brume_carnet_phare`,
`brume_releve_lac`, `brume_balise_phare`, `brume_balise_large`) sont des
objets ou repères inspectables : leurs descriptions et inscriptions ne sont
pas des paroles de PNJ. Le « niveau » du lac est un relevé physique.

## Règles préservées

Identifiants, prérequis, objectifs, nombres d'ennemis, lieux, récompenses,
choix et effets de dialogue inchangés. Aucun coût ni règle de confiance inventés.
Le catalogue `projects/authored/content.json` reste la source de référence.
Les auteurs sont mis à jour en même temps que les phrases concernées.

## Validation

```powershell
python -m pytest test/builder/test_dialogue_normalisation_lot02.py test/builder/test_rpg_content_normalisation.py test/story/test_narrative.py -q
python -c "from jeuxRPG.multiplayer.controller_project import Project; Project('projects/authored').validate()"
python -m ruff check scripts/author_directions.py scripts/brume_quest_catalog.py scripts/normalise_rpg_content.py test/builder/test_dialogue_normalisation_lot02.py
```

Le patch ne modifie pas manuellement `jeuxRPG/maps/content.json` : l'export
canonique du Builder enregistre le catalogue précédent pour les migrations.
Sans demande d'export, le contenu embarqué reste inchangé. Pour constater les
nouvelles répliques en jeu, un export local doit être autorisé et exécuté avec
`python -m scripts.export_builder_project`, puis les parcours narratifs et solo
rejoués sur le catalogue livré. Ne pas copier le JSON à la main. Aucun build,
export, push, merge, déploiement ou modification de sauvegarde n'a été exécuté.

Preuves de livraison : sources GitHub lues, hunks contrôlés sur extraits
reconstitués, nouveau test compilé. La suite réelle reste à exécuter.
