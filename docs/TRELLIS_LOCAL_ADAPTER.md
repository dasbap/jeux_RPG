# Adaptateur TRELLIS.2 local

L'adaptateur `jeuxRPG.multiplayer.trellis_adapter.TrellisAdapter` isole le Builder du protocole HTTP de TRELLIS.2. Il n'importe aucune bibliothèque du moteur IA et n'installe, ne télécharge ni ne démarre aucun service.

## Configuration

Copier `.env.example` vers `.env` et définir l'adresse locale de l'API :

```dotenv
RPG_TRELLIS_URL=http://127.0.0.1:7960
RPG_TRELLIS_TIMEOUT=15
RPG_TRELLIS_GENERATION_TIMEOUT=900
RPG_TRELLIS_POLL_INTERVAL=1
```

La valeur vide de `RPG_TRELLIS_URL` désactive le fournisseur. Le fichier `.env` est ignoré par Git ; seul le modèle sans valeur personnelle `.env.example` est versionné. L'adaptateur n'accepte que HTTP sur loopback (`localhost`, `127.0.0.1`, `::1`) afin d'empêcher l'envoi accidentel d'images vers un service distant.

Aucun chemin d'installation Windows n'est utilisé. L'utilisateur démarre lui-même TRELLIS.2 avec son lanceur habituel, puis configure l'URL de l'API. Le client ne lance aucun processus, n'installe aucune dépendance GPU et ne déclenche aucune génération lors de son initialisation ou de son contrôle d'état.

## Contrat interne

- `status()` retourne `TrellisStatus` et l'un des états `absent`, `indisponible`, `prêt` ou `erreur`.
- `generate(image, filename, options, cancel_event)` retourne `TrellisResult` contenant les octets GLB, ou lève une exception métier stable (`TrellisUnavailable`, `TrellisTimeout`, `TrellisInterrupted`, `TrellisProtocolError`).
- `interrupt()` demande l'arrêt de la génération en cours.
- `close()` ferme l'adaptateur de manière idempotente et demande l'interruption si une génération est active.
- `TrellisConfig` permet d'injecter une configuration, une fonction d'ouverture HTTP, une horloge et un temporisateur dans les tests.

L'adaptateur n'écrit pas le GLB sur disque : le Builder décide explicitement où enregistrer le résultat. Il limite les images envoyées à 25 Mio. Les options de génération autorisées sont celles du contrat TRELLIS documenté ci-dessous.

## Protocole du fork

Étude du fork [IgorAherne/TRELLIS.2-stableprojectorz](https://github.com/IgorAherne/TRELLIS.2-stableprojectorz), répertoire `api_spz/` :

| Étape | Requête |
| --- | --- |
| Disponibilité | `GET /ping`, puis `GET /status` |
| Génération sans aperçu | `POST /generate_no_preview`, multipart |
| Suivi | `GET /status` jusqu'à `COMPLETE` ou `FAILED` |
| Récupération | `GET /download/model`, fichier GLB |
| Interruption | `POST /interrupt` |

Les états de statut connus du fork sont `PROCESSING`, `PREVIEW_READY`, `COMPLETE` et `FAILED`. Les champs de formulaire pris en charge incluent `seed`, `guidance_scale`, `num_inference_steps`, `resolution`, `mesh_simplify`, `apply_texture`, `texture_size`, `tex_rescale_t`, `tex_guidance_strength` et `output_format`. L'adaptateur n'expose que ces options au contrat appelant ; les valeurs par défaut sont définies dans son code.

L'adaptateur utilise actuellement le champ multipart `image`. Ce nom doit être confirmé contre la version exacte du fork installée sur le poste : l'inventaire public consulté décrit les routes et paramètres du fork, mais ne constitue pas un test de compatibilité en direct de toutes ses releases. Le serveur simulé valide le contrat du client, pas le nom de champ d'une installation réelle. Le résultat est accepté uniquement si les octets téléchargés portent la signature GLB `glTF`. Une réponse JSON mal formée, un état inconnu, une erreur HTTP, un fichier non-GLB ou un dépassement de délai sont convertis en erreurs de l'adaptateur.

## Limites et sécurité

- La génération reste une action explicite via `generate()` ; un contrôle d'état ne lance jamais le modèle.
- L'adresse distante est refusée, même si elle est accessible depuis le poste.
- L'interruption appelle le point de terminaison `/interrupt` du fork. Ce point de terminaison injecte une exception dans le worker ; il ne garantit pas que toute opération GPU ou tout appel natif soit immédiatement préempté.
- Une interruption locale ne peut pas garantir l'annulation d'une requête HTTP déjà prise en charge par le serveur. Le délai HTTP borne l'attente côté client.
- Le serveur TRELLIS peut conserver son dernier résultat sur son propre disque temporaire ; le client ne le supprime pas et ne contrôle pas sa rétention.
- Le test de l'adaptateur utilise un serveur simulé ; aucun modèle, poids, GPU ou téléchargement réseau n'est nécessaire.
- La compatibilité est liée au protocole du fork et doit être revalidée après une modification de ses routes ou de ses champs multipart.

## Tests

```powershell
python -m pytest -q test/server/test_trellis_adapter.py
```

Les tests couvrent configuration absente, refus des URL non locales, disponibilité, état invalide, envoi multipart, récupération GLB, réponse invalide, interruption et délai maximal.
