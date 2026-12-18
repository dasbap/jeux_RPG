# Musique 8 bits et effets

Le client utilise Web Audio localement. Les mélodies originales conservent leur
style chiptune ; les effets utilisent des prises CC0 recomposées et des textures
physiques originales pour un rendu plus naturel. Aucun abonnement ni chargement
sonore distant n'est nécessaire pendant la partie. « 8 bits » décrit le timbre
musical, pas la résolution PCM des aperçus WAV.

## Ambiance des zones

| Lieu | Ambiance |
| --- | --- |
| Prairies et vergers | Mélodie claire, espacée et paisible |
| Forêts et lisières | Motif doux et plus mystérieux |
| Villages et quartiers | Mélodie chaleureuse, légèrement plus enjouée |
| Grottes, cryptes, carrières et ruines | Notes plus graves et espacées |
| Marais | Motif feutré et mélancolique |
| Montagnes et cols | Notes ouvertes et aériennes |
| Sanctuaires et bosquets | Motif calme et lumineux |
| Port de Brume et quais | Mélodie maritime chaleureuse |
| Plages et dunes | Notes claires et aérées |
| Océan et archipel | Motif ample et espacé |
| Lacs | Mélodie douce et contemplative |
| Rivières et estuaires | Motif fluide et régulier |

Le thème se déduit du biome et du nom transmis par le Builder. Cela distingue
notamment les Prairies des Lucioles, pourtant classées `forest`. Une nouvelle
carte d'un biome existant hérite de son ambiance et poursuit sa partition.
Un biome et un nom inconnus utilisent la forêt
par défaut. Les catégories sont dans `RPGSoundscape.theme` de `audio.js`.
Le changement se fait à la prochaine fin de phrase de quatre mesures, puis le
nouveau thème démarre sur son premier accord. Cela représente au maximum environ
17 secondes pour les morceaux les plus lents. Le combat ajoute une pulsation
sur la fondamentale de l'accord après une action observée,
puis revient au calme après sept secondes sans action observée. Le motif de la
zone est conservé. Le dialogue atténue la musique sans modifier le volume choisi.

## Réglages et effets

Dans **Options → Son et musique** : activation, volume général, musique,
effets sonores et interface. Les préférences restent propres à cet appareil.
Le son commence après une interaction du joueur, conformément aux restrictions
des navigateurs. L'application continue normalement si l'audio est indisponible.

Les effets couvrent attaques, tirs, incantations, magie, soins, renforts,
affaiblissements, invocations, pas, dépeçage, forge et boutons. Les événements
de combat confirmés sont dédupliqués par rencontre ; les anciennes scènes et
les événements reçus pendant une suspension ne sont pas rejoués en rafale.
Le mixage limite le nombre de voix à 24 et s'arrête lorsque le client est caché.

## Armes et signatures des créatures

L'arme réellement équipée choisit l'attaque : frappe et frottement métalliques
pour l'épée, tension de corde et souffle pour l'arc, incantation ascendante et
résonance pour la magie. La portée seule ne transforme pas une attaque à distance
en tir de flèche. Les effets combinent des prises de lames, de frottements,
d'impacts et de voix animales découpées, filtrées et superposées. Les cris du
rat et du sanglier ont leurs propres sources ; aucun son du loup n'est réutilisé
pour les autres espèces. La banque et ses crédits sont dans
[projects/audio/foley](../projects/audio/foley/README.md).

Le son d'impact dépend de la cible blessée. L'identité vient d'abord du corps
associé à `mob:`, puis de sa classe ; le nom affiché ne choisit jamais l'espèce.
Un golem conserve des chocs minéraux et des pas lourds, un loup des bruits de
pattes et des réactions animales. Les squelettes claquent, les insectes
bourdonnent, les ailes battent, les slimes produisent des sons humides et les
créatures végétales bruissent. Une identité inconnue reçoit un son neutre.

Les dégâts utilisent les événements confirmés ou une baisse des PV publics,
sans doubler la réaction quand les deux arrivent ensemble. L'identité précédente
reste disponible pour le dernier coup d'une créature disparue. Les impacts de
projectiles attendent leur temps de vol visuel. Un soin ne déclenche pas un
bruit de blessure.

Le début d'un appel aux alliés déclenche un cor pour les gobelins et humanoïdes,
un hurlement pour les loups ou une résonance pour les golems. Chaque échéance
d'appel ne joue qu'une fois. Les déplacements des créatures ont un délai par
acteur et un budget par mise à jour ; leur volume baisse avec la distance.
Une entrée de carte ou une reprise d'onglet ne rejoue pas l'historique des sons.

