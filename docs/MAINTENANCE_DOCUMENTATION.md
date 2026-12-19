# Maintenir la documentation

Ce document définit les règles de maintenance des documents du dépôt. Il ne remplace ni les spécifications métier ni les rapports de validation attachés à une révision précise.

## Sources de vérité

| Information | Source à consulter en premier |
| --- | --- |
| Comportement d'une fonction ou d'une classe | Implémentation Python et tests associés |
| Paramètres, retours et exceptions | Signature, branches de code et tests |
| Architecture et modes d'exécution | Code d'entrée, configuration, adaptateurs et [ARCHITECTURE.md](ARCHITECTURE.md) |
| Valeurs de contenu | Catalogues JSON et code qui les charge |
| Ressources livrées | Manifeste de packaging, scripts de génération et chemins de chargement |
| Commandes de développement | Scripts, configuration de package et workflow CI correspondant |
| État d'une fonctionnalité en production | Déploiement publié et vérification opérationnelle, pas seulement la branche de développement |

En cas de divergence, corriger la documentation pour correspondre au comportement réellement livré, ou corriger le code si le contrat documenté est une exigence confirmée. Ne jamais inventer une garantie pour rendre deux documents cohérents.

## Types de documents

- **README de répertoire** : responsabilité du dossier, principaux modules, limites et liens vers les sous-domaines. Ne pas recopier le contenu de tous les fichiers.
- **Guide utilisateur** : prérequis, étapes, résultat attendu, limites et récupération en cas d'erreur.
- **Référence technique** : contrat observable, dépendances, flux de données et effets de bord.
- **Rapport d'audit ou de test** : date, SHA, environnement, commande, résultat, périmètre et limites. Un rapport historique ne doit pas être réécrit comme une preuve actuelle.
- **Instructions d'agent** : procédure d'assistance ou de développement. Elles ne constituent pas une preuve d'implémentation.

## Contrat des docstrings Python

Documenter une API publique ou un point d'extension lorsqu'une docstring ajoute une information utile. Elle doit préciser, selon le cas :

- le rôle et les préconditions ;
- les paramètres dont le sens n'est pas évident dans la signature ;
- la valeur de retour et ses cas particuliers ;
- les exceptions réellement levées ou propagées ;
- les mutations, écritures, appels réseau, verrous ou autres effets de bord ;
- les invariants qui sont effectivement garantis.

Ne pas paraphraser simplement le nom de la fonction. Ne pas documenter comme garantie une branche de secours, un comportement historique ou une hypothèse non couverte par le code. Les méthodes privées simples et les accesseurs évidents n'ont pas besoin de docstrings redondantes.

## Preuves et statuts

Employer des termes distincts :

- **présent** : le fichier ou le code existe ;
- **configuré** : une option ou un point d'entrée est déclaré ;
- **testé** : un test identifié couvre le comportement nommé ;
- **exécuté** : une commande a réellement été lancée dans un environnement précisé ;
- **vérifié manuellement** : un parcours humain a été effectué et décrit ;
- **déployé** : la version est publiée dans l'environnement indiqué.

Chaque rapport de validation doit citer le SHA testé. Un workflow vert sur un commit ne prouve pas une commande qui n'est pas exécutée par ce workflow.

## Contrôles locaux

Depuis la racine du dépôt :

```bash
python scripts/check_markdown_docs.py
python -m pytest test/documentation -q
```

Le vérificateur de Markdown contrôle les liens locaux, les ancres de titres, les cibles HTML locales et les références Markdown. Il n'effectue pas de requêtes réseau vers les liens externes et ne valide pas le contenu sémantique. Les liens externes doivent être vérifiés séparément dans un environnement disposant d'un accès réseau.

Pour une commande utilisateur, lancer exactement l'exemple documenté avec ses prérequis. Si l'environnement requis n'est pas disponible, noter « non exécuté » plutôt que cocher le contrôle.

## Revue avant fusion

- Vérifier les liens et ancres de l'ensemble des documents concernés.
- Comparer chaque affirmation technique modifiée au code, à la configuration ou au test qui la justifie.
- Contrôler les chemins de ressources contre les chargeurs et les manifestes de packaging.
- Exécuter les commandes documentées dans l'environnement correspondant, ou noter précisément la limite.
- Vérifier que les rapports historiques conservent leur date, leur SHA et leur périmètre.
- Ne pas désactiver de test ni réduire la portée des contrôles pour faire passer une modification documentaire.
