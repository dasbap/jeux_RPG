# Utiliser l'Atelier de création (Builder)

Ce guide décrit le Builder principal du projet : l'application de bureau **Atelier de création**. Elle sert à modifier le contenu du RPG avant de le charger dans le jeu. Elle est distincte du serveur lancé par `python main.py` et du jeu en ligne de commande.

Le Builder principal regroupe les catalogues du jeu, les réglages, l'éditeur de cartes, le Sprite Maker et les outils audio. L'éditeur de cartes peut aussi être lancé séparément ; ce mode autonome ne remplace pas l'Atelier complet.

## 1. Prérequis et lancement

Le Builder utilise Tkinter. Il faut une installation Python avec Tcl/Tk disponible. Sous Windows, utiliser une installation Python qui inclut Tcl/Tk ; sous Linux, installer le paquet Tkinter de la distribution (souvent `python3-tk`).

Depuis la racine du dépôt :

```powershell
python -m pip install .
python -m jeuxRPG.multiplayer.controller
```

Sous Linux ou macOS, les mêmes commandes Python s'appliquent. Après installation du paquet, le point d'entrée équivalent est :

```text
jeux-rpg-controller
```

Le répertoire du projet est facultatif. Sans argument, le Builder ouvre `projects/authored`. Pour travailler sur une autre copie :

```powershell
python -m jeuxRPG.multiplayer.controller .\projects\ma-campagne
```

Le Builder n'a pas besoin que le serveur du jeu soit lancé. Ne lancez pas `python main.py` pour ouvrir l'Atelier : cette commande démarre le serveur web par défaut.

## 2. Comprendre l'écran principal

La fenêtre s'intitule **Jeux RPG — Atelier de création**.

- La navigation à gauche regroupe les catalogues par domaine.
- La zone centrale affiche le catalogue sélectionné, un filtre et les actions disponibles.
- **Enregistrer** écrit les modifications du projet sur disque.
- **Vérifier le projet** lance le diagnostic de cohérence et affiche les erreurs éventuelles.
- **Ouvrir le Builder de cartes** ouvre l'éditeur graphique des cartes et du monde.
- **Outils avancés…** donne accès à l'annulation, au rétablissement et à l'édition directe du document JSON complet.

Le pied de fenêtre indique si le projet comporte des modifications non enregistrées.

### Groupes de catalogues

| Groupe | Contenu |
| --- | --- |
| Monde et exploration | Cartes et zones, paramètres du monde, arrêts et lignes de diligence, profils de réapparition |
| Histoire et personnages | PNJ, dialogues et indices, quêtes, tutoriel, succès, contrats |
| Créatures et combat | Créatures, enchaînements de rencontres, classes, compétences, invocations et expérience |
| Économie et équipement | Économie, matériaux, recettes, ensembles d'équipement, emplacements et coûts rares |
| Religion | Divinités, églises et lieux de culte |
| Configuration et apparence | Règles du jeu, interface, sprites et audio |

Les intitulés visibles dans l'application sont les références à suivre si le nom d'une section évolue.

## 3. Modifier un élément de catalogue

1. Choisir un groupe dans la navigation de gauche.
2. Sélectionner la section souhaitée.
3. Utiliser le champ **Filtrer par nom, identifiant ou détail** pour retrouver un élément.
4. Sélectionner une ligne pour afficher son nom, son identifiant technique et ses détails.
5. Cliquer sur **Modifier**, ou double-cliquer sur la ligne.
6. Renseigner le formulaire puis valider.

Selon la section, les actions disponibles peuvent inclure :

- **Ajouter** pour créer une entrée ;
- **Modifier** pour changer l'entrée sélectionnée ;
- **Aperçu et références** pour afficher un aperçu et les éléments qui utilisent cette entrée ;
- **Autres actions → Dupliquer l'élément** pour créer une copie ;
- **Autres actions → Renommer l'identifiant** pour changer une référence technique ;
- **Autres actions → Supprimer l'élément** pour retirer une entrée.

Les actions dépendent du type de catalogue. Certains éléments structurels sont fixes et ne peuvent pas être supprimés ou ajoutés depuis leur tableau. Une suppression ou un renommage peut être refusé si des références ou des règles de cohérence seraient cassées.

### Bonnes pratiques sur les identifiants

Les identifiants techniques servent aux références entre cartes, PNJ, quêtes, compétences et autres contenus. Le nom affiché est destiné au joueur ; l'identifiant sert au système.

