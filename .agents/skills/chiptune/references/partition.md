# Partition et arrangement

Le moteur accepte un morceau par fichier JSON. Donner un identifiant ASCII à chaque morceau et une liste de pistes. Chaque ligne est une mesure. Les événements sont séparés par des espaces et codés `note:durée`, la durée étant exprimée en temps. Écrire `R` pour un silence et `C#5` pour une note chromatique. Chaque mesure doit totaliser `beats_per_bar` et les pistes doivent avoir le même nombre de mesures.

```json
{
  "id": "prairie",
  "bpm": 100,
  "beats_per_bar": 4,
  "tracks": [
    {"wave": "pulse", "duty": 0.25, "gain": 0.24, "bars": [
      "E5:1 G5:0.5 A5:0.5 G5:1 E5:1",
      "D5:1 C5:1 G4:1 R:1"
    ]},
    {"wave": "triangle", "gain": 0.18, "bars": [
      "C3:2 G2:2",
      "G2:2 B2:1 G2:1"
    ]}
  ]
}
```

Ce fragment illustre la syntaxe. Pour créer une boucle complète, prolonger le thème avec une réponse, une variation et un retour. Utiliser jusqu'à deux pistes `pulse`, une `triangle` et une `noise` pour un arrangement inspiré de la NES. Les hauteurs de bruit MIDI recommandées sont 36, 38 et 42 pour grosse caisse, caisse claire et charley.

Pour reprendre un ensemble de biomes semblable à celui d'un RPG d'exploration, commencer par trois morceaux représentatifs et décliner les autres après comparaison.

| Zone | Choix d'écriture |
| --- | --- |
| Prairie, forêt, village | Exposer le thème dans la prairie. En forêt, espacer les réponses et assombrir l'harmonie. Au village, lui donner un balancement et une cadence chaleureuse. |
| Grotte, marais | Adapter un fragment du thème à un mode plus sombre. En grotte, laisser des silences entre les réponses. Dans le marais, privilégier une basse lente et des accents décalés. |
| Montagne, sanctuaire | Employer des intervalles ouverts et une mélodie ascendante pour la montagne. Au sanctuaire, étirer le motif et tenir les basses. |
| Port, côte, océan, lac, rivière | Écrire un motif aquatique commun. Le port peut alterner basse et réponse rythmique, l'océan s'appuyer sur une houle régulière en 6/8, le lac sur des notes tenues. Pour saisir du 6/8 dans le moteur, employer deux temps par mesure avec des durées comme `1/3` et `2/3`. |
