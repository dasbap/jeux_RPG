# Carnet des créatures

Le monde courant active `gameplay.rules.bestiary` dans le Builder. Les anciens
catalogues peuvent conserver leur présentation historique ; le commutateur
`enabled` permet de l’activer explicitement. Le générateur
`scripts/author_bestiary_notes.py` ajoute les réglages manquants et des comptoirs
de guilde à Rosée et à Brume, sans remplacer les valeurs personnalisées.

La connaissance provient des éliminations de l’espèce concernée, issues de
l’historique personnel. Aucun total global de créatures n’est réparti entre les
espèces. Les seuils initiaux sont modifiables :

| Éliminations | Informations du carnet |
| --- | --- |
| 0 | Nom, illustration 2D/3D, habitats découverts, capacités observées |
| 1 | Rang, PV, attaque, expérience et matériaux communs |
| 5 | Caractéristiques, faiblesses et résistances |
| 15 | Relevés détaillés des probabilités et matériaux rares |

Une capacité préparée par une créature est notée immédiatement pour les
personnages vivants qui la voient réellement, avec la vision et les obstacles
du moteur. Les capacités non observées restent cachées, même à forte connaissance.
Les champs inconnus sont masqués côté moteur et présentés comme inconnus dans
le journal, sans fausses valeurs numériques.

La guilde vend des copies de ses relevés. Le prix initial est 40 bronze pour le
rang E, doublé à chaque rang suivant ; le prix de base est éditable. Le devis,
la proximité, la disponibilité et la monnaie sont vérifiés avant paiement.
Un renseignement déjà acheté ne se paie pas une seconde fois. Il révèle les
informations de la fiche et les noms des habitats répertoriés, sans augmenter
les éliminations ni le niveau de connaissance. Connaître le nom d’un habitat
par un relevé ne le marque pas comme exploré et ne crée pas de déplacement.

Les notes sont personnelles, persistées dans `bestiary_notes`, absentes des
états bruts publics et conservées pour leur propriétaire dans la copie en ligne
vers solo. Le transport réseau expose seulement la fiche du personnage concerné
et les offres de la guilde proche. Les actions ne construisent aucune application.

Validation : `test_bestiary_knowledge`, `test_authored_bestiary_notes`,
`test_state_bundles`, `test_online_save_export` et `verify_bestiary.cjs`.
`test/e2e/browser/verify_banks_browser.py` couvre également la guilde : fiche inconnue,
aperçu 3D, achat réel et fiche renseignée avec zéro élimination.
`verify_carrying_pyodide.cjs` vérifie achat, paiement, sauvegarde et reprise
avec le moteur source chargé en mémoire.
