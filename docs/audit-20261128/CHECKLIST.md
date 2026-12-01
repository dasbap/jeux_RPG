# Checklist issue de l’audit du 28 novembre 2026

Cette checklist conserve l’état initial. L’avancement du journal et la nouvelle
lecture des écarts sont dans le [recheck](RECHECK_NORMALISATION.md).

Audit réalisé sur `b361244`. Aucun élément ci-dessous n’est présenté comme
corrigé. Les cases cochées concernent uniquement les contrôles déjà exécutés.
Les identifiants renvoient au [rapport](RAPPORT.md).

## Inventaire et preuves terminés

- [x] Lire architecture, skills locaux et règles confirmées.
- [x] Contrôler les catalogues Builder/export et les références d’entités/objets/quêtes.
- [x] Examiner accessibilité des 80 cartes et itinéraires.
- [x] Exécuter la suite Python complète et relancer son échec isolément.
- [x] Exécuter les suites JavaScript autonomes et les tests directs Electron.
- [x] Contrôler les neuf menus dans le navigateur, en bureau et format mobile.
- [x] Vérifier le transfert en ligne vers solo avec le Worker réel.
- [x] Vérifier économie et auberges dans Pyodide.
- [x] Produire l’inventaire visuel des 58 espèces et les 47 effets audio.
- [x] Auditer syntaxe, budgets qualité et dépendances installées.
- [x] Classer les 93 règles confirmées et recenser les ressources manquantes.

## Défauts techniques à corriger

| État | ID / gravité | Action | Critère et contrôle de réussite |
| --- | --- | --- | --- |
| [ ] | R01 — majeur | Accepter l’export en ligne vers solo dans la politique de téléchargement Electron. | Test rouge sur le callback réel puis vert ; les deux noms autorisés passent ; origine, contenu, taille et autres noms invalides restent refusés. Rejouer tests desktop et transfert navigateur. |
| [ ] | R02 — majeur | Corriger l’espacement des repères après les scripts de régénération. | Test `test_authoring_is_repeatable_and_does_not_change_outdoor_gameplay` vert ; pas de paire sous le seuil ; deux générations identiques ; extérieur inchangé et audit des liens vert. |
| [ ] | R03 — mineur | Déterminer le libellé Retour à partir d’un combat réellement actif. | Ville paisible → retour à l’exploration ; combat actif → retour au combat ; vérifier le navigateur. |
| [ ] | SEC01 — modéré | Examiner le chemin d’exposition puis mettre à jour la dépendance OpenTelemetry affectée. | Réévaluation de l’avis après installation contrôlée ; tests FastAPI/sécurité verts ; aucune affirmation sur la production sans preuve de ses versions. |

## Normalisation — ordre de travail proposé

Cet ordre commence par les menus, les dialogues puis le sac. Les dépendances
communes, notamment Builder et persistance, doivent être prises en compte avant
de finaliser un écran. Chaque ligne peut nécessiter plusieurs petites corrections.

