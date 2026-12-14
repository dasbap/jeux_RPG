# Inventaire des sources aléatoires du runtime

## RNG de simulation

- Algorithme : `SimulationRNG`, SplitMix64, version 1.
- Initialisation : SHA-256 de `jeux-rpg-simulation-v1:<session_id>`, tronqué à 64 bits.
- État : `version`, `algorithm`, `state`, stockés dans `party._simulation_rng` et dans le snapshot backend-only.
- Restauration : `SimulationRNG.from_state()` refuse les versions, algorithmes et types d'état inconnus.
- Injection : `GameService._session_random()` fournit la source à `SimulationEngine`, puis à `tutorial.advance`, `tactics`, `fields`, `mob_rules`, `bleeding` et `guard_patrols`.
- Les modules de simulation ne doivent pas importer `random`, `secrets` ou `uuid`, ni lire directement l'horloge murale. Ils reçoivent une source aléatoire et un `now` depuis le runtime.

## Hasard et identifiants d'infrastructure

| Source | Usage | Simulation |
| --- | --- | --- |
| `secrets.token_hex()`, `secrets.token_urlsafe()` | Identifiants de joueurs, jetons, invitations, jetons internes et reprise. | Non : identité/authentification uniquement. |
| `uuid.uuid4()` | Identifiants d'entrées de chat. | Non : identifiant d'infrastructure. |
| `datetime.now(UTC)` | Horodatage d'affichage des messages de chat. | Non : métadonnée de présentation. |
| `time.time()` | Époque de l'horloge et rétention des reçus idempotents. | Non : temps mural. |
| `time.monotonic()` | Base de `GameClock` et limitation des logs locaux. | Non : durée monotone locale. |

## Modules indirectement accessibles depuis le tick

L'audit des imports interdits couvre aussi les helpers appelés indirectement pendant `tutorial.advance`, et pas uniquement les modules qui reçoivent explicitement le RNG :

- `jeuxRPG/multiplayer/narrative.py`
- `jeuxRPG/multiplayer/npc_notes.py`
- `jeuxRPG/multiplayer/carrying.py`
- `jeuxRPG/multiplayer/achievements.py`
- `jeuxRPG/multiplayer/day_night.py`
- `jeuxRPG/multiplayer/encounters.py`

Les chemins contrôlés sont donc :
- `jeuxRPG/multiplayer/tutorial.py`
- `jeuxRPG/multiplayer/fields.py`
- `jeuxRPG/multiplayer/tactics.py`
- `jeuxRPG/multiplayer/bleeding.py`
- `jeuxRPG/multiplayer/guard_patrols.py`
- `jeuxRPG/multiplayer/mob_rules.py`
- `jeuxRPG/multiplayer/progression.py`
- `jeuxRPG/multiplayer/fatigue.py`
- `jeuxRPG/multiplayer/world.py`
- `jeuxRPG/multiplayer/living_world.py`
- `jeuxRPG/multiplayer/living_world_service.py`
- `jeuxRPG/multiplayer/living_world_catalog.py`
- `jeuxRPG/multiplayer/simulation_engine.py`
- `jeuxRPG/multiplayer/simulation_contracts.py`
- `jeuxRPG/multiplayer/simulation_rng.py`
- `jeuxRPG/multiplayer/narrative.py`
- `jeuxRPG/multiplayer/npc_notes.py`
- `jeuxRPG/multiplayer/carrying.py`
- `jeuxRPG/multiplayer/achievements.py`
- `jeuxRPG/multiplayer/day_night.py`
- `jeuxRPG/multiplayer/encounters.py`

Le test vérifie l'absence d'import direct de sources globales d'entropie et d'horloges dans chacun de ces modules.

## Contrats de test

- Deux instances initialisées avec le même identifiant de session produisent la même séquence.
- Un état RNG exporté puis restauré produit exactement le même flux futur.
- Une commande ou un tick rejoué avec le même état, le même temps et le même RNG doit produire les mêmes événements et le même état.
- Une source aléatoire injectée par un test est explicitement non persistante ; elle ne doit pas être confondue avec le RNG de production.

Références : `jeuxRPG/multiplayer/simulation_rng.py`, `service.py`, `simulation_engine.py`, `tutorial.py`, `tactics.py`, `fields.py`, `mob_rules.py`, `bleeding.py`, `guard_patrols.py`, `test/combat/test_simulation_replay.py`.
