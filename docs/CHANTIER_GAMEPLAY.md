# Checklist du chantier gameplay

Conserver le moteur Python / client JavaScript-WebGL et les sauvegardes existantes.
Pas de build, de publication ni de push sans demande. Commits locaux par fonctionnalité.
Pour chaque lot : test de régression, correction, contrôle du parcours réel, puis commit.

## 1. Terminer les torches et la visibilité

- [x] Ajouter 39 torches dans les villes et le camp gobelin ; export du Builder.
- [x] Faire approcher les gardes pour allumer à la tombée du jour et éteindre au matin.
- [x] Donner une torche aux gardes, éclaireurs et archers gobelins configurés.
- [x] Révéler les ennemis éclairés avec une ligne de vue correcte ; limiter la perception nocturne des porteurs sous la portée diurne.
- [x] Ajouter les flammes animées et halos WebGL, ainsi que les flammes SVG.
- [x] Vérifier le moteur solo Pyodide et une sauvegarde/reprise isolée.
- [x] Terminer les captures et le ciblage sur ordinateur/mobile ; corriger le scénario de clic masqué par le HUD.
- [x] Afficher les maisons et les premiers obstacles qui arrêtent la vision, tout en gardant les ennemis cachés derrière.
- [x] Vérifier aussi les bâtiments assemblés en tuiles de toit : silhouette complète dès le premier mur visible, sans élargir le ciblage des entités.
- [x] Résoudre les quatre tests de cape signalés par la suite générale ; relancer les contrôles concernés.
- [x] Documenter, valider et committer ce lot.

## 2. Cartes et relais

- [x] Utiliser un symbole spécifique aux relais sur la mini-carte, l’atlas et le détail.
- [x] Reprendre ce symbole dans les légendes et descriptions accessibles.

## 3. Monnaie, auberges et réapparition

- [x] Conserver un solde entier en unités de bronze ; 1 argent = 20 bronze, 1 or = 100 argent.
- [x] Migrer/présenter les anciens soldes et adapter achats, ventes, récompenses, échanges et affichages.
- [x] Ajouter une auberge utilisable dans chaque ville, avec un emplacement accessible.
- [x] Louer une chambre 15 bronze pour 7 jours du monde, avec repos et date de fin persistée.
- [x] Clarifier le rendu : paiement en argent → 5 bronze rendus ; paiement en or → 1 argent rendu. Afficher le paiement et le rendu avant location. Appliquer une réduction si le joueur est pauvre.
- [x] Initialiser la réapparition au spawn ; conserver un seul point actif par personnage.
- [x] Activer une auberge comme point de réapparition ; interdire de réactiver le spawn après la première auberge.
- [x] Tester mort/reprise, changement d’auberge, expiration de chambre, paiements et refus sans perte de monnaie.

## 4. Bestiaire et succès

- [x] Ajouter un choix sprite 2D / modèle 3D dans le bestiaire, avec préférence conservée. Aperçu WebGL animé autonome ; retour au sprite si la 3D est indisponible ; testé sur ordinateur/mobile et après rechargement.
- [x] Auditer les compteurs de victoires par espèce, famille, personnage et groupe.
- [x] Corriger les compteurs partagés à tort, sans fabriquer de statistiques historiques manquantes.
- [x] Ajouter de nouveaux succès cohérents avec les compteurs et les activités existantes.

## 5. Villageois et dialogues

- [x] Mesurer les pas des villageois ; corriger les déplacements faibles et saccadés.
- [x] Garder les trajectoires praticables et une interpolation continue sans traverser les obstacles.
- [x] Revoir Mira et les villageois qui donnent des directions, avec les noms actuels et des indications utilisables.
- [x] Tester les dialogues, les destinations, la présentation et les sauvegardes.

## Vérifications déjà obtenues au début du chantier

- Tests ciblés moteur/combat/patrouilles : 184 réussis avant les derniers ajouts.
- Rendu et modèles : 33 tests JavaScript réussis.
- Pyodide : torches, visibilité et sauvegarde/reprise vérifiés sans build.
- Suite générale : 2 323 tests réussis, huit ignorés, quatre échecs dans `test_skin_clearance.py` à reprendre.
- Dernière validation du lot torches/obstacles : 179 tests Python ciblés et 33 tests JavaScript réussis ; contrôles navigateur ordinateur/mobile et moteur Pyodide réussis. Les quatre tests de cape sont corrigés.

## Livraison locale et validation finale — 27 novembre 2026

Tous les points de cette checklist sont traités. Aucun build, push ou déploiement.

