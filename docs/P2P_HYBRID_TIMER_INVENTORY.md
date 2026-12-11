# Inventaire des horloges et minuteries du runtime multijoueur

Révision de référence : branche `rpg/p2p-hybrid-audit`, à maintenir avec le code.
Cet inventaire distingue le temps de simulation (secondes de jeu), le temps mural (secondes réelles) et l'horloge monotone utilisée uniquement pour mesurer des durées locales.

## Horloges de référence

| Source | Unité | Usage | Pause / restauration |
| --- | --- | --- | --- |
| `GameClock.now()` | secondes de jeu | Horloge injectée dans les commandes, les ticks, les échéances et les vues. | Le ratio `game_ratio` convertit les secondes murales en secondes de jeu. `restore(game_time)` recale l'origine monotone sans dérive rétroactive. `GameService._now()` impose en plus le maximum entre l'heure courante, `_last_game` et `meta.last_game`. |
| `time.time()` | epoch Unix, secondes réelles | Initialisation de l'époque et expiration des reçus idempotents. | Ne doit pas être rejoué comme une échéance de simulation. Les reçus expirent après `RETENTION_SECONDS` en temps mural. |
| `time.monotonic()` | secondes monotones réelles | Base de `GameClock`, limitation des logs d'erreur et mesures locales. | Non persistée comme temps de jeu ; une restauration recrée une origine monotone. |
| ordonnanceur `Coordinator.ticker` | secondes murales | Cadence d'appel du tick persistant (0,2 s). | La cadence n'est pas le delta métier : `tick_delta` est calculé avec `GameClock`. |
| `time.sleep(0)` | cession d'ordonnancement | Rend la main entre sessions dans `GameService.tick()`. | Aucun délai métier. |

## Échéances de session et infrastructure

| État / champ | Propriétaire | Unité | Comportement |
| --- | --- | --- | --- |
| `sessions.deadline` | `GameService` | secondes de jeu | Expiration du lobby/duel via `_expire(now)`. `lobby_duration` et `match_duration` sont ajoutées à `now`. |
| `members.ready_at` | `GameService` | secondes de jeu | Cooldown du duel ; comparé à `now`, incrémenté de `GameService.cooldown`. |
| `receipts` / `receipt_expiry.expires` | `command_journal` + `GameService.command()` | epoch Unix, secondes réelles | Rétention idempotente de 900 s via `time.time()`, indépendante de la simulation. |
| `runtime_presence.*.seen` | registre de présence | secondes réelles | Présence/expiration d'inactivité ; ne fait pas partie de l'état de simulation répliqué. |
| `_tick_errors`, `_view_errors` | `GameService` | secondes monotones réelles | Limitation des logs à une occurrence par minute ; pure infrastructure. |
| `LocalRateLimiter` | `local_state.py` | secondes monotones réelles | Fenêtre glissante de 60 s pour limiter les requêtes ; aucun timestamp n'est ajouté à l'état de simulation. |
| `_chat_cleanup_at`, `_chat_sent`, `chat_streams.seen` | `GameService` | secondes de jeu | Nettoyage, limitation d'envoi et expiration des flux de chat ; les durées réelles sont converties avec `GameClock.ratio`. |

## État d'aventure et combat

Les champs ci-dessous sont enregistrés dans `tutorials.data` et leurs échéances sont exprimées en secondes de jeu, car les fonctions les comparent à l'argument `now` injecté par le runtime.

