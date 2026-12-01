# Corrections de normalisation — suivi local

Demande de correction du 28 novembre 2026, après le
[recheck](RECHECK_NORMALISATION.md). Aucun build demandé.
Chaque défaut logique reçoit une régression avant correction, puis ses contrôles.
Les cases ne sont cochées qu’après validation ; un chantier peut rester partiel.

## File de travail

- [x] N01 — Commerce dans une interaction dédiée, séparée de l’inventaire.
  Régression rouge puis verte ; 14 tests menus/équipement passent. Achat réel
  HTTP, solde, contraste, fermeture Échap et dix menus vérifiés dans Chromium.
- [x] N02 — Informations municipales et réserves accessibles aux bons guichets,
  filtrées côté moteur ; aucune fuite à distance. Quatre guichets intégrés et
  exportés avec autorisation explicite. 21 tests moteur, 7 tests UI et les trois
  parcours HTTP/navigateur (rue, mairie, entrepôt) passent.
- [x] N07 — Compétences futures limitées à +5, description de classe éditable,
  XP restante et renommée globale des services reconnus. Les statistiques de
  combat ne donnent aucune renommée. Alias de quête compté une seule fois et
  progression personnelle testés ; descriptions et récompenses exportées.
  La fiche réelle passe dans Chromium. Reconnaissance locale et factions : N06.
- [x] N05 — Répliques RP et générateurs ; accord avant réponse longue.
  Consentement préalable aux sujets de plus de 400 caractères : 18 tests
  narratifs passent, faits personnels préservés et absence de révélation avant accord.
  Répliques identifiées, marchande et aubergistes réécrits ; générateurs actualisés.
- [x] N12 — Notes personnelles séparées des paroles des PNJ, éditables dans le
  Builder ; engagements RP dans le dialogue, contact nommé et page sélectionnée
  mise à jour avec la progression. 17 tests de journal/équipement et 55 tests
  narration/Brume/normalisation/succès passent ; objectifs et récompenses préservés.
- [x] N03 — Sac de 40 places, piles et catégories, charge incluant l’équipement,
  ralentissement et surcharge autoritaires, retrait de ressources et quatre
  améliorations chez le marchand. Valeurs éditables dans le Builder, contenu
  enregistré et exporté localement. Régressions de capacité, refus atomiques,
  vitesse, devis et copie personnelle passent ; parcours Chromium réel et
  sauvegarde/reprise Pyodide passent sans build. Voir `docs/SAC_ET_CHARGE.md`.
- [x] N14 — Vente et découverte des équipements ; comparaison ; forge.
  Vente des pièces portées/rangées corrigée sans soin ni double paiement ;
  catalogue découvert par lieu, conservé personnellement, et pièces connues
  non équipables sans possession. Comparaison des deux pièces au survol/clavier.
  26 tests moteur et 22 tests UI passent ; vente réelle HTTP vérifiée dans
  Chromium. Prix et lieux éditables/exportés. Information bancaire distincte et
  avertissement avant refabrication raccordés avec N04 ; seuls les matériaux sur
  soi peuvent être consommés.
- [x] N08 — Bestiaire personnel progressif (1/5/15 éliminations), capacités
  notées avec vision réelle, informations inconnues masquées et relevés achetés
  à la guilde sans augmenter la connaissance de chasse. Réglages et comptoirs
  de Rosée/Brume exportés. 50 tests moteur/catalogue et 20 tests ciblés de
  confidentialité/protocole/transfert passent ; achat et affichage 2D/3D
  vérifiés dans Chromium, sauvegarde/reprise vérifiée dans Pyodide.
  Voir `docs/BESTIAIRE_CONNAISSANCES.md`.
- [ ] N10 / N06 — Carnet des PNJ, services, confiance et informations connues.
- [ ] N17 — Carte personnelle : zones inconnues entièrement masquées, découvertes
  persistantes et itinéraires renseignés par les PNJ, distincts de l’exploration.
  Priorité donnée à la précision utilisateur : aucun emplacement « ??? ».
