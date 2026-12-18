# Génération TRELLIS.2 depuis le Builder

## Pré-requis

Le Builder ne fournit pas TRELLIS.2. L'utilisateur doit installer et démarrer lui-même le fork localement, puis configurer son adresse HTTP loopback. Aucun processus n'est lancé, aucun poids n'est téléchargé et aucun service distant n'est utilisé par cette interface.

Configurer l'URL dans l'environnement avant de démarrer le Builder :

```dotenv
RPG_TRELLIS_URL=http://127.0.0.1:7960
RPG_TRELLIS_TIMEOUT=15
RPG_TRELLIS_GENERATION_TIMEOUT=900
RPG_TRELLIS_POLL_INTERVAL=1
```

L'onglet « Génération TRELLIS.2 » permet également de saisir l'URL locale. Les adresses non-loopback, HTTPS, chemins et identifiants intégrés sont refusés.

## Utilisation

1. Démarrer manuellement le serveur API du fork TRELLIS.2.
2. Ouvrir le Builder puis « Génération TRELLIS.2 ».
3. Vérifier la disponibilité du serveur local.
4. Choisir une image PNG, JPEG, WEBP ou BMP de 25 Mio maximum.
5. Cliquer sur « Générer le modèle 3D ». L'interface reste réactive pendant le traitement.
6. Suivre la progression si le serveur la fournit. « Annuler la génération » envoie une requête d'interruption au serveur.
7. Après réception et validation du GLB, utiliser « Prévisualiser le GLB » pour ouvrir une copie temporaire dans l'application locale associée aux fichiers GLB, ou « Enregistrer le GLB… » pour choisir explicitement le chemin de destination.

Le résultat n'est jamais enregistré automatiquement dans le projet. L'enregistrement utilise un fichier temporaire dans le dossier choisi puis un remplacement atomique ; une erreur d'écriture ne tronque donc pas le fichier existant. L'annulation, une erreur HTTP, une perte de connexion, un délai dépassé ou une réponse invalide ne modifient aucune ressource du projet.

La prévisualisation dépend d'une application locale capable d'ouvrir les fichiers GLB. Le Builder n'installe aucun visualiseur.

## Contrat fournisseur vérifié

La cible documentée est le code du fork [IgorAherne/TRELLIS.2-stableprojectorz](https://github.com/IgorAherne/TRELLIS.2-stableprojectorz), snapshot de la branche `main` au commit `e7252619396546b93bf1a3e1f9f0406218e195a6` (20 novembre 2026), dont `api_spz/main_api.py` annonce l'API `1.0.0`.

La vérification du contrat repose sur les sources identifiées suivantes :

- [api_spz/routes/generation.py à e725261](https://github.com/IgorAherne/TRELLIS.2-stableprojectorz/blob/e7252619396546b93bf1a3e1f9f0406218e195a6/api_spz/routes/generation.py) : `POST /generate_no_preview` déclare le fichier sous le champ multipart `file`, et les autres paramètres en champs de formulaire.
- [api_spz/core/models_pydantic.py à e725261](https://github.com/IgorAherne/TRELLIS.2-stableprojectorz/blob/e7252619396546b93bf1a3e1f9f0406218e195a6/api_spz/core/models_pydantic.py) : valeurs par défaut `seed=1234`, `resolution=1024`, `mesh_simplify=50`, `tex_rescale_t=3.0`; résolution entière (512, 1024 ou 1536) et simplification en milliers de faces.
- [api_spz/main_api.py à e725261](https://github.com/IgorAherne/TRELLIS.2-stableprojectorz/blob/e7252619396546b93bf1a3e1f9f0406218e195a6/api_spz/main_api.py) : version annoncée `1.0.0`, hôte par défaut `127.0.0.1`, port `7960`.
- [api-documentation.html à e725261](https://github.com/IgorAherne/TRELLIS.2-stableprojectorz/blob/e7252619396546b93bf1a3e1f9f0406218e195a6/api_spz/api-documentation.html) : génération synchrone, progression consultable via `GET /status`, interruption `POST /interrupt` et téléchargement `GET /download/model`.

Le client envoie donc `file` (et non `image`), les paramètres numériques attendus, puis traite la réponse synchrone. Le statut peut être interrogé en parallèle pendant la requête pour afficher la progression. Le code source et les tests multipart du dépôt sont vérifiés contre ce snapshot ; aucun serveur GPU de cette version n'a été démarré dans la CI, la compatibilité d'exécution sur une installation locale reste donc à confirmer par un essai utilisateur avec cette version exacte.

Attention : le tag de release `latest` pointe sur un commit antérieur qui ne contient pas le répertoire `api_spz/` dans son arbre Git. La compatibilité revendiquée ici concerne le snapshot de code API 1.0.0 ci-dessus, pas indistinctement toutes les archives ou versions du fork.

## États et limites

- **En attente** : aucune génération en cours ou fournisseur non démarré.
- **Traitement** : requête active ; progression affichée uniquement si le fournisseur renvoie un pourcentage exploitable.
- **Résultat** : octets GLB reçus ; en-tête GLB 2.0, longueur, premier chunk JSON et `asset.version` vérifiés.
- **Erreur** : fournisseur absent, réponse invalide, erreur HTTP, perte de connexion ou timeout.
- **Annulation** : interruption demandée au serveur ; le fork répond avec HTTP 499 lorsque l'annulation est prise en compte.

Le point de terminaison d'interruption dépend du comportement du worker TRELLIS.2. Une opération native ou GPU déjà engagée peut ne pas être préemptée immédiatement. Un arrêt de connexion côté client ne garantit pas, à lui seul, l'arrêt du calcul serveur.

## Tests

```powershell
python -m pytest -q test/server/test_trellis_adapter.py test/builder/test_trellis_builder.py
```

Les tests couvrent le champ multipart et les valeurs du contrat identifié, les états UI, l'annulation HTTP 499, les délais, les réponses invalides, ainsi que l'écriture atomique sans altération d'une ressource existante.
