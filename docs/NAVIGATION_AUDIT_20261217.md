# Audit de navigation — 17 décembre 2026

Branche contrôlée : `rpg/world-map-transition-consistency`
HEAD contrôlé avant ce rapport : `a180d5aed276e2ed9f90beb3dad365ee833cc748`
Catalogue auteur : `projects/authored/world.json`
Catalogue exporté : `jeuxRPG/maps/world.json`
SHA-256 Git des deux fichiers : `e67a72f085b83e2aa462c9aeb34663f75546902d`

## Synthèse

| Indicateur | Résultat |
|---|---:|
| Cartes | 80 |
| Zones logiques | 19 |
| Sorties physiques dirigées | 207 |
| Sorties marquées `world_exit` | 0 |
| Sorties temporisées | 0 |
| Sorties avec `link_id` | 48 |
| Itinéraires de voyage déclarés | 5 |
| Arrêts de diligence | 6 |
| Lignes de diligence dirigées | 6 |
| Dimensions distinctes | 45 |

Les deux catalogues sont identiques octet pour octet. Les identifiants, dimensions et définitions de sorties concordent.

## Contrôles structurels

- Aucune destination absente du catalogue.
- Aucune sortie dupliquée sur une même case source.
- Aucune coordonnée de départ hors des dimensions de sa carte.
- Aucune coordonnée d'arrivée hors des dimensions de la destination.
- Aucune arrivée sur une case `cover` ou `blocked`.
- Les 207 sorties sont situées sur un bord ; aucune sortie intérieure ni sur un angle ambigu.
- Aucun passage ne référence une destination étrangère au catalogue.
- Le rapport de praticabilité historique correspondant à ce graphe indique zéro problème, zéro carte inaccessible et zéro carte sans chemin de retour au départ.
- Recalcul de contrôle sur les données courantes : aucune arrivée, sortie, spawner ou zone d'intérêt inaccessible selon l'algorithme de praticabilité du projet.

## Sens de circulation

206 sorties ont une connexion inverse explicite. Une seule n'en a pas :

- `cave_2 → lisiere` — « Vers Entrée de la lisière ».

Ce passage est volontairement unidirectionnel. Aucun retour automatique ne doit être ajouté.

## Limites constatées

- Les sorties utilisent une structure commune (`position`, `destination`, `entry`, `world_exit`, `travel_minutes`, éventuellement `link_id`). Les données ne portent pas de champ de type permettant de distinguer formellement porte, escalier, tunnel et portail.
- Le schéma actuel ne contient pas de grille d'altitude par case. `height` est la hauteur de grille (nombre de lignes) ; `level` est le niveau de progression. La continuité des altitudes ne peut donc pas être certifiée.
- La praticabilité vérifie les obstacles, l'eau, les ponts, les arrivées, sorties, sites et spawns. Elle ne prouve pas à elle seule la continuité visuelle des biomes et chemins entre toutes les frontières.
- Les raccords de terrain de toutes les cartes ne sont pas couverts par un test de couture exhaustif. Un test dédié existe pour les trois cartes de départ qui se chevauchent.
- La sauvegarde générique du moteur est testée, mais aucun scénario de bout en bout ne démontre encore une transition de carte suivie d'un rechargement complet.
- La persistance générique de simulation ne démontre pas les transitions concurrentes de plusieurs joueurs ni leur synchronisation P2P.
- Les diagnostics Builder réutilisent les validateurs structurels et de praticabilité ; leur couverture complète de chaque catégorie de passage reste à tester.

## Inventaire des cartes