| Lot | Commit local principal |
| --- | --- |
| Torches, patrouilles et premiers obstacles | `8765cd7` |
| Icônes des relais | `449fdfe` |
| Bestiaire 2D / aperçu 3D animé | `a974355` |
| Bronze / argent / or, auberges et réapparition | `9ba9c36` |
| Succès cohérents et vingt nouveaux objectifs | `7d31083` |
| Villageois fluides et allure constante en diagonale | `c547ca5`, `7bb2bd5` |
| Directions des PNJ depuis les passages physiques | `9e9f948` |
| Silhouette entière des bâtiments en tuiles | `bffef0a` |
| Coût net des chambres, accessibilité et légende | `a962857` |
| Repères d’auberge et indices sans superposition | `37f4f10` |

- Suite Python complète : 2 357 tests réussis, huit ignorés ; onze échecs/erreurs
  initiaux ont ensuite tous repassé dans la relance ciblée (11 réussis).
  Neuf venaient de la fixture qui retirait les quêtes du littoral en conservant
  leur nouveau succès ; un révélait les repères trop proches ; un était une
  interruption TCP Windows 10053, également passée isolément.
- Deux régressions ajoutées pendant cette validation passent aussi : auberge
  obstruée sans prélèvement et espacement des repères des villes.
- 56 tests JavaScript réussis : atlas, bestiaire, rendu, monde vivant, entrées et
  synchronisation des déplacements. Lint sans diagnostic et budgets respectés.
- Parcours navigateur validés sur ordinateur et mobile : location par l’API
  réelle, monnaie annoncée, coût net, repos, reprise, torches, ciblage, habitants,
  dialogues et choix 2D/3D du bestiaire. Captures dans `.data/`.
- Pyodide : paiement en argent, rejeu sans double prélèvement, retour à l’auberge
  après défaite et sauvegarde/reprise solo validés sans construire le client.
- Les cinq catalogues source/export sont identiques ; projet Builder valide et
  placement des repères idempotent.

Règles détaillées : [auberges et monnaie](AUBERGES_MONNAIE.md),
[succès](SUCCES.md), [habitants](VILLAGEOIS.md),
[directions](DIRECTIONS_PNJ.md), [jour/nuit](JOUR_NUIT.md).

## 6. Compléter l’économie — 28 novembre 2026

- [x] Coter les 177 matériaux en bronze : 163 nouveaux prix, rang et rareté pris en compte.
- [x] Ajouter les récompenses monétaires des 34 quêtes ; annoncer le montant dans les dialogues et le journal.
- [x] Verser une seule fois au personnage qui rend sa quête ; conserver les anciens soldes et contrats terminés.
- [x] Exiger de nouvelles éliminations ou fabrications après renouvellement d’un objectif répétable.
- [x] Ajouter Éloi au quartier des artisans de Rosée et Lina aux quais de Brume, avec apparence de marchand.
- [x] Afficher solde, prix unitaires, totaux, quantités et valeur du butin ; conserver les filtres pendant les rafraîchissements.
- [x] Valider le prix annoncé et la position avant achat/vente ; refuser sans prélèvement les montants devenus différents.
- [x] Corriger la duplication de monnaie et d’objets lors des échanges dans une même sauvegarde partagée.
- [x] Migrer le stock réduit des anciennes caravanes pour permettre la reprise du catalogue élargi.
- [x] Vérifier les contrôles mobiles, le vrai moteur Pyodide et une ancienne sauvegarde isolée.
- [x] Valider 98 tests Python ciblés et 53 tests JavaScript ; lint et budgets de qualité respectés.

Les prix et récompenses restent éditables dans le Builder. Les règles détaillées,
repères de prix et pilotes de vérification sont dans [ECONOMIE.md](ECONOMIE.md).
Aucun build, push ou déploiement n’a été effectué.

## 7. Copier une aventure en ligne vers le solo — 28 novembre 2026

- [x] Ajouter le téléchargement du personnage connecté depuis les options.
- [x] Conserver progression, monnaie, équipement, quêtes, position, cartes et auberges.
- [x] Créer une identité solo indépendante et retirer les autres joueurs, y compris des cartes mémorisées.
- [x] Exclure comptes, mots de passe, identités de connexion en ligne et données sociales du fichier.
- [x] Vérifier les refus d'import en ligne et l'invalidité du jeton solo sur HTTP, WSGI et ASGI.
- [x] Importer réellement le fichier dans le Worker Pyodide et reprendre après rechargement avec l'API en ligne bloquée.
- [x] Vérifier le bouton sur ordinateur et téléphone ; 21 tests Python et 12 contrôles JavaScript passent.

Le parcours et les limites sont dans [TRANSFERT_ONLINE_SOLO.md](TRANSFERT_ONLINE_SOLO.md).
Aucun build, push ou déploiement n'a été effectué.