- [ ] N11 — Options, favoris, FPS, modes de fenêtre et suppressions confirmées.
- [x] R01 — Téléchargement en ligne vers solo dans la politique Electron.
  Régression sur le callback réel rouge puis verte ; 8 tests Electron passent.
  Les deux noms autorisés passent ; mauvaise origine, nom, taille restent refusés.
  Correction des sources uniquement, sans reconstruction du client installé.
- [x] N13 — Récompenses XP uniques des succès, base facile 20 XP et montant
  croissant avec difficulté, nombre et rang. Barème individuel éditable dans le
  Builder. Paiement persistant par personnage, alias de succès, rechargement et
  répétition de commande couverts par 23 tests succès/récompenses.
- [x] N04 — Banques par établissement, fonds personnels interagences, dépôts
  d’équipements et matériaux, transport selon quantité/distance/danger, devis et
  autorisation unique pour les gros achats. 30 tests banque/équipement/transfert/
  protocole passent ; parcours Chromium et sauvegarde/reprise Pyodide passent.
  Guichets et paramètres exportés localement. Voir `docs/BANQUES.md`.
- [ ] N15 — Faits RP et exceptions dans le Builder, documentation dérivée.
- [ ] N16 / N09 — Bases d’économie, religions et secours ; respecter les sujets différés.
- [ ] Recheck de l’ensemble corrigé et bilan des points encore ouverts.

## Ressources confirmées et questions ouvertes

- Capacité initiale du sac : **40 emplacements**, commune aux catégories.
  Objets de quête et carnets hors capacité.
- Quantité par emplacement : bois et minerais **2** ; plantes et peaux **15** ;
  crocs, carapaces et essences **5**.
- Charge : référence de conception FM 21-18, 48 livres (environ 21,8 kg) avant
  ralentissement ; arrêt à 1,5 fois cette charge selon la demande (environ 32,7 kg).
  La référence militaire inclut le matériel porté et équipé.
- Bois : une bûche ; minerai : volume de fer tenant dans une main, selon la
  précision utilisateur. Références de dimensions retenues pour le jeu : bûche
  cylindrique 33 cm × diamètre 10 cm à 650 kg/m³, environ 1,7 kg ; fer
  8 × 5 × 3 cm à 7,874 g/cm³, environ 0,95 kg. Ces paramètres seront éditables.
- Export local du contenu de la checklist autorisé explicitement par l’utilisateur,
  après refus automatique initial. Quatre guichets enregistrés et exportés ; aucun
  build ni déploiement. Plan : `.data/municipal-services-plan.json`.
- Succès : gain unique dépendant de la difficulté ; référence facile confirmée :
  tuer un gobelin rapporte **20 XP de succès**, en plus des gains de combat existants.
- **Autonomie d’équilibrage confirmée par l’utilisateur le 28 novembre** :
  définir seul les autres valeurs, formules et tarifs, en les documentant et en
  les laissant éditables dans le Builder. Ne plus solliciter chaque valeur.
  Les décisions utilisateur déjà fixées restent prioritaires.

Les captures et journaux de validation sont conservés sous `.data/`.

## Recheck transversal du 29 novembre

Le premier passage natif a exécuté 2 392 cas avec succès, mais a aussi relevé
22 échecs et 45 erreurs. Une partie venait du schéma changé pendant ce passage ;
le recheck a été relancé dans un processus neuf et avec un catalogue stable.
Les stocks artificiels des tests de bonus ont été isolés ou remplacés par les
quantités nécessaires, les attentes de confidentialité mises à jour, les libellés
Builder complétés et l’encodage UTF-8 du sous-processus CLI précisé.
Le recheck des cas défaillants passe ensuite 63 tests ; les quatre cas restants
ont été corrigés et leur groupe passe 19 tests. Le générateur de réorganisation
de l’atlas espace désormais les repères Sève/marchand sans modifier les terrains.
Ce bilan n’est pas présenté comme une nouvelle exécution globale intégralement
verte : le recheck final suivra les autres corrections de la checklist.
