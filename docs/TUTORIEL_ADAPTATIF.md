# Guide de découverte adaptable aux classes

Un guide accompagne chaque personnage pendant l'exploration, en solo comme en
multijoueur. Il complète le scénario et ses quêtes sans bloquer les commandes,
attribuer de récompenses supplémentaires ou modifier la simulation partagée.

## Parcours

1. Accueil et explication du guide.
2. Déplacement et choix d'une cible.
3. Attaque de base, avec la portée du personnage.
4. Ressources réellement présentes dans sa fiche.
5. Une étape par compétence débloquée : nom, effet, cible, coût, ressource,
   portée, incantation et concentration.
6. Dépeçage et inventaire.
7. Dialogue avec les habitants et journal de quêtes.
8. Forge, compatibilité des recettes et équipement.

Les déplacements observés, les commandes acceptées et les événements de
compétence du personnage font progresser le guide. Les incantations commencées
mais non résolues et les compétences des autres joueurs ne valident pas une
étape de compétence. Les événements déjà présents au chargement ne sont pas
réinterprétés comme de nouvelles actions.

Chaque étape peut être passée, notamment si un soin exige une blessure ou une
résurrection un allié mort. Le bouton distingue ce passage manuel d'une action
observée dans les données de progression. **Masquer le guide** ferme l'aide ;
**Options → Reprendre le guide de ma classe** la rouvre à la première étape
restante. Les touches affichées suivent les raccourcis personnalisés.

## Ajouter une classe dans le Builder

Aucune branche `Knight`, `Mage`, etc. n'est utilisée par `tutorial_guide.js`.
Le guide lit la vue publique du personnage : `class_name`, `attack_range`,
`energies` et `skills`. Ajouter normalement une classe jouable et ses compétences
dans le Builder, valider et exporter le catalogue suffit pour que le guide
utilise ces données. Le libellé de classe vient du catalogue chargé par le client.

Les types actuels `DAMAGE`, `DEBUFF`, `HEAL`, `BUFF`, `RESURRECT` et `INVOCATION`
fournissent les consignes de ciblage. Un nouveau type reçoit une consigne
générique « cible autorisée par cette compétence », avec ses propres données.
Une classe sans compétence ou sans énergie ne reçoit pas d'étape impossible
sur un sort ou une énergie absents. Une compétence débloquée après une montée
de niveau apparaît automatiquement dans le guide.

La progression est locale à l'appareil, indexée par mode, identifiant de
personnage et classe. Elle survit au rechargement avec le stockage local ; elle
reste en mémoire pour la session si ce stockage est refusé. Ce guide n'est pas
un nouveau champ obligatoire des sauvegardes SQLite et ne synchronise pas ses
cases cochées entre appareils.

## Vérifications

```powershell
node --test test/e2e/node/verify_adaptive_guide.cjs
python test/checks/verify_onboarding.py --output .data/onboarding-profiles.json
python test/checks/verify_optional_content.py --ui-fixtures .data/quest-ui.json
node test/e2e/browser/verify_audio_guide_browser.cjs .data/quest-ui.json .data/onboarding-profiles.json
```

Le test couvre les cinq classes jouables actuelles et un `BardeFutur` avec une
ressource `Ferveur` et un `Chant solaire` absents du jeu initial. Il vérifie aussi
l'apparition d'une nouvelle compétence, la reprise, l'isolation des personnages
et les événements confirmés. Les captures du client sont dans `.data/audio-guide/`.
