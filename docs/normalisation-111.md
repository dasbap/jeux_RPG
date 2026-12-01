# Nouvelle passe de normalisation RPG — PR 111

Statut : audit partiel, corrections et validation en cours. Aucun bilan global de conformité.

Base contrôlée : `f20136b6839c16fef7b8ed3394c8394144e2ae2a`.

Référentiel annoncé : `agents-skills/rpg-normalisation/SKILL.md`, non accessible dans cet arbre Git (404). Les documents d'architecture et les rapports des lots du 1er décembre ainsi que les skills UI et dialogues présents ont été consultés. Ne pas assimiler les rapports historiques à des résultats de la présente CI.

## Checklist de travail

- [ ] Lire l’architecture et tous les skills techniques concernés : partiel, référentiel principal absent.
- [ ] Inventorier menus, dialogues et inventaire : premier relevé effectué, parcours exhaustifs et captures à compléter.
- [ ] Examiner cohérence RP, Builder, exceptions, transactions, banques et contrôles : partiel.
- [x] Classer les écarts identifiés ci-dessous et les ressources nécessaires à leur vérification.
- [x] Définir les critères de réussite des écarts identifiés ci-dessous.
- [ ] Écrire les régressions avant toutes les corrections de logique : non démontré pour les commits antérieurs ; tests complémentaires ajoutés pour auberge et déplacement.
- [ ] Corriger et vérifier chaque écart individuellement : partiel.
- [x] Réexaminer le périmètre et distinguer preuves, corrections non validées et points ouverts dans ce document.

## Inventaire actuel et preuves

| Domaine | État observé dans le code | Preuve / contrôle restant |
| --- | --- | --- |
| Menus | Journal, commerce séparé, options, favoris, raccourcis et menu de récupération présents | app_world.js, journal_ui.js, app_bootstrap.js ; vérifier géométrie mobile, focus, Social, Carte et Guide |
| Dialogues | Moteur narratif, conditions et corrections ciblées présents | narrative.py, test_dialogue_normalisation_lot02.py ; relire toutes les répliques et les auteurs |
| Inventaire | Piles, charge, emplacements, ressources, équipement connu/possédé | carrying.py, app_world.js ; rejouer les parcours marchands et équipements |
| Banque | Dépôts, retraits, transferts, autorisation limitée d'achat | banks.py, test_inventory_bank_normalisation_lot03.py ; confirmer absence de double débit |
| Personnage | Compétences futures limitées au niveau courant +5 | tutorial.py, upcoming_skills |
| Monde | Consultations administratives et entrepôts localisés | living_world_service.py ; contrôler projection hors accès |
| Builder | Les deux content.json ont le même SHA Git : 9aefd6c5a456b86583b1f2b0ca478277e4c5676d | job Builder réussi ; audit complet des catalogues et exceptions restant |
| Fatigue | Repos en auberge progressif, vitesse de trajet pondérée, raccourcis | fatigue.py, inns.py, scene_3d.js ; tests spécifiques et présence réseau à contrôler |
| Religions | Catalogues, prière, affiliation, service et capacité | religion.py ; contenu, coefficients différés et résurrection non terminés |

## Écarts ouverts et critères

| ID | Gravité | Écart / critère de réussite |
| --- | --- | --- |
| A111-01 | Majeur | Test auberge échoue si fatigue désactivée dans la fixture. Activer explicitement les règles dans le test, mesurer 50 % d'endurance après 60 secondes réelles, conserver le paiement et la sortie. |
| A111-02 | Majeur | Scénario navigateur historique attend un panneau visible durant le séjour. Vérifier bouton de sortie, panneau masqué, reprise après reload et retour à l'état idle. |
| A111-03 | Majeur | Disparition réseau hors groupe à vérifier : scene_3d.js affiche les entrées presenceState.nearby sans filtre auberge. Vérifier deux sessions distinctes, absence de silhouette, présence à la sortie et expiration. |
| A111-04 | Majeur | Prédiction par clic : régression dédiée aux facteurs fatigue, course et surcharge ; vérifier aussi la consommation sur trajet réel. |
| A111-05 | Majeur | Diligences sans paiement dans coaches.depart. Définir tarif et consentement avant débit ; pas de valeur inventée. |
| A111-06 | Majeur | Budgets marchands, richesse des PNJ, tiers payeurs et économie locale : reprendre W01–W13 et décisions D08. |
| A111-07 | Majeur | Mémoire sociale, confiance, reconnaissance et circulation des nouvelles : reprendre P27–P30. |
| A111-08 | Majeur | Résurrection des PNJ et fonctions religieuses spécifiques : RL06–RL08, décisions D16/D19/D20 ; ne pas inventer les coûts. |
| A111-09 | Mineur | Dialogues et quêtes : formulations RP et cohérence des auteurs, sans changement des effets métier. |
| A111-10 | Mineur | Menu récupération : géométrie mobile, clavier, focus, absence de chevauchement avec carte et HUD. |
| A111-11 | Majeur | Expiration, interruption et récupération en auberge après sauvegarde/reconnexion ; contrôler durée de location et absence de saut temporel, en solo et en ligne. |

Les écarts A111-01, A111-02 et A111-04 reçoivent des régressions complémentaires dans ce commit ; ils ne sont pas fermés avant résultats. A111-03 est un risque établi par lecture du rendu, pas une reproduction réseau. Les autres points nécessitent les parcours ou décisions cités. Ressources : fixtures temporaires Python, Chromium/Playwright, Pyodide, tests de présence à deux sessions et catalogues Builder existants.

## Preuves CI sur f20136b

- Lint et syntaxe : réussi.
- Installation et lancement : réussi.
- Performance : réussi.
- Vercel preview et parcours navigateur : réussi.
- Builder et D1 worker : réussis dans le workflow moteur.
- Python 3.13 : 2537 réussis, 1 échec, 21 ignorés ; [journal](https://github.com/dasbap/jeux_RPG/actions/runs/46728471672/job/142933128425). Python 3.11 et 3.12 annulés par la matrice.
- UI complète et client Windows : non terminés au dernier relevé.
- Les nouveaux tests ne sont pas encore validés. Aucun clone, build manuel, modification de sauvegarde réelle ni fusion.

## Références de suivi

- [Menus](audit-20261201/01-MENUS.md)
- [Dialogues](audit-20261201/02-DIALOGUES.md)
- [Inventaire](audit-20261201/03-INVENTAIRE.md)
- [Monde et économie](audit-20261201/04-MONDE-ECONOMIE.md)
- [Fatigue](audit-20261201/05A-ENERGIES-FATIGUE.md)
- [Complément fatigue](audit-20261201/05A-COMPLEMENT.md)
- [Religions](audit-20261201/05B-RELIGIONS.md)

Ne pas inventer les paramètres chiffrés différés. Ne pas modifier les sauvegardes réelles ni les services en ligne. Aucun build manuel sans demande explicite.
