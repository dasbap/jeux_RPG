# Normalisation — Lot 01 : menus

Base : `d0e9bf4eaadedc8a85fb2457cf6ee6755f5dabb3`, PR #110.
Ce lot est livré sous forme de patch local, sans commit distant ni déploiement.
Les corrections proposées ci-dessous ne valent pas validation navigateur.

## Matrice des responsabilités (M03, premier inventaire)

| Rubrique | Bloc / domaine | Utilité pour l’action courante |
| --- | --- | --- |
| Personnage | `character-vitals`, `character-details` : identité, caractéristiques, XP, classe, compétences, renommée | Consulter son état et sa progression |
| Équipement | Emplacements, réserve, catalogue connu, comparaisons, paliers de panoplie | Choisir et gérer les pièces possédées ; consulter les pièces connues |
| Inventaire | Solde, charge, emplacements, filtres, piles, détail, jeter | Savoir ce que l’on transporte et libérer de la place |
| Quêtes | Notes, objectifs, filtres, étapes, suivi, récompenses promises, contrats | Choisir et suivre ses engagements |
| Cartes | Atlas, niveaux Monde/Détail, répertoire et passages connus | Se repérer et décider d’un déplacement |
| Bestiaire | Fiche individuelle, habitat, informations connues, capacités, butins, aperçus 2D/3D | Préparer ses rencontres |
| Succès | Exploits, progression, titres, XP | Consulter ses défis et leurs récompenses |
| Social | Relations, équipe, guilde, présence et carnet des personnes | Gérer ses liens ; distinguer présence en direct et informations RP |
| Guide | Aide des menus, accès aux commandes, tutoriel adaptatif | Apprendre à utiliser le jeu |
| Options | Audio, raccourcis, personnages, déconnexion, favoris et plein écran | Personnaliser le client et gérer la session |

Services hors journal : commerce chez un marchand, forge, banque, guilde et auberge aux points d’interaction. Les consultations administratives restent locales. Les liens entre rubriques doivent éviter de dupliquer les actions.

Écarts constatés : prix de revente dans les cartes et le détail d’inventaire ; absence de réglage des favoris et de plein écran dans Options. Les prix de revente également présents dans le bestiaire sont à examiner dans M20/M23b : ce lot ne change pas la fiche des créatures. L’audit exhaustif des sous-blocs Social, Cartes et Guide reste à compléter.

## État du lot

| Case | État après application du patch | Preuve / limite |
| --- | --- | --- |
| M03 | Partiel | Matrice des dix rubriques ci-dessus ; inventaire détaillé restant |
| M05 | À revérifier | Le commerce se trouve dans `trade-view` ; test `verify_journal.cjs` et navigateur |
| M06 | Correction proposée | Retrait des tarifs de revente des listes et détails du sac ; ils restent chez le marchand. Test `verify_menu_options.cjs` |
| M07 | Validé (tests UI locaux) | Décision utilisateur : un filtre Ressources regroupe les matériaux récoltés et les butins de monstres, sans sous-catégorie. Régression `verify_equipment_ui.cjs`, navigation `verify_journal.cjs`. |
| M08–M09 | À revérifier | `equipmentCard` distingue les états possédé/connu ; aucun changement dans ce lot |
| M11 | Ouvert | Le marchand expose les ventes de pièces possédées ; une offre d’achat d’équipement et sa comparaison restent à étudier |
| M12 | À revérifier | `test/economy/test_equipment_sales.py` vérifie vente portée/rangée, refus atomique et absence de soin ; la vente d’un casque reste à couvrir spécifiquement |
| M17 | Réalisé en conception | Une future zone « Métiers » sera réservée dans Personnage, séparée de l’XP du personnage. Aucun compteur ni mécanique fictive introduits |
| M18 | Correction proposée | Texte distinguant explicitement la renommée globale et la reconnaissance locale |
| M34 | Correction proposée | Trois familles, préférences par classe existantes, compétences acquises ; choix possible au-delà des cinq premières, avec conservation du maximum de cinq dans le HUD. Pas d’action de combat au changement. Tests de focus et de persistance |
| M35 | Correction proposée | Plein écran du document, retour par bouton ou sortie native ; état et refus gérés. Le plein écran HTML n’est pas une implémentation des trois modes de fenêtre Electron |
| M38 | À revérifier | Aucune suppression des options existantes ; les réglages audio et touches restent montés comme avant |
| I07, I10 | Déjà visibles dans le code de base, à rejouer | `renderInventory` sépare charge et emplacements ; `renderMarket` donne les fonds bancaires dans le titre du solde |

Les autres cases de la checklist du 1er décembre ne sont pas fermées par ce lot. Les décisions D12 à D14 restent ouvertes ; aucun changement de compte, FPS, format de fenêtre natif, économie ou sauvegarde.

## Vérification locale

Depuis la racine du dépôt, après `git apply --check` puis `git apply` :

```powershell
npm install --prefix .ui-test jsdom@26.1.0 playwright@1.56.1 axe-core@4.10.3
node --test test/e2e/ui/verify_menu_options.cjs test/e2e/ui/verify_journal.cjs test/e2e/ui/verify_keybindings.cjs
node --test test/e2e/ui/verify_market.cjs test/e2e/ui/verify_equipment_ui.cjs
python -m pytest test/economy/test_equipment_sales.py -q
python test/e2e/browser/verify_journal_browser.py
```

Parcours manuel : ouvrir Options en exploration et en combat, sélectionner un favori par famille, vérifier le raccourci et l’icône, changer de classe puis revenir ; garder un sélecteur ouvert pendant les actualisations. Entrer et sortir du plein écran (bouton et sortie native), tester le refus sans bloquer le journal. Contrôler que les prix sont absents du sac et restent visibles chez le marchand. Vérifier les autres options et la navigation aux largeurs 1440, 1920 et 844 px ; tester aussi le client installé si disponible.

État des preuves à la livraison : code de base lu via GitHub ; patch contrôlé localement sur les extraits exacts disponibles. Suite complète et navigateur à rejouer sur le dépôt réel. Aucun résultat de test distant post-patch n’est revendiqué.
