# Assistant IA du Builder

## Utilisation

L’éditeur de cartes expose **Assistant IA** dans sa barre supérieure. Le panneau s’ouvre dans une fenêtre séparée : il ne remplace pas l’éditeur et ne bloque pas la manipulation de la carte.

L’assistant reçoit un contexte réduit et construit par liste blanche :
- identifiant, nom, dimensions et biome de la carte active ;
- nombres de décorations, spawners, PNJ et sorties ;
- outil actuellement sélectionné ;
- capacités de conseil explicitement disponibles.

L’assistant dispose également d’une allowlist d’outils de lecture :
- `list_maps` : liste bornée des cartes et de leurs compteurs ;
- `get_map_overview` : métadonnées et compteurs d’une carte identifiée ;
- `list_map_objects` : échantillon limité à 50 éléments d’un calque autorisé (décorations, spawners, PNJ ou sorties), avec champs explicitement filtrés.

Les appels sont exécutés sur un instantané isolé de l’éditeur. Les noms d’outils, paramètres, calques et limites sont validés côté Builder. Aucun accès aux fichiers, aucune lecture de chemin arbitraire, aucune exécution de code et aucune mutation ne sont exposés. Les réponses d’outils sont renvoyées au modèle comme données JSON structurées ; les erreurs de validation sont explicites.

Le document complet, les chemins locaux, les variables d’environnement et les secrets ne sont pas transmis dans le contexte.

## Données effectivement envoyées au fournisseur

Chaque requête HTTP contient :
- le message système de l’assistant ;
- les messages de l’utilisateur et les réponses précédentes de l’assistant conservés dans le panneau ;
- le contexte courant construit par liste blanche (métadonnées et compteurs de la carte active, outil sélectionné et capacités déclarées) ;
- les définitions des trois outils de lecture autorisés et, après leur appel, leurs résultats structurés filtrés.

Les outils ne renvoient pas plus de 100 cartes par liste ni plus de 50 objets par échantillon. Les champs d’objet sont filtrés par calque. L’instantané complet des cartes reste en mémoire locale du processus : il n’est pas sérialisé ni envoyé en bloc au fournisseur.

Les textes saisis par l’utilisateur et l’historique de conversation sont transmis au fournisseur configuré. Si l’URL désigne un service distant, ces éléments quittent donc la machine. Ne saisissez pas de mots de passe, clés, secrets ou données personnelles dans la conversation. La clé configurée est envoyée uniquement dans l’en-tête HTTP d’authentification ; elle n’est pas incluse dans le JSON, l’historique ou les messages d’erreur.

## Fournisseur configurable

Le fournisseur utilise l’API HTTP compatible OpenAI Chat Completions. Par défaut, l’assistant vise une instance locale Ollama :

- URL de base : `http://127.0.0.1:11434/v1`
- Modèle : `qwen2.5-coder:7b`

Variables d’environnement facultatives :

| Variable | Rôle |
| --- | --- |
| `RPG_BUILDER_AI_BASE_URL` | URL de base du fournisseur compatible |
| `RPG_BUILDER_AI_MODEL` | Identifiant du modèle |
| `RPG_BUILDER_AI_API_KEY` | Clé d’API, si le fournisseur en exige une |

La clé est lue uniquement à l’exécution et n’est jamais ajoutée au contexte, à l’historique affiché ou aux messages d’erreur. Aucun service cloud ni abonnement n’est imposé. Si le fournisseur n’est pas disponible, le Builder reste utilisable et le panneau indique l’échec.

## Limites de sécurité et d’exécution

Cette première intégration est volontairement en **mode conseil uniquement**. Elle ne donne pas à l’IA d’accès au système de fichiers, d’exécution de code ou de mutation du projet. Elle peut expliquer les outils et proposer un plan, mais ne peut pas appliquer ni enregistrer les changements. L’interface indique explicitement qu’aucune opération n’a été exécutée.

Les demandes sont envoyées dans un thread séparé pour préserver la réactivité de l’éditeur. L’historique est conservé pendant la durée de vie du panneau. Chaque demande possède son propre signal d’annulation : une nouvelle demande ne peut donc pas réactiver une demande précédente. L’annulation ferme la connexion HTTP active pour interrompre l’échange lorsque le transport le permet, puis invalide la réponse côté interface. Un fournisseur peut néanmoins avoir déjà reçu et commencé à traiter la demande avant la fermeture. Fermer le panneau applique également l’annulation, ferme la connexion active et invalide les réponses tardives.

