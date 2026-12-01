# Journal du client

Les sources du client utilisent le journal illustré dans les dix rubriques :
personnage, équipement, inventaire, quêtes, cartes, bestiaire, succès, social,
guide et options. Le fond provient des assets conservés dans
[`projects/ui/journal`](../projects/ui/journal/README.md).

## Fonctionnement

`journal_ui.js` déplace les vues et les contrôles existants dans les deux pages,
puis restaure leur emplacement à la fermeture. Les données restent celles du
moteur et les actions conservent leurs gestionnaires. Les filtres, recherches et
sous-pages changent avec la rubrique et sont placés au-dessus du livre. Les
marque-pages latéraux changent de bord selon la rubrique sélectionnée.

`journal.css` limite chaque page à sa surface de papier. Les listes longues
défilent dans leur page. Les marque-pages recouvrent légèrement les bords pour
éviter un espace entre le papier et leurs attaches. Les couleurs du texte sont
adaptées au papier clair. Retour conserve l’historique des rubriques ; Échap
ferme le journal et le focus reste dans le dialogue ouvert.

L’inventaire affiche les objets possédés, les piles par type, les emplacements
communs et la charge totale, y compris l’équipement porté et la monnaie.
Les objets de quête n’occupent pas d’emplacement. Les filtres distinguent
consommables, objets de quête, ressources et équipement. Le filtre Ressources
regroupe les matériaux récoltés et les butins de monstres sans sous-catégorie. Le détail d’une
ressource permet de jeter une quantité choisie ; le marchand propose les sacs
plus grands dans son dialogue de commerce, séparé du journal. Les règles et poids
sont éditables dans le Builder, voir [le sac](SAC_ET_CHARGE.md).
Les actions d’équipement restent dans leur rubrique. Le bestiaire présente une
créature sur les deux pages et conserve les
aperçus 2D et WebGL 3D existants. Le guide accueille le tutoriel adaptatif.

La fiche Personnage présente la description de classe du Builder, l’XP restante
et la renommée des services confirmés par les PNJ ; une forte statistique ne crée
pas de renommée. Les compétences futures sont limitées aux cinq niveaux suivants.
Le catalogue d’équipement conserve les recettes découvertes sur place ; une pièce
connue peut être comparée sans pouvoir être équipée tant qu’elle n’est pas possédée.
La comparaison au survol et au clavier montre les valeurs des deux pièces.
Les pièces portées ou rangées se vendent dans le dialogue du marchand ; leurs
bonus sont retirés sans rendre de vie. Le prix de base et les cartes de découverte
sont éditables dans le Builder.

## Cartes

Le tracé SVG existant est conservé, sans panneau ni fond derrière la carte :
les chemins sont dessinés directement sur le papier. La surface de dessin et
les gestes restent contenus dans la page droite. La barre « + / − / Recentrer »
est supprimée du HTML et de ses gestionnaires.

La vue Monde affiche initialement le graphe entier. Cliquer de nouveau sur
Monde restaure ce cadrage. Les mises à jour des données conservent un cadrage
choisi manuellement. La molette zoome, le glissement déplace la carte et le clavier
conserve les flèches, `+`, `−` et `Home`. Les sorties et les actions de déplacement
restent celles de l’atlas existant.

## Validation sans build

- `node --test test/e2e/ui/verify_journal.cjs` : vues réelles, unicité des identifiants,
  filtres natifs, saisie conservée, navigation, fermeture et contrôles de carte.
- `python test/e2e/browser/verify_journal_browser.py` : serveur local temporaire, compte
  de test éphémère, dix rubriques, transactions équiper/déséquiper, bestiaire 3D,
  contraste du texte, attaches des marque-pages, cadrage complet, zoom et
  glissement, absence de barre et carte transparente contenue dans la page.
- Le pilote navigateur contrôle les formats 1440 × 960, 1920 × 1080 et 844 × 390.
  Il écrit ses captures et son rapport dans `.data/journal-integration/`.
- `pytest test/assets/test_journal_assets.py` : accès aux fichiers statiques sans ouvrir
  la base des joueurs. Les fichiers du journal sont déclarés pour le serveur et
  la préparation des clients embarqués ; les types PNG et SVG sont reconnus
  dans Electron et Android.

L’intégration est vérifiée sur les sources. Aucun client installé n’a été
reconstruit, aucune application préparée ni déployée. Le format portrait étroit
n’a pas reçu une validation complète ; le petit format testé est en paysage et
peut nécessiter de faire défiler le journal verticalement.
