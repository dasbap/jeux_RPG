# Contre-audit de normalisation du 4 décembre — instantané historique

> **Périmètre figé :** base du contrôle `4f6f4f1`, branche `rpg/normalisation-111`. Ce rapport n'est pas une preuve sur le HEAD ultérieur `a7bb5d9`. Ses cases cochées décrivent les vérifications réalisées à cette base uniquement. Pour l'état documentaire consolidé au 4 décembre, consulter [ETAT_DOCUMENTATION.md](ETAT_DOCUMENTATION.md).

Les critères de l’[audit historique](audit-20261128/NORMALISATION.md) et les décisions consignées dans [le suivi A111](normalisation-111.md) servent de référence. Les scénarios ci-dessous ont été relus dans les catalogues livrés, le moteur et le client.

| Priorité | Domaine | Contrôle et résultat |
| --- | --- | --- |
| Majeure | Menus et sauvegardes · N11 | Corrigé. L’effacement AppData publie la base vide avant le nettoyage des copies. Un test empêche une restauration obsolète si le disque bloque la purge. Un refus avant publication préserve la sauvegarde active et l’ancienne copie navigateur. |
| Majeure | Dialogues et savoir local · N06/N10 | Corrigé dans le périmètre des premières relations. Les gardes et guildes de Rosée et Brume ont une relation neutre dans chaque sens. Les affiliations proviennent des rôles des PNJ. Une relation apparaît après la découverte de la faction et reste propre au personnage. Le Builder rejette les factions mal référencées. |
| Majeure | Mémoire et confiance · N06 | Corrigé. Les PNJ ordinaires ne réutilisent pas la mémoire personnelle des rencontres. Le carnet indique les services rendus et décrit les échanges sans convertir leur nombre en niveau de confiance. |
| Majeure | Inventaire et économie · N16 | Les vérifications de production et de financement comparent les références aux données du moteur. L’activation des budgets mondiaux, la provenance des lots et les contrats de financement restent à traiter. |
| Majeure | Inventaire du Builder · N15 | Corrigé pour le rapport dérivé. L’inventaire CI extrait les faits narratifs, profils, relations et productions depuis les ressources du projet. Les exceptions ciblées demandent encore un schéma et des règles de validation. |
| Mineure | Journal, équipement et cartographie · N11/N17 | Les tests de journal, de comparaison d’équipement et de navigation permettent de contrôler les parcours déjà couverts. Les états visuels et la lecture à deux sessions restent à éprouver en situation réelle. |

## Checklist de la nouvelle passe

- [x] Tester l’effacement natif interrompu et le refus avant publication.
- [x] Vérifier une relation issue des cartes livrées avant et après découverte, puis avec un autre personnage.
- [x] Refuser une relation dirigée vers une affiliation inconnue à la validation du projet. Éditer le profil et l’affiliation depuis le formulaire PNJ et vérifier que la modification ne transforme pas le profil en texte.
- [x] Supprimer le seuil automatique de confiance et la mémoire des rencontres des PNJ ordinaires, avec régressions dédiées.
- [x] Étendre l’inventaire généré aux sources narratives et configurer son test sans dupliquer les données du monde.
- [ ] Auditer une ancienne sauvegarde Windows réelle sur une copie de test.
- [ ] Reprendre les critères transversaux A111 liés au réseau, à la lisibilité et à la continuité temporelle solo/en ligne.
- [ ] Rejouer les 93 règles historiques, avec les exceptions documentées et les preuves par règle.
- [ ] Confirmer les règles nécessaires à l’activation économique globale, aux réactions de confiance, à l’évolution des factions et à la résurrection.

## Décisions de contenu

La neutralité entre chaque garde et sa guilde locale constitue le point de départ choisi pour les groupes déjà présents. Elle ne modifie aucun combat, aucun accès et aucun autre rapport diplomatique. Les relations à longue distance, les alliances et l’hostilité restent indéterminées. Les profils et relations figurent dans les cartes du Builder et leur export livré.

Les tests Python chargent les cartes exportées pour contrôler la découverte, valident le projet authored et vérifient la dérivation de l’inventaire. Les tests Node simulent notamment une copie Windows impossible à supprimer. Les vérifications Windows réelles et la CI du commit de cette reprise restent distinctes de ces résultats locaux.
