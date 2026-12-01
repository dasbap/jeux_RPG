# Banques et dépôts personnels

Les villes disposent d’un guichet défini par `site.bank` dans le Builder.
Rosée et Brume utilisent des bâtiments existants, sans déplacement des terrains
ni des sorties. Le personnage doit être près du guichet, disponible et hors
menace pour déposer, retirer ou commander un transport. La consultation de ses
biens ne débite rien. Les données sont personnelles, y compris dans les réponses
réseau transmises par sections.

Les montants restent des entiers en bronze. Le champ historique `gold` contient
la monnaie sur soi ; `bank_accounts[player].funds` conserve les fonds bancaires,
retirables dans toute agence proche. Le survol du solde de l’inventaire indique
ces fonds. La monnaie déposée ne pèse plus dans le sac.

Les objets restent dans `bank_accounts[player].branches[site]`, séparés en
matériaux et équipements. Un retrait récupère les biens de l’agence présente,
en vérifiant la capacité avant de modifier le dépôt. Déposer une pièce portée
retire ses bonus et ceux de la panoplie sans soigner le personnage. La pièce
conserve son niveau. Un exemplaire en banque ne bloque pas la refabrication :
la forge indique où il est déposé avant l’action. Elle affiche aussi les
matériaux bancaires séparément ; elle ne les consomme jamais directement.

Un transport fait venir des objets d’une autre agence. Son devis initial vaut
2 bronze de prise en charge, plus une part par unité et par trajet. Le trajet
est le moins coûteux du graphe des passages physiques ; chaque étape pèse
`1 + niveau_de_la_carte / 10`, avec résolution du niveau hérité de la région.
La somme est arrondie au supérieur, puis multipliée par la quantité. Ces valeurs
sont éditables dans `gameplay.rules.banks`. Un devis différent, un trajet absent
ou des fonds insuffisants ne déplacent ni objets ni monnaie. Le service confirme
la livraison à l’agence de destination ; aucun transfert local vers serveur
n’est ajouté.

À partir de 200 bronze, le marchand peut proposer un paiement depuis la banque.
Le joueur autorise explicitement un achat puis le confirme dans le dialogue de
commerce. L’autorisation contient un jeton personnel, le marchand, le produit,
la quantité, le prix et une échéance de 30 secondes de monde. Elle est consommée
au paiement ; elle ne peut pas régler un autre achat. Le protocole de commandes
conserve sa protection contre le double paiement lors d’un rejeu. Les autorisations
en cours sont exclues de la copie en ligne vers solo ; les dépôts et les fonds
personnels, eux, sont conservés.

Contrôles sans build : `test_banks`, `test_bank_commands`, `test_authored_banks`,
`test_online_save_export` et `test_state_bundles`. `test/e2e/browser/verify_banks_browser.py`
effectue les dépôts, retraits, transport et consentements avec des comptes
éphémères en HTTP/Chromium. `verify_carrying_pyodide.cjs` vérifie les mêmes
fondations dans Pyodide, avec sauvegarde et reprise. Captures et rapport :
`.data/banks-integration/`.
