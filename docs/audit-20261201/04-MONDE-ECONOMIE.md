# Lot 04 — Monde et économie

Base : `d0e9bf4eaadedc8a85fb2457cf6ee6755f5dabb3`. Ce lot peut être appliqué
après les lots 01 à 03. Il ne change ni les catalogues du Builder, ni les prix
et récompenses, ni les routes, ni les schémas de sauvegarde. Aucun accès aux
comptes ou services en ligne n’est nécessaire.

## Inventaire et correction

| ID | Gravité | État après le lot (validation locale complète à faire) |
| --- | --- | --- |
| W01 | Majeur | Ouvert : pas de modèle de richesse individuelle des PNJ ; distinguer fonds et biens. |
| W02 | Majeur | Partiel : régressions du refus de troc en auberge et du transport bancaire sans monnaie portée. Diligences sans tarif dans `coaches.depart`, encore ouvertes. |
| W03 | Majeur | Ouvert : pas de paiement par tiers ni contrat d’embauche pour remboursement. Préserver le comportement historique des auberges. |
| W04 | Majeur | Ouvert : `author_economy` initialise des récompenses monétaires ; ressources des payeurs non modélisées. |
| W05 | Majeur | Ouvert : les localités du catalogue vivant partagent des valeurs initiales. Aucun nouveau classement monétaire arbitraire. |
| W06 | Majeur | Ouvert : typage et validation des établissements à ajouter dans le Builder ; ne pas inférer le type à partir du nom. |
| W07 | Majeur | Partiel : la caravane dispose d’un stock et d’un budget, voyage et se réapprovisionne ; conservation des fonds et du stock contrôlée. Provenance et production régionale encore ouvertes. |
| W08 | Mineur | Ouvert : association explicite des métiers, bâtiments, décors et lieux de stockage à inventorier. |
| W10 | Majeur | D08 : prix selon rareté locale et difficulté de transport à définir ; ne pas substituer de nouveaux coefficients. |
| W11 | Majeur | D08 : budget de la caravane existant ; budget des marchands fixes à définir. |
| W12 | Majeur | Partiel / D08 : trésorerie existante variable ; le transfert de monnaie depuis la caravane ne doit plus perdre de valeur. Nouveau modèle de richesse différé. |
| W13 | Mineur | D08 : autres restrictions d’établissements à définir. |
| W14 | Mineur | Plan de conception rédigé dans `docs/PLAN_ECONOMIQUE.md`. |

## Défaut corrigé

Lors d’un achat de la caravane dans une ville dont la trésorerie atteint ou
approche 500 bronze, le moteur débite la totalité du prix de la caravane mais
tronque le crédit de la ville à 500. Un échange peut ainsi détruire de la monnaie.
Supprimer uniquement le plafond dans l’échange ne suffit pas : le tick économique
suivant tronquait lui aussi la trésorerie au même seuil.

Choix de correction : conserver 500 comme plafond de la génération passive,
et ne plus l’appliquer aux recettes de commerce ni à une trésorerie déjà
supérieure à ce seuil. Ce choix évite de bloquer tous les approvisionnements
lorsque les villes ont atteint leur plafond, sans inventer de prix ou de taxe.
Les plafonds des autres ressources, les dépenses des gardes et les règles de
rachat restent inchangés. Le moteur peut désormais conserver une trésorerie
supérieure à 500 ; le futur plan décidera s’il faut un autre modèle de réserve.

## Preuves attendues

- Régression paramétrée : trésorerie proche du plafond et au plafond, absence
  de fonds chez le marchand, stock vide ou plein, offre partielle, reprise JSON
  et absence de double exécution à la même échéance.
- Régression du tick suivant : pas de monnaie passive au-dessus du seuil, pas
  de destruction des recettes de commerce et plafond passif préservé.
- Régressions des services : troc rejeté sans perte d'objet ou création de chambre ;
  transport bancaire rejeté sans fonds portés même avec des fonds en banque ;
  après retrait, paiement exact et déplacement unique de l'objet.

Les tests sont ajoutés aux suites existantes et ne neutralisent aucun contrôle.
La validation intégrale se réalise dans le dépôt local, avec les fixtures et
les dépendances existantes :

```powershell
.\.venv-reprise\Scripts\python.exe -m pytest test/world/test_living_world.py test/server/test_living_world_service.py test/economy/test_banks.py test/economy/test_inns.py test/economy/test_economy.py test/world/test_coaches.py -q
.\.venv-reprise\Scripts\python.exe -m ruff check jeuxRPG/multiplayer/living_world.py test/world/test_living_world.py test/economy/test_banks.py test/economy/test_inns.py
.\.venv-reprise\Scripts\python.exe -m ruff format --check jeuxRPG/multiplayer/living_world.py test/world/test_living_world.py test/economy/test_banks.py test/economy/test_inns.py
```

Les parcours HTTP et Pyodide restent à rejouer selon le skill `rpg-local-dev`.
Ce lot ne nécessite aucun build, export Builder ou modification de compte.
