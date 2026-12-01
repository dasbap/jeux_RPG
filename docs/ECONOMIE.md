# Économie en bronze, argent et or

Adaptation du 28 novembre 2026. Tous les calculs utilisent un entier en bronze :
20 bronze valent un argent ; 100 argent valent un or, soit 2 000 bronze.
Les marchands débitent le prix exact et le solde est présenté dans ces trois
unités. Les règles particulières de rendu des [auberges](AUBERGES_MONNAIE.md)
restent propres à ce service. Le portefeuille initial vaut 100 bronze, soit
cinq argent ; les anciens soldes conservent leur valeur numérique.

## Butin et prix

Les 177 matériaux du catalogue sont cotés, contre 14 auparavant. Les prix
explicites déjà présents sont conservés ; les 163 nouveaux prix sont dérivés
du rang des créatures qui fournissent la ressource et de sa rareté.

| Rang de la source | Base de revente d’un nouveau matériau commun |
| --- | --- |
| E | 2 bronze |
| D | 4 bronze |
| C | 7 bronze |
| B | 12 bronze |
| A | 1 argent |
| S | 1 argent et 15 bronze |

Une ressource commune non garantie reçoit un facteur de 1,5 ; une ressource
rare reçoit un facteur de 12, ou 25 si sa chance est au plus 2 %. Lorsqu’un
même matériau provient de plusieurs créatures, sa source la plus abordable
détermine le prix. Le prix d’achat d’un nouveau matériau vaut trois fois son
prix de revente. Les prix livrés vont de 2 à 144 bronze en revente et de 6 à
432 bronze à l’achat. Ils restent modifiables dans le Builder.

Le sac affiche les quantités, emplacements et poids ; les tarifs de revente
sont consultables dans le dialogue de commerce. Le bestiaire affiche encore
la valeur de revente des ressources communes et rares. Les recettes consomment
les matériaux affichés à la forge ; vendre une ressource diminue la quantité
disponible pour fabriquer ou améliorer un équipement.

## Économie du monde vivant

Lors du réapprovisionnement de la caravane, la monnaie versée est intégralement
créditée à la localité. Le plafond historique de 500 bronze concerne désormais
la création passive de monnaie, pas l’encaissement d’un paiement. Une trésorerie
qui dépasse ce seuil à la suite d’un échange ne génère pas de monnaie passive
supplémentaire ; elle ne perd pas non plus ses recettes commerciales.

La caravane reste limitée par ses fonds, son stock disponible et sa capacité
existante. Les prix, quantités, échéances et catalogues ne sont pas modifiés.
Consulter le [plan économique](PLAN_ECONOMIQUE.md) pour les mécanismes encore
à définir ; ce plan ne constitue pas un nouveau barème actif.

## Quêtes et revenus

Les 34 quêtes possèdent une récompense explicite `reward_bronze`. Le montant
initial est au moins 15 bronze, dérivé de l’XP et du niveau conseillé et arrondi
au palier inférieur de cinq bronze. Exemples :

| Quête | Récompense monétaire |
| --- | --- |
| Protéger la lisière | 45 bronze : 2 argent et 5 bronze |
| Patrouille vétérane | 50 bronze : 2 argent et 10 bronze |
| La relève du littoral | 75 bronze : 3 argent et 15 bronze |

La récompense est annoncée dans le dialogue et le journal. Seul le personnage
qui rend sa quête personnelle reçoit la monnaie. Une requête rejouée ne paie
pas deux fois. Les anciens contrats partagés versent le montant à chaque membre,
et leur champ monétaire reste optionnel pour les anciens catalogues.

Un objectif répétable exige une nouvelle activité : les éliminations antérieures
au renouvellement et les équipements déjà fabriqués ne permettent pas une
nouvelle remise immédiate. Le Builder refuse une enquête répétable fondée sur
des indices permanents. Une quête déjà terminée avant cette mise à jour ne reçoit
pas de versement rétroactif à l’ouverture du journal.

## Commerce et échanges

Éloi se trouve dans le quartier des artisans de Rosée ; Lina sur les quais de
Brume. Garrik propose également le commerce de matériaux. Le bouton **Commercer**
ouvre le catalogue : recherche, filtre des ressources possédées, quantité du lot,
prix unitaires, total et solde disponible. Les contrôles conservent leur valeur
durant les rafraîchissements. La limite de quantité vient du réglage du Builder.

Le client annonce le prix unitaire au moteur. Si ce prix a changé, l’achat ou la
vente est refusé sans modifier monnaie ni inventaire. La position rapportée suit
la même validation que les autres interactions. Le commerce exige un personnage
vivant et disponible, à proximité, sans ennemi menaçant ni incantation.

Les échanges entre alliés conservent la quantité totale de monnaie et de
matériaux, y compris lorsque les deux personnages partagent la même sauvegarde.
La correction évite que la seconde écriture restaure le solde du donneur après
avoir crédité le destinataire. Les échanges sont possibles dans une ville physique
sûre et restent refusés pendant un combat ou un trajet.

## Sauvegarde, Builder et vérifications

Les prix et récompenses sont des entiers en bronze dans le Builder. Les valeurs
négatives, flottantes ou booléennes des récompenses sont refusées. Un ancien
catalogue sans `reward_bronze` conserve une récompense monétaire nulle.

L’export du projet conserve l’empreinte précédente du catalogue. À la reprise,
le stock réduit des caravanes est réconcilié avec ses nouvelles références :
quantités communes conservées, nouvelles références à zéro, anciennes références
retirées de ce stock. Les trésoreries, événements, états des villes et inventaires
des personnages sont conservés.

Le générateur `scripts.author_economy` complète les prix et récompenses manquants
sans écraser les réglages existants. Après édition, utiliser le chemin habituel
de validation et `scripts.export_builder_project`.

Contrôles sans build : tests Python d’économie/récompenses/monde vivant, pilotes
`test/checks/verify_economy.py` et `test/e2e/browser/verify_economy_browser.py`, moteur Pyodide avec
`test/e2e/node/verify_economy_pyodide.cjs`, et ancienne sauvegarde isolée avec
`test/checks/verify_economy_migration.py --baseline a0303c3`. Ce dernier vérifie un solde
de 2 345 bronze et sept peaux conservés, avec la quête passée toujours terminée
et sans paiement supplémentaire.

Validation finale : 98 tests Python ciblés et 53 tests JavaScript réussis, parcours
HTTP dans le navigateur sur ordinateur et mobile, scénario solo natif et Pyodide,
ancienne sauvegarde reprise, lint sans diagnostic et budgets de qualité respectés.
Le générateur est idempotent et les cinq catalogues source/export sont identiques.