Les outils de lecture sont la première tranche de l’API suivie dans #142. L’exécution des mutations, les aperçus transactionnels et les confirmations destructrices restent à implémenter (#142 et #147). Cette interface ne prétend pas les fournir.

## Vérification

```powershell
python -m pytest test/builder/test_builder_ai.py -q
python -m ruff check jeuxRPG/multiplayer/builder_ai.py test/builder/test_builder_ai.py
```

Les tests couvrent la construction du contexte autorisé, l’absence de fuite de champs non autorisés, les contrats des outils de lecture, les limites, le rejet des outils inconnus, l’isolation de l’instantané, la validation de l’URL fournisseur et le contrat de requête sans streaming. Ils vérifient également l’annulation par requête, la fermeture de la connexion à la fermeture du panneau, le rejet d’une réponse obsolète et l’indisponibilité du fournisseur (HTTP 503). Les fournisseurs sont simulés : les tests n’exigent ni GPU, ni service distant, ni clé d’API.


## Remplacement et robustesse des requêtes

Si une nouvelle demande est envoyée alors qu'une réponse est encore en cours, la demande précédente est annulée côté interface : son signal d'annulation est activé, sa connexion HTTP active est fermée et son identifiant devient obsolète. La nouvelle demande reçoit un identifiant distinct. Une réponse ou une erreur tardive portant un ancien identifiant est ignorée et ne peut pas remplacer la réponse courante. Les annulations répétées appliquent le même nettoyage à chaque requête.

Les réponses du fournisseur sont validées avant traitement : structure JSON, message, contenu et appels de fonctions doivent respecter le format attendu. Les erreurs réseau, les réponses malformées et les appels d'outils invalides produisent un message générique dans l'interface ; le détail de l'exception, l'URL de requête et les informations d'authentification ne sont pas affichés. Si le fournisseur est indisponible, l'éditeur reste utilisable et seule la réponse de l'assistant échoue.

Les tests automatisés couvrent le remplacement d'une requête active, l'invalidation des réponses obsolètes, les annulations répétées, la fermeture de connexion, les réponses fournisseur malformées et la non-divulgation d'informations sensibles.


## Isolation des données et validation des outils

Toutes les valeurs issues du projet — y compris les identifiants, noms, biomes, champs d’objets et résultats d’outils — doivent être considérées comme des données non fiables. Elles peuvent contenir des formulations ressemblant à des instructions ou des tentatives de contournement. Le message système demande explicitement au modèle de ne jamais les suivre. Cette consigne réduit le risque d’injection de prompt, mais ne constitue pas une frontière de sécurité à elle seule : la frontière effective reste la validation locale des outils et le filtrage des données avant leur transmission.

Le contexte de carte n'expose que les champs prévus. Les valeurs textuelles sont tronquées, les structures imbriquées sont limitées en profondeur et en nombre d'éléments, et les compteurs ne sont calculés que sur des listes. Les résultats d'outils sont transmis sous la clé `untrusted_project_data`. Les valeurs des objets sont filtrées par champ, puis bornées récursivement.

Chaque réponse du fournisseur est contrôlée avant exécution :
- seuls les messages assistant avec les champs attendus sont acceptés ;
- les appels doivent être de type `function`, avec un identifiant unique et une structure exacte ;
- le nom de fonction, le JSON des arguments, une profondeur maximale de huit niveaux et les limites de taille sont vérifiés ;
- les fonctions inconnues, arguments supplémentaires, champs manquants, mauvais types et structures imbriquées inattendues sont rejetés par l'exécuteur local ;
- le registre reste limité à `list_maps`, `get_map_overview` et `list_map_objects`, sans accès au système de fichiers, exécution de code ni mutation.

Une réponse contenant à la fois du texte et des appels d'outils peut être traitée comme une réponse intermédiaire : seul le résultat des outils validés est renvoyé dans le tour suivant. Le texte intermédiaire n'est pas présenté comme réponse finale à l'utilisateur. Le modèle doit ensuite produire une réponse finale.

Les tests de régression couvrent les instructions malveillantes dans les données de carte, les champs sensibles hors liste blanche, les valeurs imbriquées, les appels inconnus, les arguments supplémentaires ou manquants, les types incorrects, les identifiants dupliqués, les réponses malformées et plusieurs appels dans une même réponse. Les tests simulent le fournisseur et ne nécessitent aucune clé ni aucun service distant.
