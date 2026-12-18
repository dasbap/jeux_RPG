# Nouvelle passe de normalisation RPG — PR 111

> **Document de suivi historique.** Les synthèses et preuves de ce fichier sont datées et rattachées aux commits indiqués dans chaque section. Elles ne décrivent pas automatiquement le HEAD actuel. Pour le statut documentaire et les branches au 4 décembre 2026, consulter [l'état documentaire](ETAT_DOCUMENTATION.md). Avant de cocher un critère, rejouer sa preuve sur le SHA courant.

Audit A111 point par point sur `9ea6027`. Les contrôles métier, l’activation de certaines configurations et les vérifications manuelles encore ouvertes figurent dans la synthèse. La base du premier audit était `f20136b`.

Le référentiel métier de l’archive du 1er décembre, les documents d’architecture et les rapports d’audit servent à interpréter les critères. Les constats ci-dessous sont des instantanés historiques, chacun limité à son commit et à son périmètre de test.

## Synthèse opérationnelle — 3 décembre 2026

Les six workflows du commit `9ea6027` ont réussi, y compris les jobs Python 3.11 à 3.13, le navigateur, D1 et le Builder. Les contrôles ci-dessous distinguent la présence de la modification de la portée de son test. [Vérifications de la PR](https://github.com/dasbap/jeux_RPG/pull/111/checks) · [Moteur et navigateur](https://github.com/dasbap/jeux_RPG/actions/runs/47209979312).

| ID | Modification et preuve | Conclusion du contrôle |
| --- | --- | --- |
| A111-01 | `inns.py` et les tests auberge vérifient le paiement, les conditions d’accès et la récupération gratuite durant le séjour. | Validé sur les conditions et le taux de récupération de la recette. |
| A111-02 | `verify_inns.py` lance le parcours navigateur avec l’entrée, les commandes visibles pendant le séjour et la reprise après rechargement. | Validé sur le parcours automatisé de l’auberge. |
| A111-03 | `test_accounts_social.py` vérifie le masquage de l’occupant pour un autre joueur et sa réapparition après sortie ou expiration. | Présence serveur validée. Rendu simultané dans deux navigateurs à vérifier. |
| A111-04 | `free_movement.py`, `test_carrying_movement.py` et `verify_motion_client.cjs` couvrent allure, fatigue, charge et effort réel simulé. | Prédiction et consommation couvertes. Ressenti et latence réseau à mesurer. |
| A111-05 | `coaches.py`, `test_coaches.py` et le parcours navigateur couvrent tarif, confirmation, départ et reprise. | Validé sur le tarif et la prise de la diligence. |
| A111-06 | `npc_wealth.py`, `merchant_supply.py`, `locality_economy.py` et `map_editor.py` portent les mécanismes. Le contrôle de publication rejette les références et montants de financement incohérents. | Édition et validation disponibles. Activation, provenance et contrats entre joueurs restent ouverts. |
| A111-07 | `npc_notes.py` conserve le savoir personnel. `faction_relations.py`, `world_news.py`, `test_npc_notebook.py` et les tests du monde couvrent relations dirigées et délai de propagation. | Activation, savoir propre des PNJ, réactions à la confiance et nouveaux canaux restent ouverts. |
| A111-08 | `religion.py` et les suites `test_religion*_lot05b.py` couvrent prière, appartenance et service. | Résurrection et fonctions spécifiques restent conditionnées aux décisions D16/D19/D20. |
| A111-09 | `test_dialogue_normalisation_lot02.py` couvre les corrections ciblées des dialogues et la préservation des données de quête. | Relecture RP exhaustive et attribution au cas par cas restent ouvertes. |
| A111-10 | La recette `verify_http_ui.py` avec `RPG_VERIFY_HUD_LAYOUT=1` vérifie la géométrie du HUD dans le navigateur. | Alignement automatisé validé. Focus clavier et cas manuels restent à vérifier. |
| A111-11 | Les tests de présence et d’auberge vérifient expiration et interruption. Le parcours de reprise navigateur contrôle le rechargement. | Scénarios couverts. Comparaison exhaustive des horloges solo et en ligne ouverte. |
| A111-12 | `journal.css`, `verify_journal.cjs` et le parcours navigateur vérifient la palette, le journal et ses onze onglets. | Contraste des états interactifs et revue visuelle complète ouverts. |
| A111-13 | `verify_atlas.cjs` et les parcours Atlas et Journal vérifient les limites du dessin, les libellés et la navigation. | Débordement connu couvert. Contrôle visuel des cas extrêmes ouvert. |
| A111-14 | Le parcours Journal vend le casque puis contrôle que sa recette découverte reste accessible. | Validé sur le scénario de la dernière pièce vendue. |
| A111-15 | `verify_motion_client.cjs` vérifie que les acquittements compacts appliquent la vision et que les réponses anciennes ne font pas reculer le joueur. | Ordre des mises à jour couvert. Latence réelle du brouillard ouverte. |
| A111-16 | Les recettes caméra et les tests de fatigue couvrent la conservation du zoom et le délai serveur lors du basculement d’allure. | Comportement couvert. Ressenti en réseau à vérifier. |
| A111-17 | Le workflow lint exécute Ruff check et format sur l’arbre. | Validé. |
| A111-18 | Le catalogue 3D dérivé est distribué au moteur solo. Tests d’archive, vérifications Pyodide et portable Windows réussis. | Validé sur les paquets testés. |
| A111-19 | Le job Python 3.12 exécute couverture de branches et budget qualité avec deux workers. | Validé sur `9ea6027`. |
| A111-20 | `test_sprites.py` vérifie le parcours du Sprite Maker, l’enregistrement et l’annulation globale. Le job Builder Windows l’exécute. | Validé sur le parcours Builder automatisé. |

**Avancement A111.** Huit critères sont validés dans leur périmètre et douze gardent un contrôle ou une décision ouverte. Les preuves automatisées des douze critères partiels restent acquises.

### Ajouts récents

- [x] Édition Builder des relations dirigées et des politiques de production, vérifiée par `test_map_assets.py`.
- [x] Validation des accords de financement à la publication, avec refus des références inconnues, des montants incohérents et de l’autofinancement. Régression dans `test_authored_economy.py`.
- [x] Migration du monde partagé solo avec ajout de localités, testée en démarrant un nouveau personnage depuis une base ancienne, puis en reprenant le personnage précédent.
- [x] Effacement du solo saisi par confirmation explicite, avec purge des copies de restauration et remplacement de la base active. Tests de transport et de stockage natif verts sur `9ea6027`. Le parcours de menu vérifie aussi le refus d’une confirmation incorrecte et la conservation de la session en ligne.

- [x] Limite de 50 éliminations créditées par espèce et personnage : implémentation et suite Python verte.
- [x] Biographie et bestiaire : implémentation et suite journal navigateur verte.
- [ ] Relecture visuelle des onze rubriques, textes biographiques dédiés et classification de classe explicite.
- [x] Sauvegarde native : build et contrôle automatisé du portable hors réseau et de sa sauvegarde verts.
- [ ] Migration d'une véritable ancienne sauvegarde Windows, sur copie de test uniquement.

### Backlog restant (ne pas confondre avec les anciens échecs CI)

- [ ] Social : confiance sans barème inventé, réactions négatives et personnalité, partage consenti et témoins, transmission des actes individuels, autres messagers, activation des relations de factions, évolution diplomatique selon règles confirmées.
- [ ] Économie : activation des budgets et politiques locales, provenance et producteurs, financement interactif entre joueurs, financement bancaire des pièces, réserve/financement des récompenses et quêtes historiques, couverture solo sans monde vivant ; conserver les décisions D08 différées.
- [ ] Religions : résurrection et fonctions spécifiques selon RL06–RL08 et décisions D16/D19/D20 ; ne pas inventer les coûts.
- [ ] Reprise du référentiel fourni le 1er décembre : N10/N06 (carnet social et dernière localisation), N17 (découverte et renseignements), N11 (options et suppression confirmée), N15 (faits/exceptions Builder et documentation dérivée), N16/N09 (économie et religions), R02/R03/SEC01 et recheck des 93 règles historiques. Aucun état de conformité globale déduit de la CI.
- [ ] Contrôles visuels, réseau réel et sauvegarde native sur copie ; audit final avant fusion.

Le référentiel `agents-skills/rpg-normalisation/SKILL.md` a été consulté depuis l'archive utilisateur du 1er décembre ; il distingue conventions métier, preuves et état documentaire historique. Sa disponibilité dans la branche n'est pas établie par cette consultation. Aucun budget mondial, seuil de confiance ou règle d'amitié ajouté par ce recheck.

## Checklist de travail (historique de la passe)

- [ ] Lire l’architecture et tous les skills techniques concernés : partiel, référentiel principal absent.
- [ ] Inventorier menus, dialogues et inventaire : premier relevé effectué, parcours exhaustifs et captures à compléter.
- [ ] Examiner cohérence RP, Builder, exceptions, transactions, banques et contrôles : partiel.
- [x] Classer les écarts identifiés ci-dessous et les ressources nécessaires à leur vérification.
- [x] Définir les critères de réussite des écarts identifiés ci-dessous.
- [ ] Écrire les régressions avant toutes les corrections de logique : non démontré pour les commits antérieurs ; tests complémentaires ajoutés pour auberge et déplacement.
- [ ] Corriger et vérifier chaque écart individuellement : partiel.
- [x] Réexaminer le périmètre et distinguer preuves, corrections non validées et points ouverts dans ce document.

## Inventaire actuel et preuves

| Domaine | État observé dans le code | Preuve / contrôle restant |
| --- | --- | --- |
| Menus | Journal, commerce séparé, options, favoris, raccourcis et menu de récupération présents | app_world.js, journal_ui.js, app_bootstrap.js ; vérifier géométrie mobile, focus, Social, Carte et Guide |
| Dialogues | Moteur narratif, conditions et corrections ciblées présents | narrative.py, test_dialogue_normalisation_lot02.py ; relire toutes les répliques et les auteurs |
| Inventaire | Piles, charge, emplacements, ressources, équipement connu/possédé | carrying.py, app_world.js ; rejouer les parcours marchands et équipements |
| Banque | Dépôts, retraits, transferts, autorisation limitée d'achat | banks.py, test_inventory_bank_normalisation_lot03.py ; confirmer absence de double débit |
| Personnage | Compétences futures limitées au niveau courant +5 | tutorial.py, upcoming_skills |
| Monde | Consultations administratives et entrepôts localisés | living_world_service.py ; contrôler projection hors accès |
| Builder | Les deux content.json ont le même SHA Git : 9aefd6c5a456b86583b1f2b0ca478277e4c5676d | job Builder réussi ; audit complet des catalogues et exceptions restant |
| Fatigue | Repos en auberge progressif, vitesse de trajet pondérée, raccourcis | fatigue.py, inns.py, scene_3d.js ; tests spécifiques et présence réseau à contrôler |
| Religions | Catalogues, prière, affiliation, service et capacité | religion.py ; contenu, coefficients différés et résurrection non terminés |

## Écarts ouverts et critères

| ID | Gravité | Écart / critère de réussite |
| --- | --- | --- |
| A111-01 | Majeur | Validé : règles activées explicitement dans test_free_rest_is_available_only_during_a_paid_or_discounted_stay, récupération de 50 % après 60 secondes réelles, paiement et sortie contrôlés. CI Python 3.11–3.13 verte sur bdf6ff0. |
| A111-02 | Majeur | Scénario navigateur historique attend un panneau visible durant le séjour. Vérifier bouton de sortie, panneau masqué, reprise après reload et retour à l'état idle. |
| A111-03 | Majeur | Disparition réseau hors groupe à vérifier : scene_3d.js affiche les entrées presenceState.nearby sans filtre auberge. Vérifier deux sessions distinctes, absence de silhouette, présence à la sortie et expiration. |
| A111-04 | Majeur | Prédiction par clic : régression dédiée aux facteurs fatigue, course et surcharge ; vérifier aussi la consommation sur trajet réel. |
| A111-05 | Majeur | Diligences sans paiement dans coaches.depart. Définir tarif et consentement avant débit ; pas de valeur inventée. |
| A111-06 | Majeur | Budgets marchands, richesse des PNJ, tiers payeurs et économie locale : reprendre W01–W13 et décisions D08. |
| A111-07 | Majeur | Mémoire sociale, confiance, reconnaissance et circulation des nouvelles : reprendre P27–P30. |
| A111-08 | Majeur | Résurrection des PNJ et fonctions religieuses spécifiques : RL06–RL08, décisions D16/D19/D20 ; ne pas inventer les coûts. |
| A111-09 | Mineur | Dialogues et quêtes : formulations RP et cohérence des auteurs, sans changement des effets métier. |
| A111-10 | Mineur | Alignement des trois commandes HUD corrigé (marge globale details supprimée, coordonnées communes, largeur du menu bornée). Test de géométrie ajouté ; CI, clavier et absence de chevauchement à confirmer. |
| A111-11 | Majeur | Expiration, interruption et récupération en auberge après sauvegarde/reconnexion ; contrôler durée de location et absence de saut temporel, en solo et en ligne. |

| A111-12 | Majeur | Normalisation des couleurs du journal : éliminer les fonds bleus inadaptés et les textes illisibles, harmoniser toutes les rubriques avec le thème du livre et contrôler les contrastes sur ordinateur et mobile. |
| A111-13 | Majeur | Carte mondiale : le libellé Forêt des Éveillés déborde du viewBox dans verify_journal_browser.cjs. Correction candidate : bornes tenant compte des libellés centrés, multilignes et des cercles, avec marge ; test unitaire ajouté et assertion navigateur conservée. Validation CI requise. |

### A111-12 — Critères de réussite visuels du journal

- [x] Inventorier les couleurs héritées du HUD et des anciens menus, notamment les fonds bleus des cartes, panneaux, tableaux et contrôles.
- [x] Définir une palette commune au journal : parchemin, brun, encre sombre et accents dorés discrets ; adapter les surfaces et le texte à chaque contexte.
- [x] Centraliser les couleurs dans des variables CSS propres au journal, sans changer involontairement le HUD, la carte ou les dialogues externes.
- [ ] Harmoniser les dix rubriques, les titres, textes secondaires, bordures, boutons, filtres, champs, listes, infobulles et états sélectionnés, survolés, désactivés et de focus.
- [ ] Conserver les couleurs sémantiques nécessaires (rareté, PV, mana, aura, foi, endurance, erreurs et succès), avec des libellés lisibles et sans dépendre uniquement de la couleur.
- [ ] Viser un contraste WCAG AA de 4,5:1 pour le texte courant, 3:1 pour le grand texte et les composants concernés ; contrôler le fond de parchemin réel, y compris les textures et transparences.
- [ ] Vérifier toutes les rubriques et leurs sous-panneaux avec captures navigateur sur ordinateur et mobile paysage, ainsi que les états interactifs. Ajouter des régressions de contraste et de styles lorsque possible.

Correction candidate : palette chaude centralisée dans journal.css, surcharge des fonds hérités de style.css (Personnage, Social, Options, Quêtes, tableaux et équipements), conservation des couleurs d'énergie, carte transparente et signets non bleus. Régressions de palette et de styles calculés ajoutées ; captures et résultats CI restent à valider avant clôture. Les teintes sont un choix de conception à confirmer visuellement.

Les écarts A111-01, A111-02 et A111-04 reçoivent des régressions complémentaires dans ce commit ; ils ne sont pas fermés avant résultats. A111-03 est un risque établi par lecture du rendu, pas une reproduction réseau. Les autres points nécessitent les parcours ou décisions cités. Ressources : fixtures temporaires Python, Chromium/Playwright, Pyodide, tests de présence à deux sessions et catalogues Builder existants.

## Preuves CI sur f20136b

- Lint et syntaxe : réussi.
- Installation et lancement : réussi.
- Performance : réussi.
- Vercel preview et parcours navigateur : réussi.
- Builder et D1 worker : réussis dans le workflow moteur.
- Python 3.13 : 2537 réussis, 1 échec, 21 ignorés ; [journal](https://github.com/dasbap/jeux_RPG/actions/runs/46728471672/job/142933128425). Python 3.11 et 3.12 annulés par la matrice.
- UI complète et client Windows : non terminés au dernier relevé.
- Les nouveaux tests ne sont pas encore validés. Aucun clone, build manuel, modification de sauvegarde réelle ni fusion.

## Références de suivi

- [Menus](audit-20261201/01-MENUS.md)
- [Dialogues](audit-20261201/02-DIALOGUES.md)
- [Inventaire](audit-20261201/03-INVENTAIRE.md)
- [Monde et économie](audit-20261201/04-MONDE-ECONOMIE.md)
- [Fatigue](audit-20261201/05A-ENERGIES-FATIGUE.md)
- [Complément fatigue](audit-20261201/05A-COMPLEMENT.md)
- [Religions](audit-20261201/05B-RELIGIONS.md)

Ne pas inventer les paramètres chiffrés différés. Ne pas modifier les sauvegardes réelles ni les services en ligne. Aucun build manuel sans demande explicite.

## Revue Copilot — auberges

Les quatre remarques sont prises en compte : interruption du séjour avec checkpoint unique (sortie et expiration), exclusion des occupants de la présence spatiale serveur, masquage du marqueur allié dans l’atlas. Tests de restauration du snapshot et de présence entre deux sessions ajoutés. A111-03 et A111-11 restent ouverts jusqu’à validation CI. Les commentaires de revue ne sont pas clôturés avant cette validation.

## Régression vente d’équipement

A111-14 : le parcours navigateur échoue après la vente du casque car une recette à découverte peut disparaître du catalogue quand la dernière pièce est vendue. La vente conserve désormais la connaissance de la recette, sans conserver la possession. Test serveur et assertions navigateur renforcés ; validation CI requise.

## Vercel Web Analytics

Intégration native du script de mesure d’audience sur les hôtes HTTPS publics jeux-rpg.vercel.app et mmo.dasbap.fr. Initialisation après restauration du mode, sans React, sans dépendance npm et sans modification CSP. Aucun chargement initial en solo, en local ou sur les previews. Une visite déjà enregistrée en ligne ne peut pas être annulée en passant en solo. Activation du service dans le tableau de bord Vercel et vérification de la route de collecte après déploiement nécessaires.

## Synchronisation du brouillard de guerre

A111-15 : découverte recalculée après les déplacements acceptés, état de vision ajouté aux acquittements compacts, conservation de la vision la plus récente face aux snapshots retardés (sans modifier les positions ni les règles de validation). Test client ajouté ; mesure de latence et validation CI à réaliser.

## Zoom et allure en déplacement

A111-16 : conserver le span de caméra en mémoire entre les zones, recentrer à l’arrivée ; autoriser marche/course pendant le déplacement avec un délai serveur de 1 seconde réelle entre les basculements. Conserver la route et les entrées directionnelles, comptabiliser le déplacement antérieur à l’ancienne allure. Tests ajoutés ; validation CI et ressenti navigateur requis.

## Recontrôle CI du 2 décembre — 5885f84

- [x] Identifier les quatre jobs rouges : Ruff (6 fichiers), UI Pyodide (catalogue 3D absent), Vercel (solo après réussite du parcours en ligne), Windows (initialisation hors ligne).
- [x] Vérifier les résultats positifs du commit : Python 3.13, Builder, D1, installation, performance, compilation Windows et parcours Vercel en ligne.
- [x] A111-17 : appliquer les corrections de formatage Ruff indiquées par le journal CI.
- [x] A111-18 : fournir au moteur solo un catalogue compact dérivé du pack 3D réel, exclu auparavant de l'archive Python ; les géométries restent dans le pack graphique. Ne pas désactiver la validation des modèles inconnus.
- [ ] Confirmer Ruff, UI WebAssembly, Vercel solo et Windows hors ligne sur le nouveau commit ; la cause commune des deux derniers est probable mais non confirmée.
- [ ] Confirmer Python 3.11 et 3.12 et les régressions A111-01 à A111-16 sur le nouveau commit ; ne pas fermer les contrôles visuels, réseau ou métier non démontrés.

Journaux : [Ruff](https://github.com/dasbap/jeux_RPG/actions/runs/46858767292), [moteur](https://github.com/dasbap/jeux_RPG/actions/runs/46858767147), [Vercel](https://github.com/dasbap/jeux_RPG/actions/runs/46858767396), [Windows](https://github.com/dasbap/jeux_RPG/actions/runs/46858767280). Aucun test désactivé ni fusion.

Le catalogue solo est un fichier JSON dédié, généré à partir du pack réel lors de la création de l'archive. Le test d'archive compare son contenu au catalogue source et vérifie la présence de house_medieval ; le format de l'archive reste limité à Python, JSON et SQL.

## Recontrôle CI sur 54a754a

- [x] A111-17 : Ruff validé.
- [x] A111-18 : UI WebAssembly, Vercel Preview et Windows hors ligne validés par les workflows.
- [x] Python 3.11 et 3.13, Builder, D1, installation et performance validés.
- [x] A111-19 : Python 3.12 avec couverture : plusieurs workers xdist se terminent anormalement. Journal complet indisponible pendant le job ; saturation de ressources possible, non démontrée. Limiter la concurrence à deux workers, interdire les redémarrages automatiques pour conserver le premier échec, afficher les durées des tests et donner une marge au job. Conserver tous les tests, la couverture de branches et les seuils qualité. Vérifier le résultat avant clôture.

[Workflow moteur](https://github.com/dasbap/jeux_RPG/actions/runs/46860489460). Les validations métier et visuelles non démontrées restent ouvertes.

## A111-20 — Régression Tk du Sprite Maker sous Windows

- [x] Identifier le test obsolète : le Notebook est désormais imbriqué dans Workspace, et non directement sous la fenêtre racine.
- [x] Adapter le test à la navigation réelle du Controller : vérifier la page Sprites, son entrée latérale et sa sélection ; conserver les assertions globales d'annulation et de rétablissement.
- [x] Ajouter test/assets/test_sprites.py au job Builder Windows afin de couvrir le parcours Tk ignoré sur Ubuntu sans affichage.
- [x] Confirmer le résultat du job Windows (46864905436) et du test local (confirmation utilisateur).

## Reprise fonctionnelle — A111-01 et A111-02

- [x] CI complète verte sur bdf6ff0 : [moteur](https://github.com/dasbap/jeux_RPG/actions/runs/46864905436), [Ruff](https://github.com/dasbap/jeux_RPG/actions/runs/46864905504), [Vercel](https://github.com/dasbap/jeux_RPG/actions/runs/46864905199), [Windows](https://github.com/dasbap/jeux_RPG/actions/runs/46864905238).
- [x] A111-01 : vérifier la régression Python existante, exécutée dans la matrice verte.
- [x] A111-02 : inventorier le scénario navigateur existant ; il n'était pas appelé par le workflow UI. Ajouter son exécution réelle sur SQLite temporaire et conserver les captures desktop/mobile dans les artefacts.
- [x] Renforcer les assertions : panneau masqué après rechargement et bouton de sortie masqué après retour à idle.
- [x] A111-02 : parcours navigateur validé dans le job UI du commit da2c036 (étape 53). Aucun tarif ni règle métier modifiés.

## A111-03 — Présence intersession en auberge

- [x] CI complète verte sur da2c036 : [moteur et UI](https://github.com/dasbap/jeux_RPG/actions/runs/46869293411).
- [x] Recontrôler les quatre remarques Copilot : checkpoint unique dans fatigue.interrupt, appelé par la sortie et l'expiration ; accounts.world_presence exclut les occupants, quelle que soit leur relation sociale. Les deux régressions existantes passent dans la matrice précédente.
- [x] Étendre la régression de présence aux joueurs alliés et non alliés, et contrôler l'absence de voisins pour l'occupant.
- [x] Ajouter un scénario à deux sessions avec interruption manuelle ou expiration par fatigue.tick, checkpoint unique, suppression du drapeau in_inn, réapparition et cache vidé.
- [x] Nouveaux tests validés dans la CI sur 24077e3 ; ils utilisent une fixture d'occupation plutôt qu'un achat réel (le parcours achat/rechargement est couvert par A111-02). Vérification visuelle simultanée dans deux navigateurs encore à réaliser si nécessaire.

A111-11 : sortie et expiration après restauration de snapshot déjà couvertes par test_inn_exit_survives_runtime_snapshot_restore ; autres contrôles temporels à conserver ouverts. Aucun changement de logique métier dans ce patch.

## A111-04 — Cohérence du déplacement et consommation réelle

- [x] CI complète verte sur 24077e3 : [moteur et UI](https://github.com/dasbap/jeux_RPG/actions/runs/46887135316). A111-03 validé sur son périmètre automatisé.
- [x] Vérifier les facteurs multiplicatifs dans free_movement.py, motion_client.js et RouteTrack (scene_3d.js). Les corrections historiques sont présentes.
- [x] Ajouter les combinaisons marche/course, fatigue, charge et surcharge sur une route réelle côté serveur, avec vérification de la consommation proportionnelle à la distance parcourue.
- [x] Ajouter les combinaisons de facteurs au rendu par clic et aux entrées directionnelles, avec ralentissement temporaire de combat pour la route.
- [ ] Valider les nouvelles régressions dans la CI ; aucune règle ni coefficient modifié. Les tests utilisent une charge simulée ; la vérification visuelle et la mesure de latence restent distinctes.

Prochain écart : A111-05, diligences. Ne pas inventer les tarifs ni débiter sans consentement.

## A111-05 — Frais de diligence

- [x] Ajouter fare_bronze au catalogue canonique des lignes et au Builder ; garder les deux content.json identiques. Les anciennes lignes sont migrées à 5 bronze.
- [x] Afficher prix, durée et monnaie portée, demander une confirmation distincte, refuser les devis obsolètes et les soldes insuffisants côté serveur.
- [x] Débiter une seule fois l’initiateur pour le groupe, sans débit des compagnons ni de la banque ; checkpoint durable au départ et conservation de l’arrivée existante.
- [x] Choix de tarifs initiaux, modifiables : Rosée–Brume et retour 20 bronze, Rosée–Éveillés et Rosée–Prairies 5, Rosée–Lisière 6, Brume–Tour 8. La dépense est un coût de service sans crédit marchand tant que le budget du prestataire n’existe pas. Pas de paiement rétroactif.
- [x] Tests de refus atomique, devis invalide, solde exact, paiement de groupe, répétition, sérialisation, modification Builder et confirmation UI ajoutés. Parcours navigateur réel raccordé à la CI.
- [x] CI complète verte sur 7dfefea, incluant parcours navigateur et paiement : https://github.com/dasbap/jeux_RPG/actions/runs/46905250754. A111-05 validé sur son périmètre automatisé.

### Recontrôle A111-05 sur 5f57af7

- Ruff check vert ; formatage du chemin Playwright corrigé selon le diff CI.
- UI : le test simulait tutorialCommand, écrasé par app_world.js ; simuler command, la couche de transport, pour conserver la vraie construction des paramètres.
- Vercel : parcours en ligne et WebSocket verts, délai de rechargement solo dépassé (30 s). Attendre DOMContentLoaded puis conserver les assertions de reprise existantes ; cause du délai non démontrée.
- Validation du nouveau commit requise ; aucun test supprimé.

## A111-06 — Première tranche : rachat par la caravane

- [x] Reprendre W01–W13 et D08 ; les barèmes des marchands fixes et des localités restent différés.
- [x] Utiliser le budget, le stock maximal historique de 30 par article et le prix de revente canonique existants pour permettre un rachat par la caravane. Aucun nouveau barème.
- [x] Réutiliser proximité, révision, transaction, reçus idempotents et checkpoint partagé du monde vivant ; ajouter le bouton de vente et la capacité de rachat sans exposer la trésorerie brute.
- [x] Ajouter une régression de conservation des biens et de la monnaie avec budget suffisant ou nul et répétition de commande.
- [ ] Valider CI, parcours visuel, marchands fixes, provenance des lots, richesse des PNJ et tiers payeurs. A111-06 reste partiel.

- Correction CI 3dc9f7b : préparation du budget de la caravane dans une transaction réelle ; formatage Ruff de living_world_service.py. Les 2576 autres tests Python 3.11 passent ; nouvelle validation requise.

## A111-06 — Deuxième tranche : marchands fixes configurables

- [x] Configuration facultative merchant_economy (gold, stock) validée dans les sites du Builder JSON.
- [x] Achat et rachat de matériaux conservatifs, refus de stock/budget insuffisant ; paiement bancaire existant crédité au marchand.
- [x] État partagé du royaume dans world_life, sauvegardé avec la commande, sans catalogue dupliqué. Tests unitaires de conservation et refus atomiques.
- [ ] CI, test intersession et reprise ; interface d'édition et projection des stocks, activation des marchands publiés, solo sans monde vivant, équipements, réapprovisionnement, tiers payeurs et barèmes D08 restent ouverts. Aucun budget initial inventé.

### Recontrôle des statuts CI

- Les workflows publiés sur 8cc7c06 sont réussis, notamment les tests moteur et le lint (https://github.com/dasbap/jeux_RPG/actions/runs/46926630006).
- Aucun workflow Actions enregistré sur 0bf5df89 au moment du contrôle ; seul Vercel Preview Comments a publié un check. Nouvelle tentative de déclenchement via ce commit de suivi, sans modification du moteur. La validation des marchands fixes reste ouverte.

### A111-06 — Troisième tranche : édition et affichage

- [x] Tous les jobs moteur, UI, Windows, installation, performance et Vercel verts sur 0f5dde2 ; lint seul rouge, appliquer exactement les deux corrections Ruff.
- [x] Champ JSON éditable dans le formulaire PNJ, validation avant remplacement du site ; projection du stock et de la capacité de rachat dans la boutique locale, sans exposer la trésorerie brute.
- [ ] Validation du nouveau patch, tests UI et Builder, barèmes initiaux, équipement, réapprovisionnement, tiers payeurs et solo sans monde vivant restent ouverts.

### Recontrôle CI 74df7d8

- Moteur Python 3.11–3.13, Builder, UI, D1, Windows, installation et performance réussis.
- Ruff : appliquer les deux diffs exacts de formatage dans map_editor.py et service.py.
- Vercel : timeout locator.waitFor avant la première confirmation d’aventure en ligne. Ajouter des diagnostics de phase et compteurs sans journaliser les identifiants ; conserver toutes les assertions et délais. Cause non établie, nouvelle exécution nécessaire.

### A111-06 — Quatrième tranche : rachat des équipements

- [x] Tous les checks de d3ea06c sont verts.
- [x] Les marchands configurés rachètent les pièces portées ou stockées au prix canonique, débitent leur trésorerie et conservent la pièce complète dans leur inventaire persistant. La recette reste connue du vendeur.
- [x] Projection locale de la possibilité de rachat, sans publier le solde brut ; tests de fonds suffisants/insuffisants, pièce portée/rangée et répétition.
- [ ] CI, revente des pièces par le marchand, réapprovisionnement, activation des budgets réels, tiers payeurs et barèmes D08 restent ouverts.

- Correction CI 8204995 : Ruff C901 (complexité 21/20) ; extraire le rachat d'équipement dans une fonction dédiée sans modifier les règles ni désactiver le lint. Nouvelle validation requise.

### A111-06 — Cinquième tranche : revente et séparation des responsabilités

- [x] Tous les checks de 79df1fb sont verts.
- [x] Séparer validation, lecture du compte, achat/vente de matériaux et achat/vente de pièces ; aucune modification des contraintes Ruff.
- [x] Proposer les pièces d’occasion par identité stable dérivée de leurs caractéristiques, au prix canonique de rachat existant (aucune marge inventée). Achat sur monnaie portée, refus d’offre obsolète, de doublon et de sac plein ; réception en réserve sans bonus automatique.
- [x] Régression aller-retour exact, devis périmé, stock épuisé et conservation monétaire.
- [ ] CI et parcours UI ; réapprovisionnement, marges éventuelles, financement bancaire des pièces, activation des budgets, solo et tiers payeurs restent ouverts.

- Recontrôle 8773b9f : lint, Vercel, Windows, Builder et D1 verts ; Python 3.13 : 2583 réussis, deux régressions bancaires KeyError id. Restaurer le passage explicite de la clé article aux fonctions achat/vente, sans exiger une clé redondante dans la définition tarifaire. Aucun test ni contrainte modifié ; nouvelle CI requise.

### A111-06 — Sixième tranche : réapprovisionnement local

- [x] Tous les checks de 5412809 sont verts.
- [x] Réapprovisionnement des comptes marchands déjà initialisés sur le calendrier économique existant, depuis les réserves de leur localité (ou localité de rattachement explicite). Le stock initial configuré sert de cible, pas de plafond de rachat. Prix de gros existant de la caravane : max(1, sell). Aucun nouveau chiffre ni événement.
- [x] Quantités limitées par fonds, besoin et réserve ; transfert intégral de monnaie et de biens ; aucun approvisionnement durant un raid, aucune destruction du surplus, aucun compte créé à la consultation.
- [x] Tests paramétrés de conservation, pénurie, surplus, raid et rattrapage après sérialisation.
- [ ] CI et activation des budgets réels, producteurs individuels et provenance, migration des règles de production, tiers payeurs et solo restent ouverts. La configuration des sites reste une dépendance du calendrier ; changement de configuration en cours de rattrapage non couvert.

### A111-06 — Septième tranche : richesse individuelle et récompenses

- [x] Tous les checks de b458cb0 sont verts.
- [x] Compte facultatif npc_wealth pour PNJ fixe, distinct des possessions ; validation dédiée, réutilisation du compte merchant_economy lorsqu’il existe (pas de deuxième portefeuille).
- [x] Les récompenses monétaires des quêtes narratives d’un PNJ configuré sont débitées de son compte partagé avant attribution ; si fonds insuffisants, la quête reste à rendre. Les possessions ne sont pas assimilées à des fonds. Les autres récompenses et PNJ non configurés restent inchangés.
- [x] Régressions budget suffisant et nul ; aucune modification des contraintes Ruff.
- [ ] CI, édition graphique du compte PNJ, financement alternatif et réservation des récompenses à l’acceptation, quêtes historiques hors narration, tiers payeurs, activation réelle des budgets et solo. Aucun nouveau barème ni récompense inventés dans le catalogue.

### A111-06 — Huitième tranche : financement tiers des quêtes

- [x] Tous les checks de 6c914ec sont verts.
- [x] Accord de financement explicite dans le Builder : reward_sponsorships associe un identifiant de quête à son montant exact en bronze. Si le donneur configuré manque de fonds, seul un financeur unique ayant autorisé ce montant et disposant de fonds peut payer ; aucun débit du donneur, aucun prélèvement sur un joueur. Accord utilisable une fois par bénéficiaire et quête, mémorisé dans le compte partagé.
- [x] Édition des comptes PNJ et des accords JSON dans le formulaire PNJ, validation isolée ; tests de financement, refus et répétition. Aucun changement de contraintes Ruff.
- [ ] CI, validation des références de quêtes entre catalogues, parcours réel de financement, affichage des accords, paiement tiers des services et accord interactif des joueurs. Pas de financement ajouté aux catalogues publiés. Le financement ne couvre pas les donneurs non configurés.

### A111-06 — Neuvième tranche : financement de diligence

- [x] Tous les checks de cfda769 sauf Ruff format sont verts ; corriger exactement la signature du test indiquée.
- [x] Accord de financement `coach:<id_ligne>` au montant intégral du tarif, distinct des récompenses ; vérification des fonds et consommation unique par bénéficiaire dans le royaume. Devis explicite à coût personnel nul, jamais de prélèvement personnel de secours en cas d’accord épuisé. Offre affichée uniquement lorsque le portefeuille personnel est insuffisant ; pas de nouveau tarif.
- [x] Projection du financement dans les relais proches et régression de confirmation explicite, sans modification de contraintes Ruff.
- [ ] CI, financement des auberges (remises historiques à préserver), crédit des prestataires, consentement interactif des joueurs, validation des références et activation des accords réels. Aucun nouveau financement publié dans les cartes.

### A111-06 — Dixième tranche : financement des auberges

- [x] Tous les checks de ba66ebe sont verts.
- [x] Accord `inn:<id_auberge>` au tarif nominal existant, choix explicite distinct du paiement personnel, sans modifier les remises historiques ni les durées, récupération et respawn. Débit du financeur une seule fois par bénéficiaire et auberge ; offre périmée refusée sans débit de secours.
- [x] Mutualiser le débit des financements de services, extraire le règlement de chambre, projeter uniquement la disponibilité dans l’interface et ajouter trois scénarios de tests. Contraintes Ruff inchangées.
- [ ] CI, crédit des prestataires (coûts toujours consommés comme précédemment), activation réelle des accords, consentement joueur à joueur, références catalogue et économie des localités.

### A111-06 — Onzième tranche : revenus des prestataires

- [x] Tous les checks de c1ae10a sauf Ruff format sont verts ; appliquer exactement le diff de test_inns.py.
- [x] Créditer le compte configuré de l’aubergiste ou du relais de départ du montant effectivement payé, y compris le financement tiers. Les remises, tarifs et comptes non configurés restent inchangés ; aucune création de fonds supplémentaire. Régressions sur remise et paiement normal ; le financement conserve également les fonds lorsque le prestataire est configuré.
- [ ] CI et activation des comptes des prestataires publiés ; tarifs et choix du prestataire réel à confirmer dans D08.

### A111-06 — Douzième tranche : production des localités

- [x] Politique facultative local_economy dans les cartes de localité : production par tick et liste des marchandises fabriquées. Les importations ne sont pas automatiquement produites. Les plafonds historiques limitent la génération sans détruire les surplus acquis. Les anciennes cartes gardent leurs coefficients.
- [x] Validation et fonctions de production isolées, deux régressions. Aucun barème D08 inventé, aucun catalogue publié modifié.
- [ ] CI, édition graphique des politiques, classification capitale, provenance des lots, barèmes D08 et activation effective. Les règles restent dépendantes de la configuration de carte lors du rattrapage. A111-06 reste partiel.

## A111-07 — Première tranche : reconnaissance individuelle

- [x] Mémoire persistante des rencontres volontaires et des services de quête terminés, par joueur et interlocuteur. Ne pas confondre observation, rencontre et confiance ; aucun seuil de confiance supplémentaire.
- [x] Projection du fait d’être reconnu lors d’une conversation locale, sans exposer la mémoire brute des autres joueurs ni les comptes PNJ ; aucun partage automatique de connaissances. Test de sérialisation, isolement et déduplication.
- [ ] CI, parcours de dialogue complet, réactions RP, mémoire intersession partagée des PNJ, factions et circulation des nouvelles (P27–P30). A111-07 reste partiel.

- CI b9afae2 : C901 interact (22/20), isoler le traitement des quêtes dans _quest_reply ; aucune contrainte modifiée. UI diligence : échec de visibilité de la marche synthétique après arrivée, alors que le départ, le paiement et la reprise ont réussi. Capturer le rendu et les deux visibilités dans le même tour navigateur pour éviter qu’un rafraîchissement réseau réel écrase la scène synthétique ; assertions de visibilité conservées. Hypothèse de concurrence à confirmer par la CI, aucune modification du moteur de voyage.

### A111-07 — Deuxième tranche : réactions individuelles

- [x] CI 782560d entièrement verte. Architecture et limites décrites dans PLAN_SOCIAL.md avant modification.
- [x] Salutations distinguant première rencontre, reconnaissance et service rendu, à partir de la mémoire individuelle ; pas de gain de confiance par répétition. Sauvegarde de la mémoire dans la signature de progression.
- [x] Régression de conversation avec deux personnages. CI et réactions négatives/personnalité détaillée restent ouvertes.

### A111-07 — Troisième tranche : diplomatie dirigée

- [x] Relations explicites facultatives `clearing.faction_relations` entre affiliations existantes, validation des valeurs, absence de relation indéterminée. Pas de relation déduite des espèces, pas d’hostilité automatique.
- [x] Projection locale limitée aux affiliations déjà rencontrées ; aucune liste globale révélée. Deux tests de direction et d’isolement.
- [ ] CI, édition graphique, dialogue RP sur les relations, activation des relations authored et évolution diplomatique dynamique. Aucun accord réel inventé.

### A111-07 — Quatrième tranche : circulation physique des nouvelles

- [x] Rapports publics de raid transportés par la caravane au départ et livrés seulement à l’arrivée réelle, y compris attente de fin de siège. Identité, source, date et réception conservées ; déduplication et historique borné par la limite existante.
- [x] Projection restreinte à la localité et au comptoir administratif ou à la caravane accessible ; rendu textuel, aucune exposition des secrets ou des quêtes personnelles.
- [x] Test de retard, reprise sérialisée, absence de fuite et non-répétition. Aucun nouveau calendrier ni contrainte modifiée.
- [ ] CI, parcours navigateur, transmission des actes individuels avec accord et témoins, factions dynamiques et autres messagers, édition et activation du catalogue. Les trois axes sont amorcés, A111-07 reste partiel.

## Limite d’expérience par espèce

- [x] Au plus 50 éliminations créditées par personnage et identifiant d’espèce, tous niveaux et zones confondus ; migration depuis l’historique individuel ou les anciens compteurs collectifs à défaut. Entraînement et morts non créditées exclus. Les récompenses de quête, succès, butin et progression des objectifs restent intactes. Signature de sauvegarde et exclusion des compteurs privés des vues.
- [x] Tests de frontière, sérialisation, indépendance et migration. CI à confirmer.

## Biographie et bestiaire

- [x] Marque-page Biographie, parcours accompli et situation actuelle, uniquement engagements principaux/de classe/d’histoire non secondaires ; aucun objectif non découvert ajouté. Le catalogue actuel ne définit pas de type de quête de classe distinct.
- [x] Suppression de la section d’expérience du bestiaire affiché ; conserver les informations sur les matériaux et les données de calcul internes.
- [ ] CI et contrôle visuel desktop/mobile ; enrichissement des résumés biographiques par des textes dédiés et classification explicite des futures quêtes de classe.

- CI e40ea19 : Python 3.11/3.13, Vercel, Windows, Builder, performances et D1 verts ; Python 3.12 échoue au contrôle lint post-couverture, Ruff I001 dans world_news.py et UI attend encore dix marque-pages au lieu de onze. Correction de l’import et mise à jour de l’assertion exacte ; ajout d’un test de navigation, filtrage et progression biographique. Aucune contrainte relâchée.

## Sauvegarde native du client desktop

- [x] Stockage SQLite réel dans le dossier userData/saves (Windows : %APPDATA%/JeuxRPG/saves), accès par trois clés fixes via protocole local Electron, écritures temporaires synchronisées puis renommées, limite 32 Mio, aucune transmission au serveur.
- [x] Migration IndexedDB du profil desktop si aucun fichier principal/précédent présent, ancienne copie conservée ; web inchangé. Import/export, restauration, autosave et confirmation de fermeture réutilisent le même stockage.
- [x] Test du stockage et du protocole local, inclusion dans le paquet desktop. CI et migration réelle Windows à vérifier ; en cas d'interruption de migration, la copie précédente et l'ancienne IndexedDB restent disponibles.

- CI 68f7b12 : Ruff format faction_relations.py, navigateur journal encore à dix onglets et build desktop sans save_store.cjs dans le COPY Docker. Corriger le format exact, vérifier les onze onglets dont Biographie, ajouter le module au build et résoudre son import dans le harnais VM de fermeture. Aucun test retiré ni contrainte modifiée. CI et migration Windows réelle à confirmer.

## Reprise du 3 décembre — sauvegardes et carnet social

| Périmètre | Statut | Modification et preuve | Contrôle restant |
| --- | --- | --- | --- |
| Migration IndexedDB vers AppData | Tests automatisés ciblés validés | `solo_worker.js` journalise la migration avant d’écrire la copie précédente et reprend la copie du fichier principal à la prochaine ouverture. `verify_solo_transport.cjs` reproduit le refus de la première écriture principale, puis vérifie la reprise et la non-réimportation après une migration achevée. | CI sur la révision de correction, migration d’un ancien profil Windows sur copie. |
| A111-07, affiliations déjà découvertes | Tests automatisés ciblés validés | `npc_notes.py` conserve les affiliations observées quand plusieurs PNJ ordinaires partagent une entrée du carnet. `faction_relations.py` utilise ces observations personnelles. `test_npc_notebook.py` couvre la conservation et l’isolation entre joueurs. Les anciens carnets conservent la dernière affiliation sauvegardée. | CI sur la révision de correction, connaissance propre aux PNJ, témoins, transmission individuelle, évolution diplomatique et activation des données. |
| A111-06 et A111-07, configuration Builder | Tests automatisés ciblés validés | Les propriétés de carte dans `map_editor.py` éditent les relations dirigées dans `clearing` et la production des localités. Les validateurs du moteur sont réutilisés. `test_map_assets.py` couvre la modification, le refus sans mutation et la suppression. | Vérification Tk du formulaire et activation à partir de valeurs métier confirmées. |

Sur `ffa7613`, [lint](https://github.com/dasbap/jeux_RPG/actions/runs/47202951637), [installation](https://github.com/dasbap/jeux_RPG/actions/runs/47202951719), [performance](https://github.com/dasbap/jeux_RPG/actions/runs/47202951650), [Windows](https://github.com/dasbap/jeux_RPG/actions/runs/47202952049) et [preview Vercel](https://github.com/dasbap/jeux_RPG/actions/runs/47202951606) sont réussis. Dans le [workflow moteur](https://github.com/dasbap/jeux_RPG/actions/runs/47202951589), Builder, D1, Python 3.13 et l’étape du journal navigateur sont réussis au premier relevé. La conclusion du workflow est encore attendue à ce relevé.

Reprises de code : `98a17b6` (migration desktop) et `9c664c8` (carnet social).

Le référentiel métier consulté est celui de l’archive jointe, en particulier les règles sur les PNJ, le journal et l’économie. Les notes ci-dessus attestent des observations et validations de cette branche. Les règles historiques et les décisions différées sont conservées dans leurs références respectives.

## Contre-vérification du code après 5d280f4

- [x] A111-06. Une marchandise hors du catalogue de la simulation pouvait être enregistrée dans une politique de production sans jamais être produite. Le Builder et le moteur utilisent maintenant la même sélection et refusent les références hors catalogue, ainsi que les politiques placées sur une carte annexe de localité. Le test couvre un bien accepté, un identifiant inconnu et un bien tarifé mais absent du marché simulé.
- [x] A111-07. Le moteur envoyait les relations de factions dans la conversation, mais le client ne les affichait pas. Le dialogue rend maintenant la liste reçue pour l’interlocuteur courant. La régression contrôle aussi sa disparition quand l’interlocuteur suivant ne partage aucune relation.
- [x] Les tests du protocole de sauvegarde desktop et de l’interface d’équipement et de dialogue sont maintenant lancés par la CI. Le harnais d’équipement a été réparé pour fournir le contexte navigateur attendu.
- [x] Relations locales de départ disponibles dans les cartes du Builder et leur export. Une relation neutre relie chaque garde à sa guilde à Rosée et Brume. La découverte reste personnelle.
- [x] L’effacement natif publie une base vide de référence par renommage atomique avant la purge. Le redémarrage reprend une purge interrompue sans rendre l’ancienne base accessible.
- [ ] Vérifier la réinitialisation sur un ancien profil Windows réel et le dialogue de bout en bout avec deux sessions.

Voir la [nouvelle checklist de contre-audit](normalisation-recheck-20261204.md).