- Garder des identifiants courts, stables et explicites.
- Vérifier les références affichées par **Aperçu et références** avant un renommage ou une suppression.
- Ne pas remplacer un identifiant utilisé par le tutoriel ou par un autre catalogue sans mettre à jour les références associées.
- Lancer **Vérifier le projet** après une série de modifications.

## 4. Utiliser le Builder de cartes

Depuis le panneau latéral, cliquer sur **Ouvrir le Builder de cartes**. L'éditeur graphique permet de travailler sur les cartes, leur terrain, les zones, les objets placés, les PNJ, les spawners et les passages.

Le Builder de cartes dispose de ses propres outils et panneaux. Pour le détail des outils de peinture, des propriétés de carte, des portes, des patrouilles, des zones, de l'assemblage et des trajets, consulter le [guide détaillé du Builder de cartes](BUILDER_GUIDE.md).

Quelques règles importantes :

- Une carte et une zone ne sont pas la même chose : `zone_id` rattache une carte à une zone, tandis qu'un passage ou un trajet définit une liaison de déplacement.
- Une nouvelle carte n'est pas automatiquement accessible depuis les autres cartes. Il faut créer les passages ou trajets appropriés.
- Les cases d'arrivée doivent être praticables et les connexions doivent être cohérentes.
- Le bouton d'enregistrement de l'éditeur intégré enregistre le projet complet. En fermant l'éditeur en conservant les changements dans le contrôleur, ceux-ci restent en mémoire et peuvent être enregistrés ensuite depuis la fenêtre principale.
- Le rendu 3D de prévisualisation est une aide visuelle ; les règles de déplacement restent définies par les données de carte et validées par le moteur.

Pour les trajets rapides, les rues et les relations entre zones, vérifier le graphe global après modification. Un lien de zone ne crée pas à lui seul un passage physique entre deux cartes.

## 5. Régler l'interface du jeu

Ouvrir la section **Interface** dans le groupe **Configuration et apparence**.

1. Choisir le groupe de réglages dans les onglets internes.
2. Modifier les dimensions, positions, couleurs ou paramètres disponibles.
3. Observer l'aperçu schématique qui se met à jour pendant la saisie.
4. Cliquer sur **Appliquer à l'interface**.
5. Enregistrer le projet avec le bouton principal **Enregistrer**.

**Valeurs par défaut** restaure les paramètres par défaut. **Recharger les réglages du projet** abandonne les saisies non appliquées et recharge les valeurs du projet. Les actions d'annulation et de rétablissement du contrôleur couvrent aussi les réglages appliqués.

L'aperçu est schématique : il ne garantit pas un rendu pixel pour pixel à toutes les résolutions. Les réglages sont décrits plus précisément dans [Onglet Interface du Builder](INTERFACE_BUILDER.md).

## 6. Créer et associer des sprites

Dans **Sprites / Sprite Maker**, cliquer sur **Ouvrir le Sprite Maker**.

Le Sprite Maker sert à créer ou modifier des sprites, leurs animations et leurs associations aux entités. Les changements appliqués sont d'abord intégrés au projet en mémoire. Il faut ensuite enregistrer le projet depuis l'Atelier pour les conserver sur disque.

Le guide [Sprite Maker et entités](SPRITES.md) décrit les opérations de dessin, d'association, les formats PNG et les vérifications disponibles.

## 7. Gérer les sons

La section **Audio** permet de parcourir les fichiers WAV, de les écouter, d'importer des sons et de les associer aux recettes de bruitages du jeu.

Après l'import ou la modification d'une association, enregistrer le projet. Les fichiers sources présents dans un dossier de production ne sont pas nécessairement utilisés par le jeu tant qu'ils ne sont pas intégrés à une recette ou à un catalogue chargé.

Voir [Musique et effets sonores](AUDIO_8BIT.md) pour les détails de la bibliothèque et des associations audio.

## 8. Vérifier, annuler et enregistrer

### Vérifier le projet

Cliquer sur **Vérifier le projet** avant une sauvegarde importante ou après une modification de références. Le diagnostic affiche les erreurs détectées dans les données du projet. Corriger les erreurs avant de considérer le contenu comme prêt à être chargé dans le jeu.

La validation ne remplace pas un essai en jeu : une donnée structurellement valide peut encore produire un résultat visuel ou fonctionnel inattendu.

### Annuler et rétablir

Ouvrir **Outils avancés…** puis utiliser :

- **Annuler** pour revenir à l'état précédent ;
- **Rétablir** pour restaurer une modification annulée.

L'historique du contrôleur conserve au maximum 30 états. Une fermeture de l'application ne constitue pas un historique durable ; enregistrer les étapes importantes.

