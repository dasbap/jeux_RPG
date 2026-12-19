# Recheck de normalisation après intégration du journal

28 novembre 2026 — sources locales modifiées à partir de `b361244`.

**Il reste de la normalisation à faire.** L’intégration du journal a corrigé la
présentation et la navigation, mais ne réalise pas les modèles métier manquants.
Ce recheck est un audit : aucun code du jeu, catalogue ni sauvegarde réelle n’a
été modifié pendant ce contrôle. Aucun build, export Builder ou déploiement.

Le skill `rpg-normalisation` utilisé lors de cet audit historique n'est pas présent dans l'arbre actuel du dépôt. Les règles de maintenance documentaire actuellement versionnées sont décrites dans le skill [`game-docs`](../../.agents/skills/game-docs/SKILL.md). L’examen commence par menus, dialogues, puis inventaire.
Les [preuves actuelles](preuves/recheck-normalisation.json) complètent le
[rapport initial](RAPPORT.md) ; elles ne le remplacent pas rétroactivement.

## Ce que le journal a effectivement corrigé

- [x] Deux pages ouvertes et dix rubriques atteignables par les marque-pages.
- [x] Retour avec historique, fermeture et retour du focus ; saisie conservée.
- [x] Filtres principaux et sous-pages contextuels placés en haut.
- [x] Carte transparente dans la page droite, ancienne barre supprimée,
  cadrage global, zoom et glissement conservés.
- [x] Une seule créature par fiche sur les deux pages, avec feuilletage et
  sélection 2D/3D.
- [x] Rubrique Guide créée, avec accès au tutoriel adaptatif déjà existant.

Les règles **NORM-059, 060 et 061** peuvent donc être considérées satisfaites
dans le périmètre testé. Les menus ont été parcourus à nouveau dans le vrai
client servi par HTTP sur une base temporaire. Les contrôles de géométrie du
journal restent dans `.data/journal-integration/checks.json` : 1440, 1920 et
844 pixels de large. Le format étroit contrôlé est en paysage.

## Checklist des écarts restants

Les identifiants N01–N16 sont conservés pour suivre le premier inventaire.
« À formaliser » signale une donnée ou décision manquante, sans affirmer que
chaque PNJ contredit la règle. Aucun défaut critique nouveau n’est établi dans
ce périmètre ; les écarts métier confirmés ci-dessous sont majoritairement majeurs.

