# Automatisation GitHub

Ce répertoire contient les workflows GitHub Actions du dépôt.

- `workflows/tests.yml` orchestre les tests Python, les suites UI, les tests spécialisés et les contrôles de plateforme.
- Les autres fichiers `workflows/*.yml` définissent des contrôles ou tâches dédiés au packaging, aux clients et à la publication.

Les événements déclencheurs, permissions, environnements et conditions de chaque workflow sont définis dans son fichier YAML. La publication Vercel est manuelle via `workflow_dispatch` et limitée à la branche de production ; ne pas déduire qu'un push déclenche un déploiement.
