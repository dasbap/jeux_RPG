# Gestion des ressources de génération 3D

## Périmètre constaté dans le fork

Le dépôt intègre Blender 5.3 portable pour la génération des GLB et les rendus
Cycles. Les commandes et options Blender sont celles du script
`scripts/blender_rpg_pack.py` : `--only`, `--render` et `--output`.
Le rendu utilise Cycles, 24 samples, une résolution de 512 × 512 et le
débruitage. Le script ne définit pas de backend TRELLIS.2, d'offloading CPU,
de quantification ni de paramètre de déchargement mémoire.

TRELLIS.2 n'est pas présent dans les dépendances ou l'arborescence suivie de ce
dépôt à la date de cet audit. Les options de son fork doivent être relevées
dans le dépôt exact qui le fournit avant d'être exposées ici.

## Exécution sérialisée et contrôles préalables

Toutes les générations qui veulent partager le verrou doivent être lancées
via `scripts/generation_resources.py`. Le verrou inter-processus global
empêche deux jobs coopérants (Blender ou un futur adaptateur TRELLIS.2) de
détenir simultanément le créneau de génération. Le verrou est libéré en cas de
retour normal, exception ou interruption du lanceur.

Exemple PowerShell, après avoir mesuré le besoin de la commande concernée :

```powershell
.venv-reprise\Scripts\python.exe scripts/generation_resources.py --measure-vram --report .data/generation/blender-pilot.json -- .\scripts\blender.cmd --background --python-exit-code 1 --python scripts/blender_rpg_pack.py -- --only chevalier_original --render --output dist/blender-pilot
```

Ajouter `--required-vram-gib <VRAM_REQUISE_MESUREE>` seulement si la tâche
utilise réellement le GPU et si `nvidia-smi` est disponible. L'index GPU peut
être sélectionné avec `--gpu-index`. Les valeurs entre chevrons sont des
paramètres à remplacer par des mesures, pas des valeurs par défaut.

Le rapport JSON enregistre la durée, la mémoire RAM disponible au départ et
son minimum observé pendant le job, ainsi que l'équivalent VRAM lorsque
`--measure-vram` est activé. La consommation estimée est la différence entre
la disponibilité initiale et le minimum système observé : ce n'est pas une
mesure isolée du processus, et un échantillonnage ne garantit pas de capturer
un pic très bref. Conserver les rapports bruts et répéter les mesures.

Le contrôle compare la mémoire disponible à la quantité requise déclarée.
Aucun budget par défaut ni marge arbitraire n'est imposé. Si la mesure requise
n'est pas disponible, le contrôle demandé échoue explicitement avant lancement.
Sans budget configuré, la mesure affichée est informative et ne garantit pas
l'absence de saturation.

Pour qu'un futur adaptateur TRELLIS.2 évite les conflits avec Blender, il doit
appeler le même lanceur/verrou. Un lancement manuel direct du processus externe
ne peut pas être intercepté par ce gestionnaire.

## Libération et limites

Le travail est exécuté dans un processus enfant distinct. À sa sortie, le
système d'exploitation récupère les allocations du processus et les contextes
GPU associés. En cas d'annulation clavier, le lanceur demande l'arrêt, attend
jusqu'à dix secondes puis force l'arrêt du processus enfant. Une erreur de
précontrôle n'ouvre aucun processus de génération.

Ce mécanisme ne peut pas garantir la libération de ressources détenues par un
processus externe qui ne serait pas son enfant, ni annuler un processus distant.
Il ne peut pas non plus détecter une génération lancée sans utiliser le verrou.

## Mesures de référence — à compléter sur la machine RTX 4070 Laptop

Le lanceur peut désormais produire un rapport de durée et de disponibilité
RAM/VRAM échantillonnée avec `--report` et `--measure-vram`. Aucune mesure
RAM/VRAM/durée n'est publiée comme validée dans ce commit :
l'environnement de développement ne dispose pas de la RTX 4070 Laptop cible.
Le protocole de mesure à exécuter sur la machine de référence est :

1. Fermer les applications 3D et relever la RAM disponible et la VRAM libre.
2. Exécuter un pilote Blender représentatif avec une image/rendu identique à
   chaque répétition ; noter la durée, le pic RAM du processus et le pic VRAM.
3. Refaire le relevé pour la génération sans rendu si cette variante est utile.
4. Répéter trois fois après retour à un état mémoire comparable et conserver
   les valeurs brutes, pas seulement la moyenne.
5. Mesurer TRELLIS.2 séparément dans son dépôt/fork réel avant de définir ses
   budgets et de l'autoriser à partager le même verrou.
6. Valider ensuite les budgets avec une marge issue des pics observés et
   documenter les compromis de temps. Ne pas modifier les réglages de qualité
   pendant cette campagne.

| Pipeline | RAM pic | VRAM pic | Durée | Réglages | Statut |
|---|---:|---:|---:|---|---|
| Blender pilote | À mesurer | À mesurer | À mesurer | Pack pilote, avec/sans rendu à préciser | Non mesuré |
| TRELLIS.2 | À mesurer | À mesurer | À mesurer | Fork et options à identifier | Non audité |

Les tests automatisés couvrent le refus sur budget RAM insuffisant,
l'indisponibilité du relevé VRAM, le rejet des valeurs invalides et la
libération du verrou après exception. Ils ne remplacent pas une mesure
matérielle sur la configuration cible.