| Priorité | ID | État après recheck et critère de correction |
| --- | --- | --- |
| [ ] Majeur | N01 | **Présentation corrigée, responsabilité encore partielle.** Le commerce reste dans Inventaire, dans un volet repliable. Le déplacer vers l’interaction avec le marchand ; conserver un lien et le solde utiles à l’achat. Ses filtres sont aussi encore dans la page. Sources : `journal_ui.js:116`, `app_tutorial.js:236`, capture `inventory-1440.png` du recheck. |
| [ ] Majeur | N02 | **Restriction d’information non réalisée.** Avec le monde vivant activé, stocks et gestion des deux villes sont toujours transmis hors mairie/entrepôt. Le journal masque le panneau par CSS ; il ne filtre pas les données. La sonde reçoit ces informations depuis `rosee_prairies`. Restreindre la réponse moteur aux renseignements accessibles et créer les consultations aux guichets appropriés. |
| [ ] Majeur | N07 | **Compétences trop lointaines.** Un chevalier niveau 1 voit les acquisitions des niveaux 5, 10 et 20 ; seule celle de niveau 5 respecte la fenêtre demandée. Limiter à niveau courant +5 dans la vue moteur ; compléter description de classe et réputation personnelle. |
| [ ] Majeur | N08 | **Connaissance du bestiaire non graduelle.** Un gobelin seulement marqué comme vu, avec zéro élimination, livre déjà statistiques et faiblesses. La fiche unique et les visuels sont corrigés ; observation des capacités, paliers par espèce et renseignements achetés indépendants restent à implémenter. |
| [ ] Majeur | N10 | **Social incomplet.** Amis, équipe et guilde fonctionnent ; le carnet des PNJ rencontrés, le regroupement par rôle/localité, les services rendus, la confiance estimée et les aventuriers connus manquent. Définir le partage mutuellement consenti des informations supplémentaires. Ne pas confondre les positions des alliés connectés avec le carnet RP des aventuriers. |
| [ ] Majeur | N11 | **Options incomplètes.** Pas de suppression définitive avec nom exact + case de confirmation, ni FPS personnalisés/illimités et modes de fenêtre dans Options. Le plein écran existe dans le menu natif Electron. Les favoris existent déjà dans le HUD et sont mémorisés : il manque leur édition depuis Options, pas toute la fonctionnalité. |
| [ ] Mineur | N12 | **Quêtes encore présentées comme tâches techniques.** Le titre « Notes et objectifs » ne transforme pas les cartes existantes : « donneur de quête », « Prérequis à remplir » et catégories techniques restent visibles. Rédiger notes, intentions, indices et engagements depuis le point de vue du personnage. |
| [ ] Majeur | N05 | **Dialogues RP à reprendre au-delà des trois anciens exemples.** Neuf passages utilisés par les réponses du moteur sont identifiés ci-dessous ; trois autres sont stockés mais non consommés dans le parcours actuel. Corriger aussi leurs générateurs pour éviter leur retour. |
| [ ] Majeur | N06 | **Caractérisation encore partielle.** Les 24 définitions narratives portent surtout salutations et sujets. Les conditions de faits/quêtes permettent déjà une mémoire de services limitée ; elles ne constituent pas un modèle complet de rôle, milieu social, persona, confiance et renommée locale. La disponibilité avant les longues réponses reste à traiter. |
| [ ] Majeur | N03 | **Sac incomplet.** Les filtres réels sont Tout le sac / Équipement / Matériaux. Pas de modèle opérationnel couvrant capacité commune, piles par objet, catégories demandées, amélioration du sac, poids, ralentissement et immobilité. Ne pas déduire ces capacités du nombre de cases dessinées. |
| [ ] Majeur | N14 | **Équipements : découverte et vente incomplètes.** Les pièces possédées peuvent être équipées/déséquipées et les doublons sur soi sont bloqués. Le casque possédé reste refusé à la vente avec `unknown_item`. Le catalogue connu par visite, distinct de la possession, et la comparaison au survol restent à compléter. La réserve actuelle n’est pas une banque. |
| [ ] Majeur | N04 | **Banques à implémenter.** Dépôts d’objets par établissement, transport tarifé, fonds retirables dans toute banque à portée, consultation gratuite et autorisation de débit unique n’ont pas leur parcours opérationnel. Le survol du solde affiche les conversions monétaires, pas les fonds en banque. |
| [ ] Majeur | N13 | **Succès sans gain d’XP.** La sonde provoque sept déblocages après cent événements d’élimination : XP avant 0, après 0. Ajouter une récompense unique, jamais reversée à la consultation ou à la reprise. Le montant reste une décision ouverte. Les tests de comptage par espèce passent. |
| [ ] Majeur | N15 | **Contrat Builder de normalisation manquant.** Les cinq catalogues sont valides et identiques à leur export livré. L’export copie ces catalogues, sans documentation dérivée des faits RP ni exceptions ciblées. Définir le schéma et son contrôle ; cet audit n’exécute aucun export/build. |
| [ ] À formaliser | N16 | **Économie qualitative partielle.** Monnaie, auberges, échanges et certaines bases du monde vivant sont présents. Le commerce ordinaire ne vérifie pas de budget propre au marchand avant d’acheter au joueur. Pauvreté individuelle, provenance/stockage, tiers payeurs et dettes de travail restent à structurer. Les nouvelles formules mondiales sont différées. |
| [ ] À formaliser | N09 | **Magie, religions et secours à structurer.** Les énergies et les combats existants ne représentent pas à eux seuls prière, allégeance, capacités distinctes des Églises et résurrection limitée des PNJ. L’absence de ces modèles n’établit pas une contradiction de chaque personnage ; conserver les règles confirmées sans inventer leurs valeurs. |

## Dialogues : lecture des candidats en contexte

Les cinq catalogues éditables et livrés sont identiques. Le scan a parcouru
**187 chaînes de répliques ou de dialogue enregistrées**, pour **23 candidats**.
Les mots détectés ne sont pas tous des erreurs : « niveau du lac », « compte
rendu » et les repères d’une carte physique ne sont pas des références au jeu.

Neuf passages à corriger sont reliés aux réponses effectivement sélectionnées
par `narrative.py` et affichées comme paroles dans `#story-response` :

