# Sac et charge

Le Builder conserve les règles dans `content.gameplay.rules.inventory`, les
catégories, tailles de pile et masses unitaires dans `gameplay.materials`, et
la masse des équipements dans `gameplay.recipes.weight_grams`. Les masses sont
stockées en grammes et présentées en kilogrammes. `scripts/author_carrying.py`
initialise les valeurs manquantes sans remplacer les réglages personnalisés.

Le sac initial dispose de 40 emplacements partagés : bois et minerai par 2,
plantes et peaux par 15, crocs, carapaces et essences par 5. Une pièce en réserve
occupe une place ; une pièce équipée ne prend pas de place dans le sac. Les
objets de quête n’occupent pas de place. Les carnets des menus restent des
informations personnelles, sans objet matériel ajouté à l’inventaire.

La charge inclut le sac vide, les ressources, l’équipement porté et rangé, et
les pièces de monnaie détenues. Référence de conception : 48 livres du
[FM 21-18](https://www.moore.army.mil/infantry/doctrinesupplement/atp3-21.8/PDFs/fm21_18.pdf),
soit 21,772 kg avant ralentissement. La vitesse décroît linéairement jusqu’à
l’arrêt à 1,5 fois cette charge, soit 32,658 kg. Ce réglage est une règle de jeu.

Hypothèses de dimensions : bûche de 33 cm et diamètre 10 cm à 650 kg/m³,
soit 1,685 kg ; fer tenant dans une main, 8 × 5 × 3 cm à 7,874 g/cm³,
soit 0,945 kg. La densité du bois varie selon l’essence et son humidité
([USDA](https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr113/ch03.pdf)) ;
la densité du fer est documentée par l’[USGS](https://pubs.usgs.gov/tei/822/report.pdf).

Équilibrage initial autonome : sac vide 1 kg, monnaie 5 g par pièce ; quatre
améliorations de 10 places, aux prix de 200, 600, 1 800 et 5 400 bronze. Le
marchand propose le remplacement ; le moteur vérifie sa proximité, son rôle,
la disponibilité, le devis et les fonds. Le niveau du sac est persistant et
personnel, y compris lors d’une copie en ligne vers solo.

La capacité est contrôlée avant achat, transfert, dépeçage, remplacement ou
rangement d’équipement. Un refus conserve les biens et la monnaie. Les vieux
catalogues sans règles de sac gardent leur comportement historique. Un ancien
stock dépassant la nouvelle capacité est conservé ; les actions qui le réduisent
restent possibles. La surcharge bloque la marche, mais permet de jeter des
ressources pour repartir. Les consommations d’artisanat ne prennent que les
matériaux sur soi.

Validation sans build : `test_carrying`, `test_carrying_movement`,
`test_authored_carrying`, tests des équipements, mouvements et export solo ;
`verify_journal_browser` vérifie les piles, le poids, l’achat réel d’un sac et
le retrait d’une ressource. `verify_carrying_pyodide.cjs` charge une archive des
sources en mémoire et vérifie commandes, refus, paiement, XP unique et reprise.