| État | ID | Action | Critère d’acceptation et validation adaptée |
| --- | --- | --- | --- |
| [ ] | N01 | Concevoir et appliquer le journal à deux pages, marque-pages, navigation et Guide. | Neuf rubriques et Guide atteignables ; retour en haut à gauche avec historique ; pages lisibles en bureau/mobile ; navigation clavier ; aucune erreur de page ni débordement. |
| [ ] | N02 | Séparer cartes, mairie et entrepôt ; filtrer les informations par renseignements obtenus. | Hors du guichet approprié, ni vue client ni réponse serveur ne révèlent réserves ou gestion municipale. Les cartes gardent les lieux et informations régionales connus, relais et liens lisibles. |
| [ ] | N07 | Restreindre les compétences futures aux cinq prochains niveaux et compléter Personnage. | Au niveau 1, une compétence niveau 5 apparaît, niveaux 10/20 restent masqués. Tester les frontières +5/+6 ; nom, stats, XP et description de classe lisibles ; réputation personnelle distincte de la guilde. Métiers restent un ajout futur. |
| [ ] | N08 | Rendre les connaissances du bestiaire progressives. | Une capacité non observée reste inconnue ; éliminations d’une espèce sans effet sur une autre ; achats de renseignements sans hausse du niveau de connaissance ; sauvegarde/reprise ; 2D/3D préservés. |
| [ ] | N10 | Ajouter carnet de PNJ, historique et confiance estimée, aventuriers connus et partage consenti. | Aucun PNJ ou aventurier inconnu révélé ; regroupement des PNJ ordinaires par rôle/localité ; dernière position connue ; extras d’un joueur visibles uniquement avec accord des deux parties. |
| [ ] | N11 | Compléter Options et les réglages natifs. | Suppression avec nom exact + case, annulation sans mutation, définitive une fois validée ; favoris ; modes fenêtre ; FPS 30/60/120/240, valeur numérique et illimité, sans modifier vitesse, combat ou horloge. Un build éventuel restera une demande distincte. |
| [ ] | N12 | Revoir le journal de quêtes comme notes et objectifs du personnage. | Informations utiles, indices et promesses conservés ; état et récompenses restent corrects ; un engagement se prend dans un choix de dialogue RP, sans popup technique. |
| [ ] | N13 | Attribuer l’XP des succès. | Déblocage → un seul gain ; relire/recharger ne paie pas à nouveau ; compteur par espèce conservé. Définir les montants avant la correction. |
| [ ] | N05 | Réécrire les trois formulations de Mira/Oriel et relire les dialogues en contexte. | Les directions correspondent aux lieux réels ; aucune référence au découpage en cartes ; permissions formulées dans l’univers ; longues conversations précédées d’un accord de disponibilité ; vérifier également les générateurs de textes. |
| [ ] | N06 | Structurer rôle/social/persona et mémoire des PNJ importants. | Données Builder validées, rôle et savoir respectés ; service rendu personnel mémorisé ; secret et demande sensibles conditionnés à la confiance ; aucune amitié chiffrée inventée. |
| [ ] | N03 | Ajouter capacité du sac, piles, catégories, améliorations et poids. | Capacité commune entre rubriques ; piles propres à chaque objet ; objets de quête/carnets hors capacité ; limites appliquées côté moteur ; ralentissement puis immobilité au seuil retenu ; sauvegarde. |
| [ ] | N14 | Séparer découverte/possession, autoriser vente d’équipement, compléter forge/comparaison. | Voir un objet ne permet pas de l’équiper ; doublon sur soi interdit ; banque seule → avertissement avant recraft ; vente de casque et pièce portée gérée explicitement ; aucune fusion ; comparaison des deux pièces au survol. |
| [ ] | N04 | Implémenter banques et autorisations de paiement. | Objets attachés à la branche de dépôt ; transport tarifé explicite ; monnaie retirable à toute branche ; consultation gratuite ; paiement unique validé dans un dialogue et non rejouable ; poids des pièces inclus. |
| [ ] | N15 | Ajouter faits RP et exceptions au Builder, documentation dérivée et contrôles contextuels. | Faits modifiables dans le Builder ; exceptions ciblées et justifiées ; doc générée automatiquement lors d’un futur build demandé ; contrôle des changements Git puis mots/contexte ; aucun second catalogue manuel. |
| [ ] | N16 | Compléter les bases d’économie qualitative et services. | PNJ pauvre sans budget ; récompenses adaptées ; budgets marchands finis ; provenance/stockage cohérents ; troc interdit pour chambre/transport ; tiers payeur et dette de travail selon métier ; prix et richesse locaux évolutifs. Chiffrage mondial différé. |
| [ ] | N09 | Formaliser religions, magie et secours des PNJ. | Prière/allégeance/capacité de foi et capacités par Église ; au plus deux résurrections par prêtre et jour ; priorité importante et proches payeurs ; coutumes et rôles cohérents ; fuite, appel, abri ; seuls combattants interviennent. |

## Boucle de vérification lors d’une demande de correction

- [ ] Pour chaque défaut logique choisi : preuve de régression avant correction,
  modification limitée, tests pertinents verts. Pour un texte ou un visuel :
  contrôle de contenu/rendu adapté, sans test recopiant la modification.
- [ ] Mettre à jour le statut de la ligne, ses preuves et les règles concernées.
- [ ] Relire les dépendances affectées : données Builder, export, moteur partagé,
  Worker solo, client et politique Electron selon le cas.
- [ ] Refaire l’inventaire du périmètre après les corrections ; rouvrir les
  écarts résiduels ou nouvellement révélés.
- [ ] Relancer la suite large lorsque l’ensemble cohérent est prêt ; indiquer
  explicitement tout échec et toute exclusion restante.

La demande actuelle porte sur l’audit. Cette checklist ne lance aucune
correction, remise à zéro, reconstruction ou publication.
