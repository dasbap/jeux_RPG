# Monnaie, auberges et réapparition

Tous les montants sont des entiers en bronze. Une pièce d’argent vaut 20 bronze ;
une pièce d’or vaut 100 argent, soit 2 000 bronze. Le nom technique `gold` reste
dans les sauvegardes et les API pour leur compatibilité. Les anciens montants
gardent leur valeur numérique en bronze : soldes et prix restent comparables.
L’inventaire, les marchands, les échanges et les messages présentent les unités.
Les prix du butin, les revenus de quêtes et le commerce par quantité sont décrits
dans [l’économie complète](ECONOMIE.md).

Chaque ville dispose d’un aubergiste accessible, marqué par une lune sur les cartes.
Les positions des nouveaux repères de ville sont enregistrées dans le Builder
avec un espacement suffisant ; ajouter l’auberge ne décale plus les indices du
littoral sur des points déjà occupés.
La chambre coûte normalement 15 bronze pour sept cycles jour/nuit du monde.
La durée ne dépend pas du nombre de connexions. Prolonger ajoute sept jours à
la fin du séjour en cours. Se reposer pendant le séjour restaure les points de vie,
les énergies et les compétences. Il faut approcher vivant et sans menace ennemie.

Le panneau annonce le paiement et le rendu avant la location. Le joueur choisit
parmi ses pièces disponibles et voit séparément le coût net réellement débité :

- 15 bronze : aucun rendu ;
- une pièce d’argent : cinq bronze rendus ;
- une pièce d’or : une pièce d’argent rendue, selon la règle demandée, soit un
  coût net de 1 980 bronze ;
- moins de 15 bronze : tarif réduit égal au solde disponible, zéro compris.

Le serveur vérifie le montant annoncé. Un prix devenu différent refuse la
commande sans prélèvement. Un identifiant de commande rejoué ne repaie pas.
Une auberge dont l’emplacement est obstrué ne peut pas vendre une chambre.

Le point initial est le spawn. La première conversation avec un aubergiste,
une location ou le choix explicite du point active cette auberge. Chaque
personnage conserve un seul point : un nouveau choix remplace le précédent.
Le spawn ne peut plus être sélectionné ensuite. La fin du séjour bloque le repos,
mais conserve le point de réapparition. Une défaite complète rend la vie et ramène
au point actif ; en groupe, le combat partagé revient au point du meneur, sans
modifier les points personnels des autres membres.

Les deux auberges actuelles réutilisent des bâtiments existants : Premières
Lueurs à Rosée et Ancre Dorée à Brume. Le Builder expose le drapeau `inn` sur
les PNJ ; une nouvelle ville peut donc recevoir le même service sans nouveau code.

Validation locale : `test/checks/verify_inns.py` (API réelle, navigateur, SQLite),
`test/e2e/node/verify_inns_pyodide.cjs` (moteur solo et reprise), tests `test_inns.py`,
`test_money.py`, `test_state_bundles.py` et régressions économie/combat.
