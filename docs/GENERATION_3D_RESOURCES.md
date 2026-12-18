# Gestion des ressources de génération 3D

## Périmètre constaté dans le fork

Le dépôt intègre Blender 5.3 portable pour la génération des GLB et les rendus
Cycles. Les commandes et options Blender sont celles du script
`scripts/blender_rpg_pack.py` : `--only`, `--render` et `--output`.
Le rendu sélectionne le moteur Cycles, 24 samples, une résolution de
512 × 512 et le débruitage. En revanche, `render_setup()` ne sélectionne pas
explicitement `scene.cycles.device = "GPU"` et n'active aucun périphérique
CUDA/OptiX dans les préférences Blender. L'option `--render` seule ne prouve
donc pas une utilisation de la RTX 4070 : le rendu peut rester sur CPU. Avant
une campagne VRAM, configurer et vérifier le périphérique GPU dans Blender,
puis conserver cette configuration identique pour chaque répétition. Le script
ne définit pas de backend TRELLIS.2, d'offloading CPU, de quantification ni de
paramètre de déchargement mémoire.

TRELLIS.2 n'est pas présent dans les dépendances ou l'arborescence suivie de ce
dépôt à la date de cet audit. Les options de son fork doivent être relevées
dans le dépôt exact qui le fournit avant d'être exposées ici.

## Exécution sérialisée et contrôles préalables

Toutes les générations qui veulent partager le verrou doivent être lancées
via `scripts/generation_resources.py`. Le verrou inter-processus global
empêche deux jobs coopérants (Blender ou un futur adaptateur TRELLIS.2) de
détenir simultanément le créneau de génération. Le verrou est libéré en cas de
retour normal, exception ou interruption du lanceur. L'attente peut être
bornée avec `--lock-timeout-seconds`; si le créneau reste occupé au-delà du
délai, le lancement échoue explicitement sans démarrer le générateur.

Exemple PowerShell, après avoir mesuré le besoin de la commande concernée :

```powershell
.venv-reprise\Scripts\python.exe scripts/generation_resources.py --measure-vram --gpu-index 0 --report .data/generation/blender-pilot.json -- .toolchains\blender-5.3.0-windows-x64\blender.exe --background --python-exit-code 1 --python scripts/blender_rpg_pack.py -- --only chevalier_original --render --output dist/blender-pilot
```

Ajouter `--required-vram-gib <VRAM_REQUISE_MESUREE>` seulement si la tâche
utilise réellement le GPU et si `nvidia-smi` est disponible. L'index GPU peut
être sélectionné avec `--gpu-index`. Les valeurs entre chevrons sont des
paramètres à remplacer par des mesures, pas des valeurs par défaut.

Le rapport JSON distingue trois périmètres :

- `generator_process` : PID racine, pic RSS/working set et VRAM attribuée à ce PID. Sous Windows, le pic working set est lu via `GetProcessMemoryInfo`; sous Linux, le pic RSS noyau est lu dans `/proc/<pid>/status` (`VmHWM`).
- `process_tree` : agrégation des processus vivants observés sous le PID racine avec `psutil` (`children(recursive=True)`). À chaque échantillon, les USS courants des PID distincts sont additionnés ; le pic publié est le maximum de ces sommes simultanées, et non la somme de pics historiques individuels. La liste des PID est dédupliquée. Les processus qui terminent entre l'énumération et la lecture mémoire, ou auxquels l'accès est refusé, sont comptés comme indisponibles pour cet échantillon. Les descendants déjà ré-adoptés après la disparition de leur parent peuvent ne plus être identifiables par l'arbre psutil : le statut et les PID observés ne garantissent donc pas une couverture exhaustive. Les mesures VRAM du groupe additionnent les lignes `nvidia-smi` dont le PID appartient à l'arbre observé, sans compter deux fois un PID.
  La mémoire est mesurée via `psutil.memory_full_info().uss` (Unique Set Size), qui exclut les pages partagées comptabilisées dans plusieurs RSS ; si USS n'est pas accessible pour un PID, celui-ci est signalé comme indisponible au lieu d'utiliser une approximation RSS.\n- `system_memory` : RAM disponible minimale et VRAM libre minimale observées, avec leurs variations depuis le début. Ces valeurs concernent tout le système et ne représentent jamais la consommation du processus.

