# Plan économique du monde — conception

## Périmètre et décisions

Ce plan découle des conventions du skill `rpg-normalisation` (Économie et
services) et des tâches W01 à W14 du 1er décembre. Il distingue les règles
qualitatives confirmées des paramètres économiques différés. Il ne remplace
pas le contenu du Builder et ne définit aucun nouveau prix, budget, coefficient
ou barème. Le calcul actuel reste actif tant que sa substitution n’est pas
explicitement validée. Les valeurs techniques déjà présentes sont décrites dans
[ECONOMIE.md](ECONOMIE.md), [BANQUES.md](BANQUES.md) et
[AUBERGES_MONNAIE.md](AUBERGES_MONNAIE.md).

## État initial des sources

| Domaine | Comportement existant | Limite à traiter |
| --- | --- | --- |
| Monnaie | Entiers en bronze, `money.py`, solde personnel `gold` | Conserver les conversions et la séparation des comptes |
| Marchands fixes | `economy.py`, prix du catalogue, contrôles de proximité et de sécurité | Budgets et stocks facultatifs, achats et rachats de matériaux et équipements ; activation et barèmes à définir |
| Caravane | `living_world.py`, stock et trésorerie limitant le réapprovisionnement ; `living_world_service.py` débite le joueur et crédite la caravane | Rachat joueur vers caravane ajouté dans A111-06 ; provenance des lots encore ouverte |
| Localités | Stocks, trésorerie, intégrité, gardes, raids et reconstruction dans `WorldSimulation` | Même modèle de production pour toutes les localités ; pas de richesse générale distincte ni de distinction village/ville/capitale dans le catalogue vivant |
| Ressources | Matériaux et prix éditables, `author_economy.py`, carte et réserves municipales | Réapprovisionnement des comptes marchands initialisés depuis les réserves municipales au tick économique ; provenance et producteurs individuels encore ouverts |
| Auberges | Règles historiques de chambre et de remise dans `inns.py` | Les remises actuelles peuvent conduire à un séjour gratuit ; aucune dette ni embauche |
| Diligences | Routes dirigées et accès dans `coaches.py` | Tarif configurable et paiement du trajet par l’initiateur ; budget du prestataire et paiement par tiers encore différés |
| Banque | Dépôts personnels, transport payé sur soi, accord bancaire ponctuel | Ne pas confondre dette, paiement par tiers et prélèvement bancaire |

## Modèle qualitatif cible

Les catégories suivantes décrivent les responsabilités du futur système, pas
un schéma JSON déjà implémenté.

| Entité | Informations à conserver | Invariants |
| --- | --- | --- |
| Personne | Rôle, ressources monétaires et biens, relations connues | Une personne sans argent ne peut payer en monnaie ; elle peut posséder des biens. Son statut social ne suffit pas à déduire un solde. |
| Localité | Type, activités, ressources locales, infrastructures, réserves, trésorerie et état de richesse | Village < ville < capitale pour la richesse générale de référence ; ne pas appliquer cet ordre à chaque habitant. |
| Marchand | Localité de rattachement, biens disponibles, fonds, approvisionnements | Une vente à un aventurier réduit le stock et crédite le marchand ; un rachat débite son budget et doit être refusé s’il manque de fonds. |
| Lot de marchandises | Matériau, quantité, origine, destination éventuelle | Distinguer une ressource locale d’une importation sans créer les objets deux fois. |
| Service | Prestataire, type, conditions d’accès, paiement et contreparties autorisées | Une autorisation d’accès ne signifie pas un usage gratuit. |
| Engagement | Bénéficiaire, prestataire, payeur éventuel, contrepartie convenue, état | Un engagement ne se transforme pas spontanément en paiement ni en amitié. |

La source de référence des types, professions, bâtiments, ressources et règles
reste le Builder. Le moteur conserve uniquement l’état mutable nécessaire à la
simulation. Aucune duplication de catalogues ni création de sauvegarde réelle
pour les essais. Les noms ci-dessus n’imposent pas de nouvelles clés de données.

## Services et règles d’échange

| Mode | Marchandises et services ordinaires | Auberge | Transport |
| --- | --- | --- | --- |
| Paiement par la personne | Autorisé si fonds suffisants | Autorisé | Autorisé |
| Troc simple | Possible si le prestataire l’accepte | Interdit comme règlement de l’occupation | Interdit |
| Paiement par un tiers | Accord et fonds du payeur | Possible pour un service indispensable | Possible en monnaie |
| Travail de remboursement | Selon la dette et le métier | Possible si la personne devient employée | Interdit |