| Identifiant | Carte | Dimensions | Zone | Sorties |
|---|---|---:|---|---:|
| `clearing` | Forêt des Éveillés · sentier oublié | 88 × 20 | `foret_eveilles` | 3 |
| `rosee` | Rosée · place et portes | 88 × 56 | `zone_rosee` | 5 |
| `lisiere` | Entrée de la lisière | 30 × 20 | `zone_lisiere` | 5 |
| `hunt` | Campement gobelin | 51 × 41 | `zone_lisiere` | 1 |
| `forest` | Forêt de Rosée | 40 × 26 | `forets_rosee` | 3 |
| `cave_1` | Seuil des Oubliés | 22 × 16 | `grotte_oublies` | 4 |
| `cave_2` | Trône de l'Oubli | 44 × 16 | `grotte_oublies` | 3 |
| `brume` | Brume · port des Marées | 48 × 32 | `zone_brume` | 4 |
| `rosee_prairies` | Prairies des Lucioles | 40 × 24 | `forets_rosee` | 2 |
| `rosee_verger` | Verger des Ronces | 40 × 24 | `forets_rosee` | 3 |
| `rosee_bois` | Bois des Murmures | 40 × 24 | `forets_rosee` | 3 |
| `rosee_carriere` | Carrière des Échos | 40 × 24 | `monts_rosee` | 2 |
| `brume_marais` | Marais des Feux Follets | 40 × 24 | `zone_brume` | 3 |
| `brume_ruines` | Ruines de la Veille | 40 × 24 | `zone_brume` | 2 |
| `brume_ravin` | Ravin des Cendres | 40 × 24 | `zone_brume` | 2 |
| `brume_sanctuaire` | Sanctuaire des Racines | 40 × 24 | `zone_brume` | 1 |
| `rosee_marche` | Rosée · quartier des artisans | 48 × 32 | `zone_rosee` | 2 |
| `rosee_habitations` | Rosée · quartier des maisons | 48 × 32 | `zone_rosee` | 2 |
| `rosee_caserne` | Rosée · cour de la caserne | 48 × 32 | `zone_rosee` | 4 |
| `rosee_dortoir` | Rosée · maison des gardes | 28 × 20 | `zone_rosee` | 1 |
| `rosee_armurerie` | Rosée · armurerie des chevaliers | 28 × 20 | `zone_rosee` | 1 |
| `rosee_remparts` | Rosée · remparts et porte du Nord | 48 × 24 | `zone_rosee` | 4 |
| `rosee_clairiere` | Clairière des Sentinelles | 48 × 32 | `forets_rosee` | 2 |
| `rosee_ruisseau` | Bois du Ruisseau | 48 × 32 | `forets_rosee` | 2 |
| `rosee_contreforts` | Contreforts de Rosée | 48 × 32 | `monts_rosee` | 3 |
| `rosee_col` | Col des Guetteurs | 48 × 32 | `monts_rosee` | 4 |
| `rosee_tour` | Tour des Cimes | 48 × 32 | `monts_rosee` | 1 |
| `cave_3` | Galerie des Retours | 32 × 24 | `grotte_oublies` | 4 |
| `cave_4` | Salle des Reflets | 36 × 20 | `grotte_oublies` | 4 |
| `cave_5` | Croisée sans Nord | 28 × 24 | `grotte_oublies` | 4 |
| `cave_6` | Chambre des Murmures | 32 × 20 | `grotte_oublies` | 4 |
| `cave_7` | Faille des Échos | 36 × 24 | `grotte_oublies` | 3 |
| `cave_8` | Rotonde Renversée | 28 × 20 | `grotte_oublies` | 3 |
| `cave_9` | Passage des Ombres | 32 × 24 | `grotte_oublies` | 4 |
| `cave_10` | Crypte des Égarés | 36 × 20 | `grotte_oublies` | 4 |
| `cave_11` | Antichambre Brisée | 28 × 24 | `grotte_oublies` | 4 |
| `cave_12` | Nœud des Profondeurs | 32 × 20 | `grotte_oublies` | 4 |
| `route_brume_lisiere` | Lisière méridionale | 48 × 32 | `chemin_brume_ouest` | 2 |
| `route_brume_grand_bois` | Grand Bois des Hêtres | 72 × 48 | `chemin_brume_ouest` | 3 |
| `route_brume_clairiere` | Clairière des Haltes | 40 × 28 | `chemin_brume_ouest` | 2 |
| `route_brume_riviere` | Rives de l’Aulne | 64 × 40 | `chemin_brume_ouest` | 2 |
| `route_brume_bois_hauts` | Bois des Hautes Racines | 56 × 40 | `chemin_brume_ouest` | 2 |
| `route_brume_ravin` | Ravin des Cascades · corniche | 72 × 44 | `chemin_brume_est` | 3 |
| `route_brume_passerelle` | Passerelle des Vents | 44 × 30 | `chemin_brume_est` | 2 |
| `route_brume_foret_humide` | Forêt des Embruns | 80 × 48 | `chemin_brume_est` | 3 |
| `route_brume_estuaire` | Estuaire de la Rivière Grise | 64 × 40 | `chemin_brume_est` | 2 |
| `route_brume_dunes` | Dunes de Brume | 64 × 36 | `chemin_brume_est` | 2 |
| `ravin_brume_descente` | Ravin des Cascades · fond et escalier | 48 × 32 | `ravin_cascades` | 2 |
| `ravin_brume_grotte` | Grotte de la Cascade | 48 × 36 | `ravin_cascades` | 2 |
| `ravin_brume_sources` | Galerie des Sources | 56 × 40 | `ravin_cascades` | 1 |
| `brume_lac` | Lac des Reflets Salés | 64 × 40 | `zone_brume` | 2 |
| `brume_plage` | Plage des Coquillages | 72 × 40 | `zone_brume` | 3 |
| `brume_delta` | Delta des Roseaux | 64 × 48 | `zone_brume` | 2 |
| `brume_ocean` | Océan de Brume · archipel des Marées | 96 × 64 | `archipel_brume` | 4 |
| `brume_ile_phare` | Île du Phare | 48 × 40 | `archipel_brume` | 1 |
| `brume_ile_coquillages` | Île des Coquillages | 64 × 48 | `archipel_brume` | 1 |
| `expedition_fougeres` | Sentier des Fougères | 44 × 28 | `expedition_eveilles` | 3 |
| `expedition_etang_eveille` | Étang des Éveillés | 56 × 36 | `expedition_eveilles` | 2 |
| `expedition_halte_mousses` | Halte des Mousses | 36 × 28 | `expedition_eveilles` | 2 |
| `expedition_prairie_pommiers` | Prairie des Pommiers | 60 × 36 | `expedition_vallee` | 3 |
| `expedition_rives_saules` | Rives des Saules | 64 × 44 | `expedition_vallee` | 2 |
| `expedition_clos_ronces` | Clos des Ronces | 40 × 32 | `expedition_vallee` | 2 |
| `expedition_taillis` | Taillis des Corbeaux | 52 × 36 | `expedition_lisiere` | 3 |
| `expedition_bois_toiles` | Bois des Toiles | 68 × 44 | `expedition_lisiere` | 2 |
| `expedition_refuge_bucherons` | Refuge des Bûcherons | 40 × 28 | `expedition_lisiere` | 2 |
| `expedition_plateau_vents` | Plateau des Quatre Vents | 64 × 36 | `expedition_cretes` | 3 |
| `expedition_mine_quartz` | Mine de Quartz | 44 × 36 | `expedition_cretes` | 2 |
| `expedition_belvedere` | Belvédère des Cimes | 48 × 32 | `expedition_cretes` | 2 |
| `expedition_futaie` | Futaie des Cerfs | 76 × 48 | `expedition_aulne` | 3 |
| `expedition_lac_aulne` | Lac de l’Aulne | 72 × 44 | `expedition_aulne` | 2 |
| `expedition_clairiere_loups` | Clairière des Loups | 52 × 32 | `expedition_aulne` | 2 |
| `expedition_roseliere` | Roselière des Brumes | 60 × 40 | `expedition_embruns` | 3 |
| `expedition_tourbieres` | Tourbières Argentées | 68 × 40 | `expedition_embruns` | 2 |
| `expedition_source_cachee` | Grotte de la Source Cachée | 48 × 40 | `expedition_embruns` | 2 |
| `expedition_baie_sable` | Baie du Sable Clair | 80 × 44 | `expedition_rivages` | 3 |
| `expedition_lagune` | Lagune des Roseaux | 64 × 48 | `expedition_rivages` | 2 |
| `expedition_anse_epaves` | Anse des Vieilles Barques | 56 × 36 | `expedition_rivages` | 2 |
| `expedition_recifs` | Récifs des Trois Îlots | 88 × 56 | `expedition_iles` | 3 |
| `expedition_ile_pins` | Île des Pins Salés | 60 × 44 | `expedition_iles` | 2 |
| `expedition_ile_lanterne` | Île de la Lanterne | 52 × 40 | `expedition_iles` | 2 |

