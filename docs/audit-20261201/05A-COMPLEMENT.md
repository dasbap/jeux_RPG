# Lot 05a — Complément endurance et fatigue

À appliquer après `05a-energies-fatigue.patch`, lui-même établi sur le commit
`19995f0d986b89b1fadb0b32dfae41b1bf649ac8`. Ce correctif n'est pas un remplacement.
Les taux de récupération approuvés ne changent pas.

## Écarts et corrections

- Majeur : aucune allure de course distincte. Ajouter la commande `pace`,
  validée par le moteur, et le bouton Courir/Marcher. La vitesse de course est
  1,5 fois la vitesse de marche après application des autres pénalités ; le coût
  d'endurance par case est triplé. Départ en course à partir de 10 % de réserve,
  retour à la marche à épuisement ou en dissimulation. Changer d'allure à l'arrêt.
- Majeur : les déplacements régionaux ne consommaient pas d'endurance. Prélever
  2,5 points par minute de trajet à vitesse de référence (minute **de jeu**,
  et non minute réelle). Le temps effectivement parcouru est limité au segment
  courant et divisé par son facteur de durée. Une diligence ou une attente ne
  consomme rien. Le temps de chaque nouvelle liaison est multiplié par le
  facteur de fatigue du membre vivant le plus lent ; le facteur reste fixe
  pendant la liaison, y compris au demi-tour, pour préserver ses distances.
- Majeur : le dépeçage et la fabrication ne vérifiaient pas la réserve physique.
  Coût initial de 2 points par action et délai de récupération basé sur le
  délai d'action existant et la fatigue avant consommation. Refuser avant le
  prélèvement si l'effort est impossible. L'objet ou le butin est livré à la
  réussite de l'action ; il n'existe pas encore de file de fabrication différée.
- Majeur : un retour à la vie pouvait recevoir du crédit pour une période
  passée à terre. Réinitialiser le chronomètre de récupération à cette reprise.
- Mineur : annuler l'allure de course lors d'une activité de récupération ou
  d'un trajet régional et empêcher une reprise immédiate de course en cachette.

Les coûts, multiplicateurs et seuils supplémentaires sont des valeurs de
travail choisies pour l'alpha, modifiables dans le Builder. Le catalogue source
et son miroir runtime sont alignés ; les six nouveaux paramètres manquants dans
un ancien groupe fatigue reçoivent leurs valeurs par défaut au chargement.
Aucun taux de repos, de méditation, de prière ou d'inactivité n'est modifié.

## Vérification

Tests isolés : ancien lot 05a et complément ; consommation de course, retour à
la marche, dissimulation, coût de trajet indépendant du nombre de polls,
exclusion des transports passifs, segment partiel, vitesse d'équipe, coût et
délai des travaux, refus et absence de récupération pour le temps passé mort.
À confirmer dans le dépôt complet : intégration des commandes et du Builder,
forge, dépeçage, transitions, itinéraires et prédiction WebGL, transfert et solo.
Les tests isolés ne constituent pas une preuve de fonctionnement du navigateur,
ni un contrôle des performances globales. Pas de CI, build, export ou push.

Restent au lot 05b : véritable source religieuse de foi, prières en Église,
allégeance, rangs et résurrection des PNJ. Les tours et disciplines appartiennent
au lot 05c. Les effets physiques des autres actions et les animations de posture
pourront être affinés après validation des parcours complets.
