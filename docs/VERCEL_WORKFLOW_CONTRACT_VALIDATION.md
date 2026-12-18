# Validation statique du workflow de publication Vercel

Le test `test/deploy/test_deploy_workflow_contract.py` charge le workflow avec un parseur YAML et contrôle sa structure réelle. Les configurations de test sont modifiées en mémoire ; aucune mutation n'est écrite dans le dépôt.

## Contrôles couverts

- Déclencheurs autorisés : `push` avec `branches: [prod]` et `workflow_dispatch` sans filtre.
- Présence exacte des neuf contrôles CI requis : tests Python 3.11/3.12/3.13, builder, ui, lint, package, benchmark et d1-worker.
- Transmission de `GITHUB_SHA` à la récupération des check-runs pour ce commit précis.
- Dépendance du job `deploy` envers `quality` et limitation des deux jobs à `prod`.
- Présence unique et ordre des treize étapes sensibles, jusqu'à la vérification en ligne puis la promotion.
- Conservation stricte de `git.deploymentEnabled: false`.

## Cas négatifs exécutés en mémoire

- Branche push remplacée par `master`.
- Déclencheur push élargi à plusieurs branches.
- Déclencheur push sans restriction de branche.
- Suppression de `workflow_dispatch`.
- Suppression d'un contrôle CI obligatoire.
- Promotion déplacée avant la vérification en ligne.
- Suppression d'une étape de publication.
- Duplication d'une étape de publication.
- Activation de `git.deploymentEnabled`.

Chaque configuration invalide doit être rejetée par le validateur.

## Limites et sécurité

Ces tests analysent les fichiers du dépôt et le code du vérificateur de contrôles. Ils ne lancent ni commande `vercel`, ni workflow de publication, ni déploiement, ni promotion. Ils ne testent pas les secrets, les paramètres externes Vercel ou le comportement réel d'un push sur `prod`.

Une CI verte sur le HEAD final reste nécessaire. La publication réelle demeure hors du périmètre de cette validation.