| Domaine | Champs / échéances | Source principale | Pause / reprise |
| --- | --- | --- | --- |
| Action du joueur | `ready[player]`, `skill_ready[player][skill]`, `pace_ready_at` | `tutorial.py`, `tactics.py`, `fatigue.py` | Échéances persistées avec l'agrégat ; elles continuent à s'écouler lorsque l'horloge de jeu avance. |
| Incantations | `casting.started_at`, `casting.ends_at`, `skill_ready` des unités | `tutorial.py`, `tactics.py` | Fin déterminée par `ends_at <= now`; l'état est restauré avec l'agrégat. |
| Effets / altérations | `effect_at`, durée des effets, `stunned_until` | `tutorial.py`, `tactics.py`, `bleeding.py` | Durées et intervalles exprimés en temps de jeu ; les vues convertissent en secondes réelles avec le ratio. |
| Saignement | `bleeding[].next` | `bleeding.py` | Prochain dégât planifié en temps de jeu ; l'échéance est sauvegardée dans l'état du mob. |
| IA des mobs | `next_attack`, `next_move`, `next_call`, `search_until`, `calling_until`, `windup_until`, `next_brain` | `tutorial.py`, `fields.py`, `tactics.py` | Échéances persistées ; l'IA reprend selon le `now` courant après restauration. |
| Invocation / compagnons / unités | `next_move`, `next_attack`, `skill_ready`, `control_at`, `casting.ends_at` | `tactics.py` | Déplacements, compétences et contrôle utilisent la même horloge de jeu. |
| Régénération PV | `hp_regen.*.at`, `hp_regen.*.fraction` | `progression.py` | Intervalle de jeu défini par les règles ; le reliquat fractionnaire est conservé dans l'agrégat. |
| Régénération ressources | `resource_at`, `regen_fraction` | `progression.py` | Intervalle configuré en secondes réelles puis multiplié par le ratio ; le delta est reconverti en secondes réelles. |
| Fatigue / endurance | `fatigue[player].at`, `pace_ready_at`, `inn_until`, fractions | `fatigue.py` | Calcul par intervalles sur `now`; l'effort de trajet utilise les segments réellement parcourus et les pauses. |
| Combat / rencontres | `battle.started_at`, `encounter_number`, échéances des mobs | `tactics.py`, `fields.py` | Le timestamp de départ participe aussi à l'identité déterministe des mobs. |
| Cadavres / repop terrain | `fields.*.saved_at`, `spawn_manifest`, `arrive_at`, `spawn_sequence` | `fields.py`, `spawn_cycles.py` | Expiration et repop en temps de jeu ; `spawn_sequence` stabilise les identifiants de repop et n'est pas une échéance. |
| Voyage à pied | `transit.started_at`, `ready_at`, `remaining`, `segment`, `paused_at`, `next_encounter` | `tutorial.py`, `fields.py`, `fatigue.py` | Un trajet interrompu pose `paused_at`; à la reprise, le délai de pause est ajouté à `started_at` et `ready_at`. |
| Diligence | mêmes champs de transit, `mode='coach'` | `coaches.py`, `tutorial.py` | La fatigue exclut explicitement le transit en diligence. L'échéance reste une échéance de jeu. |
| Auberge | `inns.rooms.*.until`, `fatigue.*.inn_until` | `inns.py`, `fatigue.py` | Repos jusqu'à une échéance de jeu ; l'état est sauvegardé. |
| Monde vivant | `state.time`, `state.queue[*].at`, `starts_at`, `ends_at`, `arrives_at`, `since`, `fallback_at` | `living_world.py`, `guard_patrols.py` | Simulation déterministe par file d'événements ; `LivingWorldMixin` applique le facteur de vitesse au temps de jeu. Les échéances sont incluses dans le checkpoint `world_life`. |
| Patrouilles | `next_step`, `next_move`, `next_attack`, `next_heal`, `effect_at`, `lease_until`, `fallback_at` | `guard_patrols.py` | Les échéances métier utilisent le temps de jeu. Le bail de propriété du groupe empêche deux sessions de le faire avancer simultanément. |

## Règles de reprise confirmées par le code et les tests

- Le checkpoint de simulation versionné conserve `game_time`, l'agrégat complet et l'état RNG ; le restaurateur refuse les versions et sessions incompatibles.
- `GameClock.restore()` recale l'origine monotone sur le `game_time` restauré. `GameService._now()` interdit tout recul sous le dernier temps persisté.
- Les échéances métier sauvegardées dans `tutorials.data` et `world_life` sont donc interprétées dans la même échelle de temps après reprise.
- Les trajets à pied disposent d'une pause explicite via `paused_at`, puis décalent leurs échéances de la durée de pause.
- Les délais de présence, reçus idempotents et journaux d'erreur sont des délais d'infrastructure : ils ne doivent pas être convertis en échéances de simulation ni envoyés à un hôte joueur.
- Les vues préparent des valeurs dérivées à partir de `now`; elles ne constituent pas une horloge persistée séparée.

## Points non assimilés à une horloge de simulation

- `time.time()` pour la rétention des reçus et l'initialisation de l'époque.
- `time.monotonic()` pour les durées locales et la base monotone de `GameClock`.
- Les délais réseau, ICE/TURN, les timeouts Worker et les délais du navigateur : ils appartiennent au transport et seront spécifiés dans les phases 2 et 3.
- Le tick de 200 ms est une cadence d'ordonnancement, pas une durée métier fixe. Le delta réel est fourni par l'horloge.

## Limites de preuve

Cet inventaire recense les familles et champs de minuterie observés dans le graphe actif du tick et les commandes qui alimentent ces champs. Il ne prouve pas à lui seul la parité de chaque échéance après bascule d'autorité, la reprise d'un transport réseau ni le rejeu d'un journal de commandes. Ces preuves relèvent des tests de panne, de réplication et de reprise des phases 4 et 5.
