# Validation statique du workflow de publication Vercel

Le test `test/deploy/test_deploy_workflow_contract.py` vérifie le contrat du workflow sans exécuter GitHub Actions ni appeler Vercel.

## Contrôles couverts

- Déclencheur `push` limité à `prod` et conservation de `workflow_dispatch`.
- Présence exacte des neuf contrôles CI requis.
- Récupération des check-runs à partir du SHA exact transmis par `GITHUB_SHA`.
- Dépendance du job de publication envers le job de qualité.
- Ordre des contrôles, sauvegarde chiffrée, stockage, configuration, build, préparation de version, vérification en ligne et promotion.
- Conservation de `git.deploymentEnabled: false`.

## Cas négatifs

Les tests substituent des configurations incorrectes en mémoire : branche de déclenchement erronée, déclencheur manuel supprimé, contrôle CI manquant, promotion déplacée avant la vérification en ligne et activation des déploiements Git Vercel. Chaque mutation doit être rejetée par le validateur.

## Limites et sécurité

Ces tests lisent les fichiers du dépôt et valident leur contenu. Ils ne lancent ni commande `vercel`, ni workflow de publication, ni déploiement, ni promotion. Ils ne testent pas les secrets, les paramètres externes Vercel ou le comportement réel d'un push sur `prod`.

Une CI verte sur le HEAD reste nécessaire pour valider l'exécution des tests. La publication réelle demeure hors du périmètre de cette validation.