| Donnée canonique dans `projects/authored/content.json` | Écart |
| --- | --- |
| `quests.0.dialogue.accept` | « rendez la quête à Mira » et « Récompense d’accès » à la forge. |
| `quests.24.dialogue.accept` | « rendez-lui cette quête » et comparaison des récompenses des deux conclusions. |
| `quests.30.dialogue.accept` | Le PNJ exclut les slimes « des autres cartes » du compteur. |
| `narrative.npcs.mira.topics.0.text` | « dix grandes cartes entre nos villes ». |
| `narrative.npcs.mira.topics.1.text` | La démarche pour l’atelier est présentée comme une quête à rendre et un contrat qui ouvre la forge. |
| `narrative.npcs.mira.topics.5.text` | L’aubergiste peut fixer « ton unique point de réapparition ». |
| `narrative.npcs.neran.topics.2.text` | Garrik travaille à la forge « de cette même carte ». |
| `narrative.npcs.oriel.topics.3.text` | Équivalence d’accès/récompenses et choix « définitif pour ton récit ». |
| `narrative.npcs.oriel.topics.5.text` | Les repères sont expliqués par « les noms de leurs cartes ». |

Les trois `quests.30/31/32.dialogue.active` parlent aussi de la « carte indiquée ».
Le moteur narratif actuel lit `accept` et `complete`, pas ce champ `active` :
les normaliser comme contenu latent, sans prétendre les avoir entendus en jeu.
`quests.25.dialogue.accept`, « contrat facultatif répétable », est un candidat
de reformulation : la récurrence d’une patrouille peut être RP, la formulation
actuelle ressemble à une catégorie de menu. Il n’est pas inclus dans les neuf
violations confirmées.

Les indications purement géographiques doivent être préservées. Les sources à
reprendre comprennent aussi `scripts/author_directions.py` et
`scripts/brume_quest_catalog.py`. Les boutons « Accepter cette quête » et
« Rendre la quête » du dialogue doivent devenir des engagements exprimés en RP.
L’acceptation actuelle est explicite et ne rajoute pas de popup de confirmation :
conserver cette propriété. Le cours de conversion affiché dans l’interface de
commerce n’est pas assimilé à une réplique de marchand.

## Ressources et ordre de correction

Le défaut technique **R01** du premier audit est également reproduit dans le
callback réel des sources Electron : le nom de sauvegarde solo historique est
accepté, le nom utilisé par le téléchargement en ligne vers solo est rejeté.
Ce point reste à corriger pour rendre ce parcours disponible dans le client
Windows après un futur build demandé. Le binaire installé n’a pas été testé ici.

Les ressources présentes suffisent pour commencer par la séparation commerce /
sac, la restriction des compétences à +5, les formulations RP et le contrôle des
informations municipales. Les captures du journal et les assets sont disponibles ;
aucune nouvelle image n’est nécessaire à ces corrections.

Avant les fonctionnalités suivantes, il reste à préciser les capacités et piles
du sac, les poids et seuils, les paliers de connaissance et prix des
renseignements, l’XP des succès, les paramètres de transport bancaire et les
budgets/formules du futur plan économique. Une partie de ces décisions est
explicitement différée. Ne pas les inventer pour fermer une case de checklist.
La [liste des ressources du premier audit](RESSOURCES.md) reste pertinente, sauf
la maquette du journal qui est maintenant réalisée.

L’ordre conseillé conserve celui du skill : responsabilités des menus et
informations révélées → dialogues et quêtes RP → contrats du sac/équipement →
banques et fonctionnalités dépendantes. Pour une future demande de correction :
régression logique avant modification, correction par point, puis recheck.

## Vérifications réellement exécutées

- **101 tests Python passent** : monnaie, auberges, succès et portée par espèce,
  narration, quêtes de Brume, gestion d’équipement, bestiaire et économie.
- **28 tests Node passent** : journal, atlas, équipement et bestiaire.
- Les **dix menus réels** ont été parcourus dans Chromium avec le monde vivant
  activé, serveur local et base de test temporaires ; aucune erreur de page.
- `Project('projects/authored').validate()` passe, sans sauvegarde ni export.
  Les cinq catalogues source et livrés sont identiques octet pour octet.
- Les probes de progression, bestiaire, informations municipales, succès et vente
  ont été rejouées dans une nouvelle partie solo en mémoire.
- Le callback `will-download` réel d’Electron a été exercé isolément : R01 est
  toujours reproduit, sans lancement de l’application.

Les commandes, scripts, captures et traces sont conservés dans
`.data/normalisation-recheck-20261128/` ; leur synthèse portable est dans
[recheck-normalisation.json](preuves/recheck-normalisation.json).

Ces tests prouvent les fonctions qu’ils couvrent, pas l’implémentation des
exigences encore absentes. La suite complète du dépôt, Pyodide, le binaire Windows
installé et Android n’ont pas été rejoués dans ce recheck. La matrice historique
des 93 règles reste dans [NORMALISATION.md](NORMALISATION.md) ; seules les
évolutions explicitement vérifiées ici reçoivent un nouveau statut.
