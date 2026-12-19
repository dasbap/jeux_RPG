# Lot 03 — Inventaire, monnaie et banques

Base : d0e9bf4 ; appliquer après les lots 01 et 02. Aucun changement de
catalogue, de barème, de sauvegarde ou de protocole réseau.

| Case | État après lecture et proposition |
| --- | --- |
| I01–I04, I08, I11–I18 | Déjà couverts par les tests existants ; à rejouer. |
| I05 | Valeurs actuelles documentées dans SAC_ET_CHARGE.md ; pas de nouveau barème. |
| I06 | Le poids des pièces existe dans carrying.weight ; test dépôt/retrait ajouté. |
| I07 | Emplacements et charge distincts dans renderInventory ; conserver. |
| I09 | Soldes dans renderMarket et renderBank ; parcours Chromium à rejouer. |
| I10 | Solde bancaire dans le titre du solde porté ; parcours Chromium à rejouer. |
| I19 | Barème existant quantité, distance, danger dans banks.transfer_rate ; conserver. |
| I20 | Accord explicite en première personne dans le dialogue de commerce ; test DOM et navigateur à rejouer. |
| I21 | Forge : test existant. Commerce : nouveau test des matériaux bancaires non vendables. Autres services non audités exhaustivement. |

Le consentement bancaire reste en deux actions dans le dialogue existant :
autorisation limitée à une offre, puis conclusion de l'achat. Aucun prélèvement
à la première action, aucune popup supplémentaire. Le serveur vérifie le jeton,
le marchand, le prix, la quantité, l'échéance et le solde. Un sac plein ne doit
ni consommer le jeton ni débiter le compte. Les montants existants sont conservés.

Les tests ajoutés sont à lancer dans le dépôt complet ; ils ne sont pas déclarés
réussis dans ce rapport. Aucun export Builder ni build nécessaire pour ce lot.