### Enregistrer

Cliquer sur **Enregistrer** dans la fenêtre principale. Le Builder valide le projet puis écrit ses catalogues. En cas d'erreur, le message affiché indique pourquoi l'enregistrement a été refusé.

Le projet par défaut est stocké dans `projects/authored` et comprend les catalogues suivants :

| Fichier | Rôle |
| --- | --- |
| `world.json` | Cartes, zones, passages et données du monde |
| `encounters.json` | Terrains et configurations de rencontres |
| `mobs.json` | Créatures et paramètres de spawners |
| `content.json` | Contenu, règles, quêtes, économie, dialogues et configuration |
| `classes.json` | Modèles de classes et de compétences associés |

Ne pas éditer ces fichiers à la main pendant que le Builder les utilise. Le contrôleur détecte les changements externes sur disque et peut demander de recharger le projet avant d'enregistrer.

### Fermer l'application

Si le projet a été modifié depuis le dernier enregistrement, le contrôleur demande s'il faut enregistrer avant de fermer. Choisir **Annuler** dans cette boîte de dialogue laisse l'application ouverte. Si l'enregistrement échoue, les modifications ne doivent pas être considérées comme sauvegardées.

## 9. Exporter une copie du projet depuis le Builder de cartes

Dans le Builder de cartes intégré, **Enregistrer sous** ouvre un sélecteur de répertoire pour exporter une copie complète du projet dans un autre dossier.

- Choisir un dossier différent de celui du projet courant.
- L'export copie l'état du projet dans un projet de destination validé.
- Le projet courant reste ouvert ; l'export ne change pas son répertoire de travail.
- Pour poursuivre le travail sur le projet d'origine, utiliser **Enregistrer** plutôt que l'export.

L'export n'est pas une publication du jeu et ne déploie pas le contenu sur un serveur distant.

## 10. Charger les modifications dans le jeu

L'Atelier édite les fichiers du projet ; il ne met pas à jour en direct une partie déjà en cours.

Après avoir enregistré :

1. Fermer ou quitter l'Atelier.
2. Redémarrer le serveur ou reconstruire le client correspondant au mode de jeu utilisé.
3. Tester le contenu dans une nouvelle session lorsque des modifications touchent les cartes, les apparitions, les quêtes ou la progression.

Le message d'enregistrement du contrôleur précise que le serveur doit être redémarré pour appliquer les changements. Les sessions existantes peuvent conserver des états déjà sauvegardés ; une nouvelle session permet de vérifier le contenu initial sans ces états antérieurs.

## 11. Éditeur de cartes autonome

Pour modifier uniquement les cartes sans ouvrir tous les catalogues du projet, l'éditeur de cartes peut être lancé séparément :

```powershell
python -m jeuxRPG.multiplayer.map_editor
```

Après installation, la commande `jeux-rpg-map-editor` est également disponible.

Ce mode autonome ouvre les données de carte et dispose de son propre flux d'ouverture et d'enregistrement JSON. Pour le travail complet sur le contenu RPG (quêtes, PNJ, classes, économie, interface, sprites et audio), utiliser l'Atelier principal.

## 12. Problèmes courants

| Problème | Cause probable et vérification |
| --- | --- |
| La fenêtre ne s'ouvre pas | Tkinter/Tcl-Tk absent de l'installation Python ; vérifier l'installation Python et le module Tkinter. |
| Le projet ne s'ouvre pas | Fichier JSON invalide, catalogue incomplet ou référence incohérente ; lire le message d'erreur et vérifier les fichiers du dossier de projet. |
| L'enregistrement est refusé | Le diagnostic ou la validation a détecté une incohérence ; corriger le contenu avant de réessayer. |
| Le jeu n'affiche pas les changements | Le serveur ou le client n'a pas été redémarré/reconstruit, ou la session existante conserve un état antérieur. |
| Un renommage ou une suppression est refusé | D'autres données utilisent encore l'identifiant ; examiner les références et corriger les liens avant de recommencer. |
| Le projet a changé sur disque | Un autre processus a modifié les catalogues après leur ouverture ; fermer les autres éditeurs puis recharger le projet avant de sauvegarder. |

## Références complémentaires

- [Guide détaillé du Builder de cartes](BUILDER_GUIDE.md)
- [Onglet Interface](INTERFACE_BUILDER.md)
- [Sprite Maker](SPRITES.md)
- [Audio](AUDIO_8BIT.md)
- [Architecture du projet](ARCHITECTURE.md)