`node test/e2e/browser/preview_entity_audio.cjs` produit quarante-sept exemples WAV et un
lecteur dans `.data/entity-audio/index.html`. Le rendu utilise le véritable
graphe Web Audio, sans périphérique sonore ni build. Il vérifie que chaque effet
est non silencieux, sans écrêtage, et que le golem et le loup sont distincts.
Les 23 extraits de référence, les recettes, auteurs, licences et empreintes
sont conservés dans `projects/audio/foley/`. `python -m scripts.compose_foley`
recompose les prises et actualise les PCM intégrés à `audio.js`, sans build.
Le jeu les décode en mémoire et les fait varier légèrement en vitesse ; aucune
bibliothèque de traitement audio n'est nécessaire sur le poste joueur.
L'écoute permet ensuite de juger le caractère naturel des nouveaux timbres.

## Vérifier et écouter

Le skill externe [audio-design](../.agents/skills/audio-design/SKILL.md) est
installé à la même révision amont que les autres skills du projet. Ses concepts
sont adaptés à Web Audio, sans changement de moteur.

Le skill [chiptune](../.agents/skills/chiptune/SKILL.md), importé depuis l'archive
fournie, a servi à réécrire les douze thèmes. Les partitions modifiables sont
dans `projects/audio/`. Chaque thème possède seize mesures : exposition A,
variation, réponse B et cadence de retour. Deux pistes à impulsions douces et
une basse triangulaire suivent une harmonie écrite. Les notes ne sont plus
mélangées selon l'identifiant de carte.

Le lecteur lie les notes consécutives d'une piste sur un même oscillateur :
la phase reste continue, la hauteur rejoint la suivante en 18 ms maximum et
l'enveloppe garde son niveau entre les notes. Une pause écrite termine la
liaison avec une extinction douce de 90 ms. Des accents modérés soulignent les
temps et le développement de la phrase. Les basses sont tenues et les réponses
prolongées pour soutenir les respirations de la mélodie. Le client garde les
mêmes commandes de volume et d'arrêt ; un changement de thème ouvre une nouvelle
phrase sans glissement depuis l'ancien thème.

Les régions terrestres déclinent un motif ascendant commun. Brume et les zones
aquatiques partagent un second motif en forme de vague. Port et océan emploient
deux grandes pulsations subdivisées par trois ; les autres thèmes emploient
quatre temps. Tempo, harmonie, registre, rythme et densité distinguent les zones.
Les boucles durent environ 23 à 66 secondes. Aucun extrait de BO n'est utilisé.

```powershell
# Actualiser les sources après une retouche de partition, sans build du jeu.
.venv-reprise/Scripts/python.exe -m scripts.compile_zone_music
.venv-reprise/Scripts/python.exe -m scripts.compile_zone_music --check
.venv-reprise/Scripts/python.exe -m pytest -q test/assets/test_zone_music.py

# Export WAV/MIDI avec le moteur du skill.
.venv-reprise/Scripts/python.exe .agents/skills/chiptune/scripts/render.py projects/audio/port.json .data/chiptune-skill
```

Les données sont intégrées dans `audio.js`, déjà embarqué par les clients web,
solo, Electron et Android. La lecture ne dépend ni du skill ni de ses WAV/MIDI.
Un exécutable déjà construit reste inchangé jusqu'au prochain build demandé.

```powershell
node --test test/e2e/node/verify_audio.cjs
node test/e2e/browser/preview_zone_audio.cjs
```

Le second contrôle produit `.data/audio-preview/index.html`, deux passages
complets de chaque ambiance et un aperçu des effets de douze secondes. Il utilise le synthétiseur de
production dans `OfflineAudioContext`, puis vérifie le PCM non silencieux et
l'absence d'écrêtage, les raccords, les pauses et la continuité des voix sur le
second passage. Le rapport contient crête et RMS ; ce rendu ne constitue pas
une mesure LUFS/true-peak d'une partie complète.
Il permet une écoute locale au casque et sur haut-parleurs avant d'affiner le mix.

Le test Chromium du client complet vérifie les réglages et la création des voix.
Le poste de test sans périphérique audio n'avance pas son horloge de sortie
temps réel ; le rendu PCM est donc vérifié séparément hors ligne. L'audibilité
sur les haut-parleurs d'un poste joueur n'est pas déduite de cet essai.

Les rendus avec notes liées sont dans `.data/chiptune-legato/index.html`
(synthétiseur du jeu) et `.data/chiptune-skill/` (partitions, WAV et MIDI du skill).
Le rendu Web Audio contient les enveloppes et le legato propres au client. Son
contrôle sur deux boucles ne détecte aucune fenêtre silencieuse de 250 ms dans
les douze thèmes et vérifie les raccords et l'absence d'écrêtage.
L'appréciation musicale au casque ou sur haut-parleurs reste à faire à l'écoute.
