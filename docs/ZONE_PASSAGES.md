# Passages entre zones et Lisière

La carte détaillée des zones affiche en rouge les passages physiques vers une autre zone. Le libellé indique la destination et la carte de départ. Un clic rejoint la sortie à pied lorsque le personnage se trouve sur cette carte ; sinon, le message précise quelle carte rejoindre d’abord. Aucune téléportation ni ouverture automatique de l’atlas n’est ajoutée.

La mini-carte reprend la distinction : rouge pour une autre zone, jaune pour un passage interne. Les repères rouges et leurs boutons permettent aussi de marcher jusqu’à la sortie. Les actions sont utilisables au clavier.

L’atlas sépare la vue du monde et le détail d’une zone : un seul plan est visible. Le menu permet de choisir une zone, de revenir à la zone actuelle et de rechercher ou filtrer les lieux. Les PNJ sont bleus et marqués « P », y compris sur la mini-carte ; les cartes sont vertes, les ateliers dorés et les rencontres orangées. La couleur est accompagnée d’un symbole.

Les relais de diligence utilisent un cheval « ♞ » doré sur les trois niveaux de carte. L’atlas permet de filtrer les relais ; leurs arrêts sont identifiés depuis la configuration des diligences, et non depuis leur nom affiché.

Les plans sont schématiques, disposés en branches orthogonales sans croisement. Chaque connexion connue est représentée une fois. Lorsqu’une connexion ferme une boucle, une feuille « Accès vers… » renvoie au lieu déjà affiché : elle ne crée aucun passage supplémentaire. Cliquer ou utiliser Entrée sélectionne la destination et la recentre ; seule l’action de déplacement explicite engage la marche. Les flèches conservent le sens réel des liaisons et les sorties physiques rouges restent accessibles depuis leur carte de départ. Le cadrage initial privilégie des noms lisibles ; le zoom, le glisser et le recentrage permettent d’explorer le plan complet.

Validation du menu : `node --test test/e2e/ui/verify_atlas.cjs test/e2e/ui/verify_world_camera.cjs`, puis `node test/e2e/browser/verify_atlas_browser.cjs` et `node test/e2e/browser/verify_region_camera.cjs`. Les tests contrôlent notamment l’absence de croisements entre branches distinctes, la représentation de toutes les liaisons, les cycles, les sens uniques, les renvois sans déplacement et la saisie conservée après rafraîchissement. Le scénario navigateur couvre ordinateur, écran large et formats mobiles.

L’audit de la Lisière a corrigé deux problèmes :
- Le passage vers Rosée rejoint désormais les remparts avec un retour physique réciproque.
- L’entrée de la grotte conduit au Seuil des Oubliés, avec un retour vers la Lisière. La sortie depuis le Trône de l’Oubli reste à sens unique : entrer par la Lisière ne permet plus de contourner le labyrinthe et d’atteindre directement le boss.

Le passage vers le campement gobelin appartient toujours à la zone Lisière. Le Col des Guetteurs reste accessible dans les deux sens. Les couloirs d’accès ont été dégagés et toutes les entrées/sorties sont vérifiées par `map_playability.issues`.

Sources : `projects/authored/`, export vers `jeuxRPG/maps/`. L’auteur reproductible `scripts/refine_lisiere.py` conserve les identifiants des cartes et routes existantes. Les repères sont calculés depuis les sorties physiques et les zones logiques par `zone_navigation.py`.

Vérification : `python -m pytest test/world/test_zone_navigation.py`, puis `python test/e2e/browser/verify_coaches_browser.py --passages`. Le scénario navigateur utilise une base temporaire et vérifie la couleur des sorties, les destinations, l’affichage mobile, la marche jusqu’à la porte et la sauvegarde dans la première salle de la grotte.