Si une commande Windows `.cmd` ou `.bat` est lancée, le PID racine est le shell intermédiaire : `root_process_role` le signale comme `command_wrapper`. Les mesures du PID racine ne doivent pas être présentées comme celles de Blender. L'agrégat `process_tree` inclut les descendants observés, notamment Blender lorsqu'il reste dans l'arbre de processus.

Les mesures VRAM par processus et par arbre sont rapportées en octets après conversion des Mio fournis par `nvidia-smi` (`valeur × 1024²`). La requête est limitée au GPU sélectionné avec `--id=<gpu-index>`. Une ligne absente, `N/A`, invalide ou plusieurs lignes pour le même PID rendent la mesure indisponible plutôt que de choisir une valeur arbitraire. La VRAM par processus est échantillonnée et peut manquer un pic plus bref
que l'intervalle d'échantillonnage. Le pic RSS Linux `VmHWM` est maintenu par
le noyau et ne dépend pas de cet intervalle. Le pic working set Windows est fourni par
le système et peut inclure des pages qui ne sont pas résidentes au même instant. La
variation de mémoire système peut inclure d'autres applications, le cache et
les allocations/libérations concurrentes. Elle ne doit pas être interprétée
comme une mesure exacte du générateur. Le tableau `samples` du JSON conserve chaque relevé horodaté relativement au début de l'exécution, avec les valeurs brutes disponibles pour le système et le processus ; une valeur `null` indique une mesure indisponible. Conserver ces fichiers JSON bruts et répéter les mesures.

Le contrôle compare la mémoire disponible à la quantité requise déclarée.
Aucun budget par défaut ni marge arbitraire n'est imposé. Si la mesure requise
n'est pas disponible, le contrôle demandé échoue explicitement avant lancement.
Sans budget configuré, la mesure affichée est informative et ne garantit pas
l'absence de saturation.

Pour qu'un futur adaptateur TRELLIS.2 évite les conflits avec Blender, il doit
appeler le même lanceur/verrou. Un lancement manuel direct du processus externe
ne peut pas être intercepté par ce gestionnaire.

## Libération et limites

Le travail est exécuté dans un processus enfant distinct. Sur POSIX, le
descripteur du verrou est transmis à ce processus : si le parent est tué
brutalement, le verrou reste donc détenu tant que le processus générateur
direct conserve ce descripteur. Le processus enfant est lancé dans une session
distincte afin que le timeout puisse arrêter son groupe. Le timeout est
configurable avec `--timeout-seconds`; son code de retour est 124. Une
annulation clavier demande l'arrêt du groupe de processus POSIX, puis force
son arrêt après le délai de grâce. Une erreur de précontrôle n'ouvre aucun processus de
génération.

Cette protection POSIX ne couvre pas un enfant qui ferme explicitement le
descripteur transmis, ni ses propres descendants qui ne le ré-héritent pas.
Sous Windows, le processus générateur est affecté à un Job Object configuré
avec `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. La fermeture brutale du parent ferme
le handle du Job Object et demande au système d'arrêter le processus ainsi que
ses descendants ; le verrou du parent est alors libéré. Si la création ou
l'affectation au Job Object échoue, le lancement est interrompu et le processus
est arrêté plutôt que de continuer sans cette protection. L'affectation se
fait juste après la création du processus : la très courte fenêtre précédant
cette affectation ne peut pas être supprimée avec l'interface `Popen` utilisée. Le relevé `nvidia-smi` peut ne pas exposer les processus graphiques
sous certains modes de pilote Windows (WDDM). Avec un lanceur `.cmd` ou `.bat`,
le PID suivi peut aussi être celui du shell intermédiaire : dans ce cas, le pic VRAM du
processus reste `null` et la VRAM système demeure une mesure distincte. Les lancements Windows restent sérialisés tant que le lanceur parent
est vivant.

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

Les tests automatisés couvrent le refus sur budget RAM insuffisant, le délai
d'attente du verrou, l'énumération d'arbres de processus imbriqués, la
disparition du processus racine, le statut indisponible, l'agrégation VRAM de
PID distincts, le relevé VRAM associé à un PID exact,
l'indisponibilité du relevé VRAM, le rejet des valeurs invalides, la
sérialisation de processus indépendants, la récupération du verrou après
mort brutale du parent sur POSIX, la sortie en erreur et le timeout. Ils ne
remplacent pas une mesure matérielle sur la configuration cible.
