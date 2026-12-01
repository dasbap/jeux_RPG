# Lot 05a — Endurance physique, fatigue et récupération

Base : `19995f0d986b89b1fadb0b32dfae41b1bf649ac8`, PR 110.
Références : skill rpg-normalisation (univers et PNJ, application et contrôles),
skills rpg-gameplay-engine et rpg-web-client, décisions utilisateur du 1er décembre.

## Décisions confirmées

Taux en pourcentage de la capacité maximale par minute **réelle** ; conversion
unique de l'horloge de jeu par `progression.RATIO`.

| Activité | PV | Endurance physique | Mana, aura et autres énergies non religieuses | Foi |
| --- | ---: | ---: | ---: | --- |
| Marche | 1 | 0 | 1 | 0 |
| Combat actif | 1 | 0 | 1 | 0 |
| Inactivité | 1 | 1 | 2 | 0 |
| Repos | 15 | 10 | 2 | 0 |
| Méditation | 1 | 4 | 10 | 0 |
| Prière | 1 | 2 | 0 | Selon prière |

## État et choix provisoires

L'attribut `Endurance` de `basic_stat.py` reste une résistance physique et ne
change pas avec l'effort. La réserve `Stamina` est persistée individuellement
dans `party.fatigue` et projetée parmi les énergies affichées. Cela évite de
modifier les tables des classes, les énergies historiques et leur chargement.
Les anciens personnages acquièrent une réserve initialement pleine ; augmenter
sa capacité ne remplit pas automatiquement la nouvelle place disponible.

Valeurs initiales non imposées par l'utilisateur, éditables dans le Builder :
50 + 5 × attribut Endurance (base), 0,05 point par case réellement parcourue,
3 points pour une frappe physique simple, 5 pour une compétence PHYSICAL.
Le délai est multiplié par `1 + (3 - 1) × (1 - réserve/capacité)^2`. La vitesse
est divisée par ce facteur ; même épuisé, un personnage peut marcher. Les
frappes simples sont physiques lorsque le profil utilise la Force ; les sorts
et compétences sacrées conservent leurs coûts d'origine. Une compétence physique
peut consommer simultanément son énergie d'origine et l'endurance.

Les activités sont exclusives. Une action, un déplacement effectif ou une
perte de PV interrompt une activité de récupération ; une menace active la
refuse. Un personnage à terre ne récupère pas. Les ordres gratuits de repos
ne soignent plus instantanément. Le service payé des auberges et la reprise
après défaite restent des services distincts ; ils ne rechargent plus la foi.

La foi (`Foie` dans la sérialisation historique) est gagnée provisoirement en
prière individuelle, en réutilisant la formule de récupération de l'ancien
moteur uniquement pendant cette activité. Ce n'est pas la formule religieuse
finale : multiplicateurs d'Église, allégeance, rang, renommée et capacité de foi
sont réservés au lot 05b. Les nouveaux personnages commencent avec une foi vide.
Les gains historiques lors des montées de niveau restent à normaliser (D20).

Le groupe facultatif `gameplay.rules.fatigue` permet de conserver le moteur
historique pour les catalogues qui ne l'activent pas. Le catalogue source et
le miroir runtime reçoivent la même déclaration, sans exécuter de build/export.
Le transfert en solo conserve la réserve et le chronomètre personnels.

## Vérifications et limites

- Tests unitaires de récupération, fractions, coût physique, coût de distance,
  mort, interruption, fatigue, copie JSON et ancien catalogue.
- Contrôler dans le dépôt complet les commandes `recovery`, `strike`, `skill`,
  `move_axis`, `walk`, `battle_move`, `stop_move` et les chemins de position des
  interactions, en solo et en ligne. Tester les diagonales et rapports retardés.
- Vérifier les quatre actions dans l'interface desktop/mobile, le HUD, les
  raccourcis et les captures WebGL. Aucun navigateur complet validé ici.
- Les voyages historiques par carte régionale, la course, les coûts des actions
  non physiques autres que les attaques, et les durées des actions instantanées
  (artisanat notamment) restent à étendre ; le présent patch ne les prétend pas
  terminés. Les PNJ et invocations gardent leur fonctionnement historique.
- RL05/RL06/RL07/RL08/RL10/RL11 et D16/D17/D19/D20 restent ouverts là où les
  décisions ou systèmes correspondants sont nécessaires. Pas de nouveau
  panthéon, de transport magique, de build, de modification de sauvegarde réelle
  ou de déploiement.
