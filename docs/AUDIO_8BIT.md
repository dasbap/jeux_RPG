# Musique 8 bits et effets

Le client utilise un synthétiseur Web Audio local. Les mélodies et effets sont
originaux, générés avec des ondes carrées et triangulaires ; aucun abonnement,
fichier distant ou téléchargement sonore n'est nécessaire. Le style est
chiptune : « 8 bits » décrit le timbre, pas la résolution PCM des aperçus WAV.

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
carte d'un biome existant hérite de son ambiance ; son identifiant fournit une
variation déterministe du motif. Un biome et un nom inconnus utilisent la forêt
par défaut. Les catégories sont dans `RPGSoundscape.theme` de `audio.js`.
Le changement se fait à la prochaine phrase musicale, jusqu'à huit pulsations
après l'arrivée. Le combat ajoute une couche rythmique après une action observée,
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

## Vérifier et écouter

Le skill externe [audio-design](../.agents/skills/audio-design/SKILL.md) est
installé à la même révision amont que les autres skills du projet. Ses concepts
sont adaptés à Web Audio, sans changement de moteur.

```powershell
node --test scripts/verify_audio.cjs
node scripts/preview_zone_audio.cjs
```

Le second contrôle produit `.data/audio-preview/index.html`, douze ambiances et
un aperçu des effets de douze secondes chacun. Il utilise le synthétiseur de
production dans `OfflineAudioContext`, puis vérifie le PCM non silencieux et
l'absence d'écrêtage des échantillons. Le rapport contient crête et RMS ; ce
court aperçu ne constitue pas une mesure LUFS/true-peak d'une partie complète.
Il permet une écoute locale au casque et sur haut-parleurs avant d'affiner le mix.

Le test Chromium du client complet vérifie les réglages et la création des voix.
Le poste de test sans périphérique audio n'avance pas son horloge de sortie
temps réel ; le rendu PCM est donc vérifié séparément hors ligne. L'audibilité
sur les haut-parleurs d'un poste joueur n'est pas déduite de cet essai.
