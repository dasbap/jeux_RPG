# Lot 05b — Socle religieux et foi

Base : PR 110, commit `19995f0d986b89b1fadb0b32dfae41b1bf649ac8`, après application de `05a-energies-fatigue.patch` et `05a-complement-corrige.patch`.

## Règles et sources

Référentiel : `rpg-normalisation/references/univers-et-pnj.md`, section « Religions, foi et résurrection », et `CHECKLIST_NORMALISATION_20261201.md` (RL03–RL08, RL11). Les coefficients de récupération du lot 05a restent inchangés.

Une personne peut prier individuellement, prier dans une Église autre que la sienne, appartenir à une Église et servir directement une seule Église. Le service direct est indépendant de l'appartenance. Aucune commande client ne permet de s'attribuer une fonction religieuse. La prière, le choix d'une divinité et l'allégeance ne modifient pas la réputation de combat ni l'hostilité des créatures.

## Données éditables

Dans le Builder, trois nouveaux catalogues de gameplay :

- **Divinités** (`deities`) : nom et description.
- **Églises** (`churches`) : nom, description, divinité, multiplicateurs de prière, bonus de capacité des membres et des personnes en service, renommée et contribution de la renommée.
- **Lieux de culte** (`worship_sites`) : nom, Église, carte et identifiant d'un lieu physique existant sur cette carte. Une Église peut posséder plusieurs lieux.

Les identifiants sont stables. Un lieu ne peut désigner deux Églises. Une référence vers une divinité, une Église, une carte ou un lieu absent est refusée. Le Builder interdit de supprimer les définitions encore référencées. Les catalogues anciens chargent des sections vides. Aucun lieu de l'histoire n'est requalifié automatiquement et aucun dieu n'est ajouté au monde existant. Le Builder valide les données avant sauvegarde ; leur publication passe par le processus d'export habituel, non lancé par ce patch.

Les noms des divinités configurées constituent ici des connaissances générales accessibles au personnage ; la projection ne révèle ni les coordonnées ni la liste des Églises distantes inconnues. L'interface affiche les Églises proches ou déjà liées au personnage.

## Foi et prière

Le nom technique `Foie` est conservé pour les classes et sauvegardes. La réserve existante et le taux de prière individuelle du lot 05a sont conservés. Une prière individuelle utilise ce taux. Une prière dans un lieu de culte vérifié par le moteur applique `prayer_multiplier`, strictement supérieur à 1. Dans son Église d'allégeance, le moteur applique `allegiance_multiplier`, strictement supérieur au précédent. Ces coefficients doivent être saisis dans le Builder ; aucun multiplicateur actif n'est imposé dans les catalogues livrés.

La prière n'ajoute pas de réserve de foi à une classe qui ne possède pas encore cette énergie. La prière et ses bonus ne restaurent ni mana ni aura. Le gain d'endurance et de santé reste celui du tableau validé au lot 05a. Un déplacement, une attaque, un danger ou des dégâts interrompent la récupération selon les règles de ce lot. Un bonus d'Église ne peut être demandé à distance ni pour la mauvaise divinité.

La capacité de base demeure la capacité de classe existante, dépendante de sa progression. Le moteur supporte une formule additive configurable : capacité de base + bonus de position (membre ou service direct) + partie entière de (renommée × coefficient). Le service direct prime sur l'appartenance pour le calcul, sans cumuler les bonus de deux Églises. Ce modèle est une proposition technique issue du raisonnement de conception ; les valeurs définitives D16 ne sont pas fixées. Le bonus déjà appliqué est mémorisé pour éviter son double comptage après une sauvegarde. Un accroissement de capacité ne remplit pas la réserve. Une réduction la borne au nouveau maximum. La progression du personnage en mode aventure avec fatigue ne remplit plus la foi : une augmentation conserve la valeur courante et une nouvelle énergie de foi commence à zéro. Les anciens catalogues sans fatigue conservent leur comportement historique.

## État personnel et commandes

L'état religieux est inclus dans la sérialisation individuelle du personnage (`pack`/`unpack`). Il suit donc le personnage dans les mécanismes qui transfèrent cette représentation, notamment la copie vers le solo. Le client ne reçoit que sa propre projection religieuse. Les sauvegardes sans état religieux restent compatibles.

La commande authentifiée `religion` accepte `pray`, `join` et `leave`. Les engagements se font par choix RP explicites ; aucun écran de confirmation supplémentaire. Le moteur contrôle le lieu, l'état du personnage, le danger et le délai d'action. Les fonctions internes `assign_service` et `release_service` réservent les fonctions majeures à une future décision narrative autorisée, sans attribuer automatiquement un saint, un apôtre ou un émissaire. Une personne peut appartenir à une Église différente de celle qu'elle sert ; quitter une appartenance ne libère pas automatiquement d'un service direct. L'entrée et la sortie ordinaires d'une Église se font sur place ; une affiliation devenue orpheline peut être abandonnée depuis un endroit sûr.

## Limites et contrôle

- RL03–RL04 : mécanismes de prière, coexistence et allégeance implémentés ; contenu religieux à écrire.
- RL05 : socle opérationnel, réserve et paramètres disponibles ; coefficients et contenu à valider (D16).
- RL06 : service de résurrection des PNJ non activé ; il faut une gestion persistante des décès individuels, un prix confirmé, un coût de foi, la file prioritaire et la limite de deux résurrections par jour et par prêtre. La résurrection en combat existante reste distincte.
- RL07 : capacités spécifiques des prêtres non attribuées, en attente de D16.
- RL08 : l'unicité du service est implémentée ; élection, aide exceptionnelle et conséquences d'un refus non activées (D19).
- RL11 : conservation de la foi lors de la progression ; paliers historiques inchangés (D20).

Tests isolés : catalogue, prières, sécurité, appartenance, service, capacité, interruptions et compatibilité avec les règles 05a. Les tests de la PR, du navigateur et du dépôt complet restent à effectuer localement. Aucun déploiement, build ou changement de données de production.