## Inventaire exhaustif des connexions

- `clearing:0` **chemin vers la foret de Rosee** → `forest` ; départ `87, 10`, arrivée `2, 13` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `clearing:1` **Vers Seuil des Oubliés** → `cave_1` ; départ `31, 0`, arrivée `2, 7` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `clearing:2` **Sentier des Fougères** → `expedition_fougeres` ; départ `44, 19`, arrivée `2, 14` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `rosee:0` **Forêt de Rosée** → `forest` ; départ `0, 28`, arrivée `38, 13` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_forest`.
- `rosee:1` **Rosée · quartier des artisans** → `rosee_marche` ; départ `87, 28`, arrivée `1, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_rosee_marche`.
- `rosee:2` **Rosée · quartier des maisons** → `rosee_habitations` ; départ `44, 55`, arrivée `24, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_rosee_habitations`.
- `rosee:3` **Rosée · cour de la caserne** → `rosee_caserne` ; départ `44, 0`, arrivée `24, 30` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_rosee_caserne`.
- `rosee:4` **Rosée · remparts et porte du Nord** → `rosee_remparts` ; départ `70, 0`, arrivée `1, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_rosee_remparts`.
- `lisiere:0` **Remparts de Rosée** → `rosee_remparts` ; départ `0, 10`, arrivée `45, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `lisiere:1` **Campement gobelin** → `hunt` ; départ `29, 11`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `lisiere:2` **Grotte des Oubliés · entrée** → `cave_1` ; départ `12, 0`, arrivée `11, 13` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `lisiere:3` **Col des Guetteurs** → `rosee_col` ; départ `20, 0`, arrivée `24, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_col_lisiere`.
- `lisiere:4` **Taillis des Corbeaux** → `expedition_taillis` ; départ `15, 19`, arrivée `2, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `hunt:0` **Chemin vers la lisiere** → `lisiere` ; départ `0, 20`, arrivée `27, 10` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `forest:0` **Retour · chemin vers la foret de Rosee** → `clearing` ; départ `0, 13`, arrivée `85, 10` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `forest:1` **Rosée · place et portes** → `rosee` ; départ `39, 13`, arrivée `1, 28` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_forest`.
- `forest:2` **Clairière des Sentinelles** → `rosee_clairiere` ; départ `20, 0`, arrivée `24, 30` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_forest_rosee_clairiere`.
- `cave_1:0` **Vers Forêt des Éveillés · sentier oublié** → `clearing` ; départ `0, 7`, arrivée `31, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_1:1` **Arche vers Faille des Échos** → `cave_7` ; départ `21, 7`, arrivée `2, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_1:2` **Arche vers Salle des Reflets** → `cave_4` ; départ `11, 0`, arrivée `18, 17` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_1:3` **Retour vers la Lisière** → `lisiere` ; départ `11, 15`, arrivée `12, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_2:0` **Vers Entrée de la lisière** → `lisiere` ; départ `31, 15`, arrivée `12, 2` ; retour direct absent ; sortie monde non ; durée 0 min.
- `cave_2:1` **Arche vers Rotonde Renversée** → `cave_8` ; départ `0, 7`, arrivée `14, 17` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_2:2` **Arche vers Antichambre Brisée** → `cave_11` ; départ `43, 7`, arrivée `2, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume:0` **Marais des Feux Follets** → `brume_marais` ; départ `47, 16`, arrivée `1, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_brume_brume_marais`.
- `brume:1` **Dunes de Brume** → `route_brume_dunes` ; départ `0, 16`, arrivée `61, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume:2` **Lac des Reflets Salés** → `brume_lac` ; départ `24, 0`, arrivée `32, 37` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume:3` **Plage des Coquillages** → `brume_plage` ; départ `24, 31`, arrivée `36, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `rosee_prairies:0` **Verger des Ronces** → `rosee_verger` ; départ `39, 12`, arrivée `1, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_rosee_prairies_rosee_verger`.
- `rosee_prairies:1` **Rosée · quartier des artisans** → `rosee_marche` ; départ `0, 12`, arrivée `46, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_marche_rosee_prairies`.
- `rosee_verger:0` **Prairies des Lucioles** → `rosee_prairies` ; départ `0, 12`, arrivée `38, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_rosee_prairies_rosee_verger`.
- `rosee_verger:1` **Bois des Murmures** → `rosee_bois` ; départ `39, 12`, arrivée `1, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_rosee_verger_rosee_bois`.
- `rosee_verger:2` **Prairie des Pommiers** → `expedition_prairie_pommiers` ; départ `20, 0`, arrivée `2, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `rosee_bois:0` **Verger des Ronces** → `rosee_verger` ; départ `0, 12`, arrivée `38, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_rosee_verger_rosee_bois`.
- `rosee_bois:1` **Carrière des Échos** → `rosee_carriere` ; départ `39, 12`, arrivée `1, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_rosee_bois_rosee_carriere`.
- `rosee_bois:2` **Bois du Ruisseau** → `rosee_ruisseau` ; départ `20, 0`, arrivée `46, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_ruisseau_rosee_bois`.
- `rosee_carriere:0` **Bois des Murmures** → `rosee_bois` ; départ `0, 12`, arrivée `38, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_rosee_bois_rosee_carriere`.
- `rosee_carriere:1` **Contreforts de Rosée** → `rosee_contreforts` ; départ `20, 0`, arrivée `46, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_contreforts_rosee_carriere`.
- `brume_marais:0` **Brume · port des Marées** → `brume` ; départ `0, 12`, arrivée `46, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_brume_brume_marais`.
- `brume_marais:1` **Ruines de la Veille** → `brume_ruines` ; départ `39, 12`, arrivée `1, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_brume_marais_brume_ruines`.
- `brume_marais:2` **Delta des Roseaux** → `brume_delta` ; départ `20, 23`, arrivée `32, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_ruines:0` **Marais des Feux Follets** → `brume_marais` ; départ `0, 12`, arrivée `38, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_brume_marais_brume_ruines`.
- `brume_ruines:1` **Ravin des Cendres** → `brume_ravin` ; départ `39, 12`, arrivée `1, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_brume_ruines_brume_ravin`.
- `brume_ravin:0` **Ruines de la Veille** → `brume_ruines` ; départ `0, 12`, arrivée `38, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_brume_ruines_brume_ravin`.
- `brume_ravin:1` **Sanctuaire des Racines** → `brume_sanctuaire` ; départ `39, 12`, arrivée `1, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_brume_ravin_brume_sanctuaire`.
- `brume_sanctuaire:0` **Ravin des Cendres** → `brume_ravin` ; départ `0, 12`, arrivée `38, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `passage_brume_ravin_brume_sanctuaire`.
- `rosee_marche:0` **Rosée · place et portes** → `rosee` ; départ `0, 16`, arrivée `86, 28` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_rosee_marche`.
- `rosee_marche:1` **Prairies des Lucioles** → `rosee_prairies` ; départ `47, 16`, arrivée `1, 12` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_marche_rosee_prairies`.
- `rosee_habitations:0` **Rosée · place et portes** → `rosee` ; départ `24, 0`, arrivée `44, 54` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_rosee_habitations`.
- `rosee_habitations:1` **Lisière méridionale** → `route_brume_lisiere` ; départ `24, 31`, arrivée `2, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `rosee_caserne:0` **Rosée · place et portes** → `rosee` ; départ `24, 31`, arrivée `44, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_rosee_caserne`.
- `rosee_caserne:1` **Rosée · maison des gardes** → `rosee_dortoir` ; départ `0, 16`, arrivée `26, 10` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_caserne_rosee_dortoir`.
- `rosee_caserne:2` **Rosée · armurerie des chevaliers** → `rosee_armurerie` ; départ `47, 16`, arrivée `1, 10` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_caserne_rosee_armurerie`.
- `rosee_caserne:3` **Rosée · remparts et porte du Nord** → `rosee_remparts` ; départ `24, 0`, arrivée `24, 22` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_caserne_rosee_remparts`.
- `rosee_dortoir:0` **Rosée · cour de la caserne** → `rosee_caserne` ; départ `27, 10`, arrivée `1, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_caserne_rosee_dortoir`.
- `rosee_armurerie:0` **Rosée · cour de la caserne** → `rosee_caserne` ; départ `0, 10`, arrivée `46, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_caserne_rosee_armurerie`.
- `rosee_remparts:0` **Rosée · place et portes** → `rosee` ; départ `0, 12`, arrivée `70, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_rosee_remparts`.
- `rosee_remparts:1` **Rosée · cour de la caserne** → `rosee_caserne` ; départ `24, 23`, arrivée `24, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_caserne_rosee_remparts`.
- `rosee_remparts:2` **Contreforts de Rosée** → `rosee_contreforts` ; départ `24, 0`, arrivée `24, 30` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_remparts_rosee_contreforts`.
- `rosee_remparts:3` **Lisière de Rosée** → `lisiere` ; départ `47, 12`, arrivée `2, 10` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `rosee_clairiere:0` **Forêt de Rosée** → `forest` ; départ `24, 31`, arrivée `20, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_forest_rosee_clairiere`.
- `rosee_clairiere:1` **Bois du Ruisseau** → `rosee_ruisseau` ; départ `47, 16`, arrivée `1, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_clairiere_rosee_ruisseau`.
- `rosee_ruisseau:0` **Clairière des Sentinelles** → `rosee_clairiere` ; départ `0, 16`, arrivée `46, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_clairiere_rosee_ruisseau`.
- `rosee_ruisseau:1` **Bois des Murmures** → `rosee_bois` ; départ `47, 16`, arrivée `20, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_ruisseau_rosee_bois`.
- `rosee_contreforts:0` **Rosée · remparts et porte du Nord** → `rosee_remparts` ; départ `24, 31`, arrivée `24, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_remparts_rosee_contreforts`.
- `rosee_contreforts:1` **Carrière des Échos** → `rosee_carriere` ; départ `47, 16`, arrivée `20, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_contreforts_rosee_carriere`.
- `rosee_contreforts:2` **Col des Guetteurs** → `rosee_col` ; départ `24, 0`, arrivée `24, 30` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_contreforts_rosee_col`.
- `rosee_col:0` **Contreforts de Rosée** → `rosee_contreforts` ; départ `24, 31`, arrivée `24, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_contreforts_rosee_col`.
- `rosee_col:1` **Tour des Cimes** → `rosee_tour` ; départ `47, 16`, arrivée `1, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_col_rosee_tour`.
- `rosee_col:2` **Entrée de la lisière** → `lisiere` ; départ `24, 0`, arrivée `20, 1` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_col_lisiere`.
- `rosee_col:3` **Plateau des Quatre Vents** → `expedition_plateau_vents` ; départ `0, 16`, arrivée `2, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `rosee_tour:0` **Col des Guetteurs** → `rosee_col` ; départ `0, 16`, arrivée `46, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min; lien `rosee_expansion_rosee_col_rosee_tour`.
- `cave_3:0` **Arche vers Crypte des Égarés** → `cave_10` ; départ `16, 23`, arrivée `18, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_3:1` **Arche vers Passage des Ombres** → `cave_9` ; départ `16, 0`, arrivée `16, 21` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_3:2` **Arche vers Salle des Reflets** → `cave_4` ; départ `31, 11`, arrivée `18, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_3:3` **Arche vers Chambre des Murmures** → `cave_6` ; départ `0, 11`, arrivée `16, 17` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_4:0` **Arche vers Faille des Échos** → `cave_7` ; départ `35, 9`, arrivée `18, 21` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_4:1` **Arche vers Crypte des Égarés** → `cave_10` ; départ `0, 9`, arrivée `2, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_4:2` **Arche vers Seuil des Oubliés** → `cave_1` ; départ `18, 19`, arrivée `11, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_4:3` **Arche vers Galerie des Retours** → `cave_3` ; départ `18, 0`, arrivée `29, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_5:0` **Arche vers Nœud des Profondeurs** → `cave_12` ; départ `0, 11`, arrivée `16, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_5:1` **Arche vers Antichambre Brisée** → `cave_11` ; départ `14, 23`, arrivée `25, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_5:2` **Arche vers Chambre des Murmures** → `cave_6` ; départ `14, 0`, arrivée `16, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_5:3` **Arche vers Rotonde Renversée** → `cave_8` ; départ `27, 11`, arrivée `25, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_6:0` **Arche vers Passage des Ombres** → `cave_9` ; départ `0, 9`, arrivée `16, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_6:1` **Arche vers Nœud des Profondeurs** → `cave_12` ; départ `31, 9`, arrivée `2, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_6:2` **Arche vers Galerie des Retours** → `cave_3` ; départ `16, 19`, arrivée `2, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_6:3` **Arche vers Croisée sans Nord** → `cave_5` ; départ `16, 0`, arrivée `14, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_7:0` **Arche vers Seuil des Oubliés** → `cave_1` ; départ `0, 11`, arrivée `19, 7` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_7:1` **Arche vers Salle des Reflets** → `cave_4` ; départ `18, 23`, arrivée `33, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_7:2` **Arche vers Crypte des Égarés** → `cave_10` ; départ `35, 11`, arrivée `18, 17` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_8:0` **Arche vers Antichambre Brisée** → `cave_11` ; départ `0, 9`, arrivée `14, 21` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_8:1` **Arche vers Trône de l'Oubli** → `cave_2` ; départ `14, 19`, arrivée `2, 7` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_8:2` **Arche vers Croisée sans Nord** → `cave_5` ; départ `27, 9`, arrivée `25, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_9:0` **Arche vers Galerie des Retours** → `cave_3` ; départ `16, 23`, arrivée `16, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_9:1` **Arche vers Chambre des Murmures** → `cave_6` ; départ `16, 0`, arrivée `2, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_9:2` **Arche vers Crypte des Égarés** → `cave_10` ; départ `0, 11`, arrivée `33, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_9:3` **Arche vers Nœud des Profondeurs** → `cave_12` ; départ `31, 11`, arrivée `16, 17` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_10:0` **Arche vers Salle des Reflets** → `cave_4` ; départ `0, 9`, arrivée `2, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_10:1` **Arche vers Galerie des Retours** → `cave_3` ; départ `18, 0`, arrivée `16, 21` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_10:2` **Arche vers Faille des Échos** → `cave_7` ; départ `18, 19`, arrivée `33, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_10:3` **Arche vers Passage des Ombres** → `cave_9` ; départ `35, 9`, arrivée `2, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_11:0` **Arche vers Croisée sans Nord** → `cave_5` ; départ `27, 11`, arrivée `14, 21` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_11:1` **Arche vers Rotonde Renversée** → `cave_8` ; départ `14, 23`, arrivée `2, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_11:2` **Arche vers Nœud des Profondeurs** → `cave_12` ; départ `14, 0`, arrivée `29, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_11:3` **Arche vers Trône de l'Oubli** → `cave_2` ; départ `0, 11`, arrivée `41, 7` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_12:0` **Arche vers Chambre des Murmures** → `cave_6` ; départ `0, 9`, arrivée `29, 9` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_12:1` **Arche vers Croisée sans Nord** → `cave_5` ; départ `16, 0`, arrivée `2, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_12:2` **Arche vers Passage des Ombres** → `cave_9` ; départ `16, 19`, arrivée `29, 11` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `cave_12:3` **Arche vers Antichambre Brisée** → `cave_11` ; départ `31, 9`, arrivée `14, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_lisiere:0` **Rosée · quartier des maisons** → `rosee_habitations` ; départ `0, 16`, arrivée `24, 29` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_lisiere:1` **Grand Bois des Hêtres** → `route_brume_grand_bois` ; départ `47, 16`, arrivée `2, 24` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_grand_bois:0` **Lisière méridionale** → `route_brume_lisiere` ; départ `0, 24`, arrivée `45, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_grand_bois:1` **Clairière des Haltes** → `route_brume_clairiere` ; départ `71, 24`, arrivée `2, 14` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_grand_bois:2` **Futaie des Cerfs** → `expedition_futaie` ; départ `36, 0`, arrivée `2, 24` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_clairiere:0` **Grand Bois des Hêtres** → `route_brume_grand_bois` ; départ `0, 14`, arrivée `69, 24` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_clairiere:1` **Rives de l’Aulne** → `route_brume_riviere` ; départ `39, 14`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_riviere:0` **Clairière des Haltes** → `route_brume_clairiere` ; départ `0, 20`, arrivée `37, 14` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_riviere:1` **Bois des Hautes Racines** → `route_brume_bois_hauts` ; départ `63, 20`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_bois_hauts:0` **Rives de l’Aulne** → `route_brume_riviere` ; départ `0, 20`, arrivée `61, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_bois_hauts:1` **Ravin des Cascades · corniche** → `route_brume_ravin` ; départ `55, 20`, arrivée `2, 22` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_ravin:0` **Bois des Hautes Racines** → `route_brume_bois_hauts` ; départ `0, 22`, arrivée `53, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_ravin:1` **Passerelle des Vents** → `route_brume_passerelle` ; départ `71, 22`, arrivée `2, 15` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_ravin:2` **Ravin des Cascades · fond et escalier** → `ravin_brume_descente` ; départ `36, 43`, arrivée `24, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_passerelle:0` **Ravin des Cascades · corniche** → `route_brume_ravin` ; départ `0, 15`, arrivée `69, 22` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_passerelle:1` **Forêt des Embruns** → `route_brume_foret_humide` ; départ `43, 15`, arrivée `2, 24` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_foret_humide:0` **Passerelle des Vents** → `route_brume_passerelle` ; départ `0, 24`, arrivée `41, 15` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_foret_humide:1` **Estuaire de la Rivière Grise** → `route_brume_estuaire` ; départ `79, 24`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_foret_humide:2` **Roselière des Brumes** → `expedition_roseliere` ; départ `40, 0`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_estuaire:0` **Forêt des Embruns** → `route_brume_foret_humide` ; départ `0, 20`, arrivée `77, 24` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_estuaire:1` **Dunes de Brume** → `route_brume_dunes` ; départ `63, 20`, arrivée `2, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_dunes:0` **Estuaire de la Rivière Grise** → `route_brume_estuaire` ; départ `0, 18`, arrivée `61, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `route_brume_dunes:1` **Brume · port des Marées** → `brume` ; départ `63, 18`, arrivée `2, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `ravin_brume_descente:0` **Ravin des Cascades · corniche** → `route_brume_ravin` ; départ `24, 0`, arrivée `36, 41` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `ravin_brume_descente:1` **Grotte de la Cascade** → `ravin_brume_grotte` ; départ `47, 16`, arrivée `2, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `ravin_brume_grotte:0` **Ravin des Cascades · fond et escalier** → `ravin_brume_descente` ; départ `0, 18`, arrivée `45, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `ravin_brume_grotte:1` **Galerie des Sources** → `ravin_brume_sources` ; départ `47, 18`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `ravin_brume_sources:0` **Grotte de la Cascade** → `ravin_brume_grotte` ; départ `0, 20`, arrivée `45, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_lac:0` **Brume · port des Marées** → `brume` ; départ `32, 39`, arrivée `24, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_lac:1` **Delta des Roseaux** → `brume_delta` ; départ `63, 20`, arrivée `2, 24` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_plage:0` **Brume · port des Marées** → `brume` ; départ `36, 0`, arrivée `24, 29` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_plage:1` **Océan de Brume · archipel des Marées** → `brume_ocean` ; départ `71, 20`, arrivée `2, 32` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_plage:2` **Baie du Sable Clair** → `expedition_baie_sable` ; départ `0, 20`, arrivée `2, 22` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_delta:0` **Lac des Reflets Salés** → `brume_lac` ; départ `0, 24`, arrivée `61, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_delta:1` **Marais des Feux Follets** → `brume_marais` ; départ `32, 0`, arrivée `20, 21` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_ocean:0` **Plage des Coquillages** → `brume_plage` ; départ `0, 32`, arrivée `69, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_ocean:1` **Île du Phare** → `brume_ile_phare` ; départ `95, 16`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_ocean:2` **Île des Coquillages** → `brume_ile_coquillages` ; départ `79, 63`, arrivée `32, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_ocean:3` **Récifs des Trois Îlots** → `expedition_recifs` ; départ `48, 0`, arrivée `2, 28` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_ile_phare:0` **Océan de Brume · archipel des Marées** → `brume_ocean` ; départ `0, 20`, arrivée `93, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `brume_ile_coquillages:0` **Océan de Brume · archipel des Marées** → `brume_ocean` ; départ `32, 0`, arrivée `79, 61` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_fougeres:0` **Forêt des Éveillés · sentier oublié** → `clearing` ; départ `0, 14`, arrivée `44, 17` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_fougeres:1` **Étang des Éveillés** → `expedition_etang_eveille` ; départ `43, 14`, arrivée `2, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_fougeres:2` **Halte des Mousses** → `expedition_halte_mousses` ; départ `22, 0`, arrivée `2, 14` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_etang_eveille:0` **Sentier des Fougères** → `expedition_fougeres` ; départ `0, 18`, arrivée `41, 14` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_etang_eveille:1` **Halte des Mousses** → `expedition_halte_mousses` ; départ `28, 35`, arrivée `18, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_halte_mousses:0` **Étang des Éveillés** → `expedition_etang_eveille` ; départ `18, 0`, arrivée `28, 33` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_halte_mousses:1` **Sentier des Fougères** → `expedition_fougeres` ; départ `0, 14`, arrivée `22, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_prairie_pommiers:0` **Verger des Ronces** → `rosee_verger` ; départ `0, 18`, arrivée `20, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_prairie_pommiers:1` **Rives des Saules** → `expedition_rives_saules` ; départ `59, 18`, arrivée `2, 22` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_prairie_pommiers:2` **Clos des Ronces** → `expedition_clos_ronces` ; départ `30, 0`, arrivée `2, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_rives_saules:0` **Prairie des Pommiers** → `expedition_prairie_pommiers` ; départ `0, 22`, arrivée `57, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_rives_saules:1` **Clos des Ronces** → `expedition_clos_ronces` ; départ `32, 43`, arrivée `20, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_clos_ronces:0` **Rives des Saules** → `expedition_rives_saules` ; départ `20, 0`, arrivée `32, 41` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_clos_ronces:1` **Prairie des Pommiers** → `expedition_prairie_pommiers` ; départ `0, 16`, arrivée `30, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_taillis:0` **Entrée de la lisière** → `lisiere` ; départ `0, 18`, arrivée `15, 17` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_taillis:1` **Bois des Toiles** → `expedition_bois_toiles` ; départ `51, 18`, arrivée `2, 22` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_taillis:2` **Refuge des Bûcherons** → `expedition_refuge_bucherons` ; départ `26, 0`, arrivée `2, 14` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_bois_toiles:0` **Taillis des Corbeaux** → `expedition_taillis` ; départ `0, 22`, arrivée `49, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_bois_toiles:1` **Refuge des Bûcherons** → `expedition_refuge_bucherons` ; départ `34, 43`, arrivée `20, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_refuge_bucherons:0` **Bois des Toiles** → `expedition_bois_toiles` ; départ `20, 0`, arrivée `34, 41` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_refuge_bucherons:1` **Taillis des Corbeaux** → `expedition_taillis` ; départ `0, 14`, arrivée `26, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_plateau_vents:0` **Col des Guetteurs** → `rosee_col` ; départ `0, 18`, arrivée `2, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_plateau_vents:1` **Mine de Quartz** → `expedition_mine_quartz` ; départ `63, 18`, arrivée `2, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_plateau_vents:2` **Belvédère des Cimes** → `expedition_belvedere` ; départ `32, 0`, arrivée `2, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_mine_quartz:0` **Plateau des Quatre Vents** → `expedition_plateau_vents` ; départ `0, 18`, arrivée `61, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_mine_quartz:1` **Belvédère des Cimes** → `expedition_belvedere` ; départ `22, 35`, arrivée `24, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_belvedere:0` **Mine de Quartz** → `expedition_mine_quartz` ; départ `24, 0`, arrivée `22, 33` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_belvedere:1` **Plateau des Quatre Vents** → `expedition_plateau_vents` ; départ `0, 16`, arrivée `32, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_futaie:0` **Grand Bois des Hêtres** → `route_brume_grand_bois` ; départ `0, 24`, arrivée `36, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_futaie:1` **Lac de l’Aulne** → `expedition_lac_aulne` ; départ `75, 24`, arrivée `2, 22` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_futaie:2` **Clairière des Loups** → `expedition_clairiere_loups` ; départ `38, 0`, arrivée `2, 16` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_lac_aulne:0` **Futaie des Cerfs** → `expedition_futaie` ; départ `0, 22`, arrivée `73, 24` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_lac_aulne:1` **Clairière des Loups** → `expedition_clairiere_loups` ; départ `36, 43`, arrivée `26, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_clairiere_loups:0` **Lac de l’Aulne** → `expedition_lac_aulne` ; départ `26, 0`, arrivée `36, 41` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_clairiere_loups:1` **Futaie des Cerfs** → `expedition_futaie` ; départ `0, 16`, arrivée `38, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_roseliere:0` **Forêt des Embruns** → `route_brume_foret_humide` ; départ `0, 20`, arrivée `40, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_roseliere:1` **Tourbières Argentées** → `expedition_tourbieres` ; départ `59, 20`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_roseliere:2` **Grotte de la Source Cachée** → `expedition_source_cachee` ; départ `30, 0`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_tourbieres:0` **Roselière des Brumes** → `expedition_roseliere` ; départ `0, 20`, arrivée `57, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_tourbieres:1` **Grotte de la Source Cachée** → `expedition_source_cachee` ; départ `34, 39`, arrivée `24, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_source_cachee:0` **Tourbières Argentées** → `expedition_tourbieres` ; départ `24, 0`, arrivée `34, 37` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_source_cachee:1` **Roselière des Brumes** → `expedition_roseliere` ; départ `0, 20`, arrivée `30, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_baie_sable:0` **Plage des Coquillages** → `brume_plage` ; départ `0, 22`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_baie_sable:1` **Lagune des Roseaux** → `expedition_lagune` ; départ `79, 22`, arrivée `2, 24` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_baie_sable:2` **Anse des Vieilles Barques** → `expedition_anse_epaves` ; départ `40, 0`, arrivée `2, 18` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_lagune:0` **Baie du Sable Clair** → `expedition_baie_sable` ; départ `0, 24`, arrivée `77, 22` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_lagune:1` **Anse des Vieilles Barques** → `expedition_anse_epaves` ; départ `32, 47`, arrivée `28, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_anse_epaves:0` **Lagune des Roseaux** → `expedition_lagune` ; départ `28, 0`, arrivée `32, 45` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_anse_epaves:1` **Baie du Sable Clair** → `expedition_baie_sable` ; départ `0, 18`, arrivée `40, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_recifs:0` **Océan de Brume · archipel des Marées** → `brume_ocean` ; départ `0, 28`, arrivée `48, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_recifs:1` **Île des Pins Salés** → `expedition_ile_pins` ; départ `87, 28`, arrivée `2, 22` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_recifs:2` **Île de la Lanterne** → `expedition_ile_lanterne` ; départ `44, 0`, arrivée `2, 20` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_ile_pins:0` **Récifs des Trois Îlots** → `expedition_recifs` ; départ `0, 22`, arrivée `85, 28` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_ile_pins:1` **Île de la Lanterne** → `expedition_ile_lanterne` ; départ `30, 43`, arrivée `26, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_ile_lanterne:0` **Île des Pins Salés** → `expedition_ile_pins` ; départ `26, 0`, arrivée `30, 41` ; retour direct déclaré ; sortie monde non ; durée 0 min.
- `expedition_ile_lanterne:1` **Récifs des Trois Îlots** → `expedition_recifs` ; départ `0, 20`, arrivée `44, 2` ; retour direct déclaré ; sortie monde non ; durée 0 min.

## Références de code et tests

- `jeuxRPG/multiplayer/map_assets.py` : dimensions, cases, objets, sorties, destinations et arrivées.
- `jeuxRPG/multiplayer/map_playability.py` : accessibilité depuis les arrivées, sorties, sites et spawns.
- `jeuxRPG/multiplayer/world_topology.py` : graphe dirigé issu du Builder, sans connexion implicite entre cartes d'une même zone.
- `jeuxRPG/multiplayer/fields.py` : validation de la sortie sur la carte courante, transition et position d'arrivée.
- `jeuxRPG/multiplayer/controller_tools.py` : diagnostics du catalogue et erreurs de praticabilité.
- `test/world/test_fields.py`, `test/world/test_map_playability.py`, `test/builder/test_builder_world_topology.py`, `test/world/test_world_map_cardinals.py`.
- `test/server/test_simulation_persistence.py` : persistance générique de la simulation.

## État de validation CI

Les cinq workflows étaient verts sur le HEAD contrôlé avant ce rapport : Lint, Installation, Client Windows, Tests moteur/POC et Performance. Le nouveau commit documentaire doit être revalidé s'il déclenche une nouvelle CI.


## Inventaire du contrat de passages — branche de travail

Contrôle direct de `projects/authored/world.json` :

| Élément | Résultat |
|---|---:|
| Cartes | 80 |
| Sorties déclarées | 207 |
| Sorties situées sur un bord | 207 |
| Sorties avec sous-type explicite dans les données historiques | 0 |
| Sorties avec conditions d'accès explicites | 0 |
| Sorties avec `link_id` | 48 |
| Itinéraires spéciaux (`travel_routes`) | 5 |
| Itinéraires bidirectionnels (y compris valeur historique par défaut) | 4 |
| Itinéraires unidirectionnels | 1 |

Les 207 sorties historiques sont donc classées `boundary` par la projection du
contrat ; les sous-types `door`, `stairs`, `tunnel` et `special` sont
désormais disponibles dans le Builder, mais ne sont pas attribués
rétroactivement aux données existantes. Les cinq itinéraires de diligence /
voyage rapide restent des liens spéciaux projetés avec le même format de
lecture. Pour les deux anciennes routes sans champ `bidirectional`, la valeur
historique par défaut reste bidirectionnelle.

Le contrat de lecture n'ajoute aucun champ aux cartes historiques. La
classification calculée à partir de la position de bord et les valeurs d'accès
par défaut sont éphémères ; seules les nouvelles valeurs explicitement saisies
dans le Builder sont enregistrées.