Les remises historiques de l’auberge restent inchangées jusqu’à décision sur
leur articulation avec l’entraide. Aucun travail obligatoire ni système de
dettes automatique n’est créé dans ce lot. A111-05 introduit un tarif par trajet dans le Builder : le personnage qui confirme paie pour le groupe avec sa monnaie portée. Le paiement par un tiers distinct et les budgets des prestataires restent différés.

Les quêtes d’un PNJ sans argent doivent promettre une récompense compatible avec
ses ressources : objet, recette, connaissance, renommée, accès à un service ou
mise en relation appropriée. Pour un paiement en monnaie, identifier le payeur
réel et contrôler sa disponibilité ; ne pas prélever un autre compte sans son
accord. Préserver les récompenses déjà obtenues et le gain unique des succès.

## Infrastructures et ressources

Les écoles, tours magiques, casernes de chevaliers et grands temples (temples
principaux d’une religion) appartiennent aux villes et capitales. La validation
future doit se fonder sur le type de localité et le type d’établissement dans
le Builder, jamais sur une recherche de mots dans un nom de carte. Un quartier
hérite de la localité qui le contient. Les autres restrictions selon la richesse
restent à déterminer. Aucun bâtiment n’est déplacé ou supprimé par ce plan.

L’inventaire par localité doit associer métiers, ressources et bâtiments :
production ou extraction, lieu de stockage, marchand responsable, importations
et itinéraires d’approvisionnement. Les stocks sont consultables depuis le
service approprié, conformément aux restrictions municipales existantes ; les
informations de régions éloignées ne doivent pas devenir accessibles en direct.

## Transactions, simulation et persistance

Toute transaction conserve la monnaie et les biens entre les parties, sauf
source ou consommation explicitement modélisée. Les plafonds de génération
passive ne doivent pas supprimer un paiement réel. Une transaction invalide
ne déplace rien : quantité positive entière, prix canonique, disponibilité,
proximité, capacité du sac et fonds du payeur validés avant écriture. Un paiement
par tiers nécessite un accord ciblé, vérifié côté moteur, et ne doit pas être
rejouable. Les biens et les soldes des autres comptes restent privés.

Les variations de prix devront prendre en compte rareté locale et difficulté
du trajet ; les sources de prix doivent être identiques pour le devis et la
validation serveur. Les stocks et budgets devront évoluer via le calendrier
existant ou des événements persistés, sans simulation supplémentaire déclenchée
par une consultation ni divergence solo/multijoueur. La reprise et le rattrapage
doivent rester déterministes. Une migration future doit préserver les fonds,
les biens, le calendrier, les récompenses reçues et les états des localités.

## Décisions encore nécessaires

- D08 : barèmes de richesse, ressources produites et consommées, budgets
  marchands, limites de stocks, prix de rareté/transport, règles de recharge
  et évolution des richesses lors des échanges, récoltes et attaques.
- Règlement des services : tarifs de diligence, paiement d’un groupe, consentement
  du tiers, traitement des remises d’auberge existantes, contrats d’embauche et
  remboursement ; aucune formule ni valeur choisie ici.
- Typage Builder : localisation et types d’établissement, professions et
  ressources par localité, association des réserves, statut des payeurs et
  récompenses non monétaires ; déterminer les ressources à ajouter en amont.

## Ordre de réalisation et critères de validation

1. Inventorier et typer les localités, établissements, métiers, ressources et
   payeurs dans le Builder. Vérifier la cohérence des références et la règle de
   placement des établissements ; conserver les terrains et accès existants.
2. Définir les contrats de services et récompenses qualitatives ; tester refus de
   troc, paiement par tiers, non-paiement, remboursement et accès non gratuit.
3. Après validation de D08, brancher prix, budgets et stocks sur les catalogues
   canoniques. Tester offres obsolètes, épuisement, transferts conservatifs,
   refus atomiques et transactions concurrentes.
4. Faire évoluer les localités avec le calendrier persistant et vérifier
   équivalence du jeu continu, rattrapage, reprise et isolement des comptes.
5. Vérifier le client HTTP, le moteur natif et le moteur solo Pyodide, sans
   publication ni modification d’une sauvegarde réelle. Mettre à jour la checklist
   et distinguer les règles implémentées des règles encore différées.
