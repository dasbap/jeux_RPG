"""Deterministic shared world. Scheduled events cost nothing between deadlines.

The same calendar is used online and during catch-up. Detailed positions are
derived from that calendar, never integrated in a separate, divergent simulation.
"""

import hashlib
import heapq
import json
import math
from .simulation_copy import clone_simulation_tree

from . import progression
from .living_world_catalog import fingerprint
from .living_world_persistence import WorldPersistencePort


def roll(seed, identity, upper):
    return (
        int.from_bytes(
            hashlib.sha256(f"{seed}:{identity}".encode()).digest()[:8], "big"
        )
        % upper
    )


def schedule(state, at, kind, entity, cycle):
    identifier = f"{kind}:{entity}:{cycle}"
    heapq.heappush(state["queue"], [at, identifier, kind, entity, cycle])


def record(state, at, identity, kind, town, message, limit):
    state["events"].append(
        {"id": identity, "at": at, "kind": kind, "town": town, "message": message}
    )
    state["events"] = state["events"][-limit:]


class WorldSimulation:
    def __init__(self, catalog):
        self.catalog = clone_simulation_tree(catalog)
        self.identity = fingerprint(catalog)
        self.rules = catalog["rules"]
        if any(type(value) is not int or value <= 0 for value in self.rules.values()):
            raise ValueError("Les échéances du monde doivent être des entiers positifs")
        if not math.isfinite(catalog["speed"]) or not 0 < catalog["speed"] <= 600:
            raise ValueError("Vitesse de simulation invalide")

    def create(self, origin, realm=1):
        if not math.isfinite(origin) or origin < 0:
            raise ValueError("Origine du monde invalide")
        state = {
            "version": 1,
            "catalog": self.identity,
            "realm": realm,
            "seed": f"{self.catalog['seed']}:{realm}",
            "origin": origin,
            "time": origin,
            "processed": 0,
            "queue": [],
            "towns": {},
            "patrols": {},
            "merchant": None,
            "reporters": {},
            "events": [],
        }
        for key in sorted(self.catalog["towns"]):
            state["towns"][key] = {
                "integrity": 100,
                "food": 60,
                "wood": 40,
                "stone": 30,
                "gold": 80,
                "guards": 12,
                "raid": None,
                "losses": 0,
                "goods": dict.fromkeys(self.catalog["goods"], 12),
            }
            schedule(state, origin + self.rules["economy_period"], "economy", key, 0)
            schedule(state, origin + self.rules["raid_period"], "raid_warning", key, 0)
        zones = {}
        for key, definition in self.catalog["maps"].items():
            zones.setdefault(definition["zone"], []).append(key)
        for zone, maps in sorted(zones.items(), key=lambda item: str(item[0])):
            for kind in ("guards", "monsters"):
                choices = [key for key in maps if self._patrol_allowed(kind, key)]
                if not choices:
                    continue
                key = f"{kind}:{zone}"
                state["patrols"][key] = {
                    "kind": kind,
                    "map": choices[0],
                    "since": origin,
                    "strength": 5 + roll(state["seed"], key, 6),
                }
                schedule(state, origin + self.rules["patrol_period"], "patrol", key, 0)
        for map_id, definition in self.catalog["maps"].items():
            if not definition.get("garrison") or definition["town"]:
                continue
            key = f"guards:{map_id}"
            state["patrols"][key] = {
                "kind": "guards",
                "map": map_id,
                "since": origin,
                "strength": 6,
            }
            schedule(state, origin + self.rules["patrol_period"], "patrol", key, 0)
        if state["towns"]:
            town = sorted(state["towns"])[0]
            state["merchant"] = {
                "id": "caravan",
                "name": "Léon, marchand itinérant",
                "town": town,
                "destination": town,
                "phase": "stationed",
                "since": origin,
                "arrives_at": origin,
                "stock": dict.fromkeys(self.catalog["goods"], 5),
                "gold": 200,
                "visits": 0,
            }
            schedule(
                state,
                origin + self.rules["merchant_stay"],
                "merchant_depart",
                "caravan",
                0,
            )
            routes = self.catalog.get("journeys", {})
            adventurer_towns = [
                key for key in sorted(state["towns"]) if routes.get(key)
            ]
            if adventurer_towns:
                state["reporters"]["adventurer"] = {
                    "town": adventurer_towns[0],
                    "destination": None,
                }
                schedule(
                    state,
                    origin + self.rules["merchant_stay"],
                    "adventurer_depart",
                    "adventurer",
                    0,
                )
            for town_id in sorted(state["towns"]):
                schedule(
                    state,
                    origin + self.rules["merchant_stay"],
                    "bard_tell",
                    town_id,
                    0,
                )
        return state

    def validate(self, state):
        if state.get("version") != 1 or state.get("catalog") != self.identity:
            raise ValueError("Le monde sauvegardé requiert une migration de catalogue")
        identifiers = [event[1] for event in state["queue"]]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Événement planifié en double")
        if any(
            not math.isfinite(event[0]) or event[0] < state["time"]
            for event in state["queue"]
        ):
            raise ValueError("Calendrier du monde invalide")

    def migrate_catalog(self, state, *, allow_unlisted=False):
        if state.get("catalog") == self.identity:
            return state
        listed = state.get("catalog") in self.catalog.get("previous_catalogs", [])
        if state.get("version") != 1 or not (listed or allow_unlisted):
            self.validate(state)
        updated = clone_simulation_tree(state)
        fresh = self.create(state["time"], state["realm"])
        self._merge_catalog_towns(updated, fresh, allow_additions=allow_unlisted)
        updated["catalog"] = self.identity
        for town in updated["towns"].values():
            town["goods"] = {
                key: town["goods"].get(key, 0) for key in self.catalog["goods"]
            }
        if updated.get("merchant"):
            stock = updated["merchant"]["stock"]
            updated["merchant"]["stock"] = {
                key: stock.get(key, 0) for key in self.catalog["goods"]
            }
        for key in set(updated["patrols"]) - set(fresh["patrols"]):
            del updated["patrols"][key]
        for key in fresh["patrols"].keys() - updated["patrols"].keys():
            updated["patrols"][key] = fresh["patrols"][key]
            schedule(
                updated, state["time"] + self.rules["patrol_period"], "patrol", key, 0
            )
        updated["queue"] = [
            event
            for event in updated["queue"]
            if event[2] != "patrol" or event[3] in updated["patrols"]
        ]
        heapq.heapify(updated["queue"])
        self.validate(updated)
        return self._repair_patrols(updated)

    def _merge_catalog_towns(self, state, fresh, *, allow_additions):
        current = state["towns"].keys()
        available = fresh["towns"].keys()
        added = available - current
        if current - available or (added and not allow_additions):
            raise ValueError(
                "La migration géographique ne peut pas remplacer les villes."
            )
        if not added:
            return
        state["towns"].update({key: fresh["towns"][key] for key in sorted(added)})
        state["queue"].extend(
            event
            for event in fresh["queue"]
            if event[3] in added and event[2] in {"economy", "raid_warning"}
        )
        if state.get("merchant") is None:
            state["merchant"] = fresh["merchant"]
            state["queue"].extend(
                event for event in fresh["queue"] if event[2] == "merchant_depart"
            )
        heapq.heapify(state["queue"])

    def _ensure_news_relays(self, state):
        queued = {(event[2], event[3]) for event in state["queue"]}
        missing_bards = [
            town for town in state["towns"] if ("bard_tell", town) not in queued
        ]
        reporter = state.get("reporters", {}).get("adventurer")
        has_adventurer_event = any(
            event[2] in {"adventurer_depart", "adventurer_arrive"}
            for event in state["queue"]
        )
        needs_adventurer = not reporter and not has_adventurer_event
        if not missing_bards and not needs_adventurer:
            return state
        updated = clone_simulation_tree(state)
        at = updated["time"] + self.rules["merchant_stay"]
        for town in missing_bards:
            schedule(updated, at, "bard_tell", town, 0)
        if needs_adventurer:
            routes = self.catalog.get("journeys", {})
            towns = [town for town in sorted(updated["towns"]) if routes.get(town)]
            if towns:
                updated.setdefault("reporters", {})["adventurer"] = {
                    "town": towns[0],
                    "destination": None,
                }
                schedule(updated, at, "adventurer_depart", "adventurer", 0)
        return updated

    def advance(self, state, target, budget=None):
        self.validate(state)
        if not math.isfinite(target) or target < 0:
            raise ValueError("Échéance du monde invalide")
        budget = self.rules["event_budget"] if budget is None else budget
        if type(budget) is not int or budget <= 0:
            raise ValueError("Budget de rattrapage invalide")
        original = state
        state = self._repair_patrols(state)
        state = self._ensure_news_relays(state)
        from . import fields
        from .guard_patrols import settle_offscreen

        world_now = target / self.catalog["speed"]
        for key, group in state["patrols"].items():
            squad = group.get("squad")
            if not squad or squad.get("lease_until", 0) > world_now:
                continue
            updated_group = clone_simulation_tree(group)
            definition = self.catalog["maps"].get(group["map"], {})
            preset = fields.MAPS.get(group["map"])
            if settle_offscreen(
                updated_group,
                world_now,
                definition.get("route"),
                preset,
            ):
                if state is original:
                    state = clone_simulation_tree(state)
                state["patrols"][key] = updated_group
        if not state["queue"] or state["queue"][0][0] > target:
            return state, 0
        updated = clone_simulation_tree(state)
        heapq.heapify(updated["queue"])
        processed = 0
        while (
            updated["queue"] and updated["queue"][0][0] <= target and processed < budget
        ):
            at, identity, kind, entity, cycle = heapq.heappop(updated["queue"])
            self._event(updated, at, identity, kind, entity, cycle)
            updated["time"] = at
            updated["processed"] += 1
            processed += 1
        return updated, processed

    def _patrol_allowed(self, kind, map_id):
        definition = self.catalog["maps"].get(map_id)
        return definition is not None and bool(
            definition.get("garrison", definition["town"])
        ) == (kind == "guards")

    def _repair_patrols(self, state):
        invalid = [
            key
            for key, group in state["patrols"].items()
            if not self._patrol_allowed(group["kind"], group["map"])
        ]
        if not invalid:
            return state
        updated = clone_simulation_tree(state)
        for key in invalid:
            group = updated["patrols"][key]
            allowed = [
                map_id
                for map_id in sorted(self.catalog["maps"])
                if self._patrol_allowed(group["kind"], map_id)
            ]
            home = [
                map_id
                for map_id in allowed
                if key == f"{group['kind']}:{self.catalog['maps'][map_id]['zone']}"
            ]
            if not allowed:
                raise ValueError(
                    "La patrouille ne dispose plus d'un territoire compatible."
                )
            group.update(map=(home or allowed)[0], since=state["time"])
        return updated

    def _event(self, state, at, identity, kind, entity, cycle):
        if kind == "economy":
            from .locality_economy import policy_for

            self._economy(state["towns"][entity], policy_for(entity))
            self._restock_fixed_merchants(state, entity)
            schedule(state, at + self.rules["economy_period"], kind, entity, cycle + 1)
        elif kind == "patrol":
            patrol = state["patrols"][entity]
            choices = [
                map_id
                for map_id in self.catalog["neighbours"].get(patrol["map"], [])
                if self._patrol_allowed(patrol["kind"], map_id)
            ]
            if (
                choices
                and not patrol.get("squad")
                and not self.catalog["maps"][patrol["map"]].get("garrison")
            ):
                patrol["map"] = choices[roll(state["seed"], identity, len(choices))]
            patrol["since"] = at
            schedule(state, at + self.rules["patrol_period"], kind, entity, cycle + 1)
        elif kind.startswith("raid_"):
            self._raid(state, at, identity, kind, entity, cycle)
        elif kind.startswith("merchant_"):
            self._merchant(state, at, identity, kind, entity, cycle)
        elif kind == "adventurer_depart":
            from . import world_news

            reporter = state.get("reporters", {}).get("adventurer")
            if reporter:
                source = reporter["town"]
                choices = sorted(self.catalog.get("journeys", {}).get(source, {}))
                if choices:
                    destination = choices[cycle % len(choices)]
                    route = self.catalog["journeys"][source][destination]
                    world_news.relay_depart(
                        state, "adventurer", source, self.rules["history_limit"]
                    )
                    reporter["destination"] = destination
                    schedule(
                        state,
                        at + route["duration"],
                        "adventurer_arrive",
                        "adventurer",
                        cycle,
                    )
        elif kind == "adventurer_arrive":
            from . import world_news

            reporter = state.get("reporters", {}).get("adventurer")
            if reporter and reporter.get("destination"):
                destination = reporter["destination"]
                world_news.relay_arrive(
                    state,
                    "adventurer",
                    destination,
                    at,
                    self.rules["history_limit"],
                )
                reporter.update(town=destination, destination=None)
                schedule(
                    state,
                    at + self.rules["merchant_stay"],
                    "adventurer_depart",
                    "adventurer",
                    cycle + 1,
                )
        elif kind == "bard_tell":
            from . import world_news

            world_news.bard_tell(state, entity, at, self.rules["history_limit"])
            schedule(
                state,
                at + self.rules["merchant_stay"],
                "bard_tell",
                entity,
                cycle + 1,
            )
        else:
            raise ValueError("Type d'événement inconnu")

    def _restock_fixed_merchants(self, state, entity):
        from .merchant_supply import restock_local_merchants

        restock_local_merchants(state, entity, self.catalog["goods"])

    def _economy(self, town, policy=None):
        from .locality_economy import produce, produce_goods

        if policy is None:
            policy = {
                "production": {"food": 6, "wood": 4, "stone": 2, "gold": 3},
                "goods": town["goods"],
            }
        produce(town, policy)
        if not town["raid"]:
            if town["integrity"] < 100 and town["wood"] >= 3 and town["stone"] >= 2:
                town["wood"] -= 3
                town["stone"] -= 2
                town["integrity"] = min(100, town["integrity"] + 5)
            if town["guards"] < 12 and town["food"] >= 2 and town["gold"] >= 2:
                town["food"] -= 2
                town["gold"] -= 2
                town["guards"] += 1
            produce_goods(town, policy["goods"])

    def _raid(self, state, at, identity, kind, entity, cycle):
        town = state["towns"][entity]
        name = self.catalog["towns"][entity]["name"]
        if kind == "raid_warning":
            schedule(state, at + self.rules["raid_period"], kind, entity, cycle + 1)
            if town["raid"] or (cycle and roll(state["seed"], identity, 100) >= 60):
                return
            town["raid"] = {
                "id": identity,
                "phase": "warning",
                "strength": 18 + roll(state["seed"], identity, 18),
                "support": 0,
                "starts_at": at + self.rules["raid_warning"],
                "ends_at": at
                + self.rules["raid_warning"]
                + self.rules["raid_duration"],
            }
            schedule(state, town["raid"]["starts_at"], "raid_start", entity, cycle)
            message = f"Des éclaireurs signalent une attaque vers {name}."
        elif kind == "raid_start":
            if not town["raid"]:
                raise ValueError("Attaque sans avertissement")
            town["raid"]["phase"] = "siege"
            schedule(state, town["raid"]["ends_at"], "raid_end", entity, cycle)
            message = f"Les gardes défendent {name}."
        else:
            raid = town["raid"]
            if not raid:
                raise ValueError("Résolution d'attaque déjà appliquée")
            defense = town["guards"] + raid["support"] + town["integrity"] // 20
            difference = raid["strength"] - defense
            if difference > 0:
                damage = min(35, 4 + difference * 2)
                town["integrity"] = max(0, town["integrity"] - damage)
                town["food"] = max(0, town["food"] - difference * 2)
                town["wood"] = max(0, town["wood"] - difference)
                town["guards"] = max(0, town["guards"] - max(1, difference // 3))
                town["losses"] += 1
                message = f"L'attaque de {name} laisse des dégâts ; les habitants préparent la reconstruction."
            else:
                message = f"Les défenseurs de {name} repoussent l'attaque."
            town["raid"] = None
        record(state, at, identity, kind, entity, message, self.rules["history_limit"])

    def _merchant(self, state, at, identity, kind, entity, cycle):
        merchant = state["merchant"]
        if kind == "merchant_depart":
            choices = sorted(self.catalog["journeys"].get(merchant["town"], {}))
            if not choices:
                schedule(
                    state, at + self.rules["merchant_stay"], kind, "caravan", cycle + 1
                )
                return
            target = choices[cycle % len(choices)]
            route = self.catalog["journeys"][merchant["town"]][target]
            from . import world_news

            world_news.depart(state, self.rules["history_limit"])
            merchant.update(
                phase="travelling",
                destination=target,
                since=at,
                arrives_at=at + route["duration"],
            )
            schedule(state, merchant["arrives_at"], "merchant_arrive", "caravan", cycle)
            return
        town_id = merchant["destination"]
        town = state["towns"][town_id]
        if town["raid"]:
            merchant["phase"] = "waiting"
            schedule(
                state, max(at + 1, town["raid"]["ends_at"] + 1), kind, "caravan", cycle
            )
            return
        from . import world_news

        world_news.arrive(state, town_id, at, self.rules["history_limit"])
        merchant.update(
            town=town_id, phase="stationed", since=at, visits=merchant["visits"] + 1
        )
        for key, definition in self.catalog["goods"].items():
            quantity = min(4, town["goods"][key], max(0, 30 - merchant["stock"][key]))
            price = max(1, definition["sell"])
            quantity = min(quantity, merchant["gold"] // price)
            merchant["stock"][key] += quantity
            merchant["gold"] -= quantity * price
            town["goods"][key] -= quantity
            town["gold"] += quantity * price
        schedule(
            state,
            at + self.rules["merchant_stay"],
            "merchant_depart",
            "caravan",
            cycle + 1,
        )
        record(
            state,
            at,
            identity,
            kind,
            town_id,
            f"La caravane arrive à {self.catalog['towns'][town_id]['name']}.",
            self.rules["history_limit"],
        )

    def catching_up(self, state, now):
        return bool(state["queue"] and state["queue"][0][0] <= now)

    def view(self, state, now, map_id=None):
        pending = self.catching_up(state, now)
        instant = state["time"] if pending else max(state["time"], now)
        # Ten position samples per real second; the persistent calendar is untouched.
        quantum = 0.1 * progression.RATIO * self.catalog["speed"]
        instant = max(
            state["origin"], state["time"], math.floor(instant / quantum) * quantum
        )
        towns = []
        for key, data in sorted(state["towns"].items()):
            town = {**self.catalog["towns"][key], **clone_simulation_tree(data)}
            town.pop("goods")
            town["status"] = (
                data["raid"]["phase"]
                if data["raid"]
                else "rebuilding"
                if data["integrity"] < 100
                else "peaceful"
            )
            town["price_percent"] = (
                100 + (100 - data["integrity"]) // 2 + max(0, 60 - data["food"])
            )
            if town["raid"]:
                raid = town["raid"]
                raid["progress"] = max(
                    0,
                    min(1, (instant - raid["starts_at"]) / self.rules["raid_duration"]),
                )
            towns.append(town)
        merchant = self._merchant_view(state, towns)
        patrols = [
            {
                "id": key,
                **{
                    name: clone_simulation_tree(value)
                    for name, value in group.items()
                    if name != "squad"
                },
                "mode": group.get("squad", {}).get("mode", "patrol"),
                "zone": self.catalog["maps"][group["map"]]["zone"],
            }
            for key, group in sorted(state["patrols"].items())
        ]
        nearby = self._nearby(state, instant, map_id, patrols, merchant)
        from . import world_news

        town_id = self.catalog["maps"].get(map_id, {}).get("settlement", map_id)
        return {
            "time": instant,
            "catching_up": pending,
            "towns": towns,
            "merchant": merchant,
            "patrols": patrols,
            "nearby": nearby,
            "events": clone_simulation_tree(state["events"][-12:]),
            "local_news": world_news.local_reports(state, town_id, 12)
            if town_id in state["towns"]
            else [],
        }

    def _merchant_view(self, state, towns):
        source = state["merchant"]
        if source is None:
            return {
                "name": "Aucune caravane",
                "location": None,
                "travelling": False,
                "stock": [],
            }
        town = next(item for item in towns if item["id"] == source["town"])
        offers = [
            {
                "id": key,
                "name": self.catalog["goods"][key]["name"],
                "quantity": quantity,
                "sell_price": self.catalog["goods"][key]["sell"],
                "sell_capacity": min(
                    max(0, 30 - quantity),
                    source["gold"] // self.catalog["goods"][key]["sell"],
                )
                if self.catalog["goods"][key]["sell"] > 0
                else 0,
                "unit_price": math.ceil(
                    self.catalog["goods"][key]["buy"] * town["price_percent"] / 100
                ),
            }
            for key, quantity in source["stock"].items()
        ]
        return {
            "id": "caravan",
            "name": source["name"],
            "town": source["town"] if source["phase"] == "stationed" else None,
            "location": town["name"] if source["phase"] == "stationed" else None,
            "destination": self.catalog["towns"][source["destination"]]["name"],
            "travelling": source["phase"] != "stationed",
            "phase": source["phase"],
            "stock": offers,
        }

    def _nearby(self, state, now, map_id, patrols, merchant):
        definition = self.catalog["maps"].get(map_id)
        if not definition:
            return []
        path = definition["route"]
        actors = []
        town = state["towns"].get(map_id)
        siege = bool(town and town["raid"] and town["raid"]["phase"] == "siege")
        for group in patrols:
            if group["map"] == map_id:
                from .guard_patrols import public_members

                members = public_members(
                    state["patrols"][group["id"]], definition["display_id"]
                )
                if members:
                    actors.extend(members)
                    continue
                elapsed = (now - group["since"]) / 3
                actors.append(
                    {
                        "id": group["id"],
                        "kind": group["kind"],
                        "name": "Patrouille de gardes"
                        if group["kind"] == "guards"
                        else "Groupe de monstres",
                        "activity": "défend la ville"
                        if siege and group["kind"] == "guards"
                        else "patrouille",
                        "position": route_position(path, elapsed),
                        "map": definition["display_id"],
                    }
                )
        if map_id in state["towns"]:
            raid = state["towns"][map_id]["raid"]
            if raid and raid["phase"] == "siege":
                progress = max(
                    0, min(1, (now - raid["starts_at"]) / self.rules["raid_duration"])
                )
                actors.append(
                    {
                        "id": raid["id"],
                        "kind": "raiders",
                        "name": "Assaillants",
                        "activity": "attaque la ville",
                        "position": route_position(
                            list(reversed(path)), progress * (len(path) - 1), loop=False
                        ),
                        "map": definition["display_id"],
                    }
                )
            for index in range(2):
                identity = f"resident:{map_id}:{index}"
                position, activity = resident_position(
                    path,
                    now - state["origin"],
                    state["seed"],
                    identity,
                    self.rules["npc_cycle"],
                )
                if siege:
                    position, activity = path[-1], "se met à l'abri"
                actors.append(
                    {
                        "id": identity,
                        "kind": "resident",
                        "name": f"Habitant {index + 1}",
                        "activity": activity,
                        "position": position,
                        "map": definition["display_id"],
                    }
                )
        if merchant.get("town") == map_id:
            actors.append(
                {
                    "id": "caravan",
                    "kind": "merchant",
                    "name": merchant["name"],
                    "activity": "commerce",
                    "position": path[0],
                    "map": definition["display_id"],
                }
            )
        return actors


def resident_position(path, elapsed, seed, identity, npc_cycle):
    """Pace follows street length, with short stops instead of microscopic steps."""
    speed = 0.8 / progression.RATIO
    walking = sum(math.dist(a, b) for a, b in zip(path, path[1:], strict=False)) / speed
    pause = min(npc_cycle / 4, 10 * progression.RATIO)
    period = 2 * (walking + pause)
    phase = (elapsed + roll(seed, identity, max(1, math.ceil(period)))) % period
    if phase < walking:
        return street_position(path, phase * speed), "rejoint son travail"
    if phase < walking + pause:
        return list(path[-1]), "travaille"
    if phase < 2 * walking + pause:
        return (
            street_position(list(reversed(path)), (phase - walking - pause) * speed),
            "rentre chez lui",
        )
    return list(path[0]), "se repose"


def street_position(path, distance):
    for start, end in zip(path, path[1:], strict=False):
        length = math.dist(start, end)
        if distance <= length and length:
            return [
                round(a + (b - a) * max(0, distance) / length, 3)
                for a, b in zip(start, end, strict=True)
            ]
        distance -= length
    return list(path[-1])


def route_position(path, distance, loop=True):
    if len(path) < 2:
        return list(path[0])
    length = len(path) - 1
    if loop:
        distance %= length * 2
        if distance > length:
            distance = length * 2 - distance
    distance = max(0, min(length, distance))
    index = min(length - 1, int(distance))
    fraction = distance - index
    return [
        round(
            path[index][axis] + (path[index + 1][axis] - path[index][axis]) * fraction,
            3,
        )
        for axis in (0, 1)
    ]


class LivingWorld:
    """Shared world simulation backed by an injected persistence port."""

    def __init__(
        self,
        catalog,
        *,
        allow_unlisted_catalog=False,
        store: WorldPersistencePort,
    ):
        self.store = store
        self.allow_unlisted_catalog = allow_unlisted_catalog
        self.simulation = WorldSimulation(catalog)
        self.speed = catalog["speed"]
        self.cache = {}

    def load(self, realm, now):
        raw = self.store.load(realm)
        if raw is None:
            state = self.simulation.create(now * self.speed, realm)
            self.save(realm, state)
            return state
        cached = self.cache.get(realm)
        if cached is None or cached[0] != raw:
            state = json.loads(raw)
            migrated = self.simulation.migrate_catalog(
                state, allow_unlisted=self.allow_unlisted_catalog
            )
            if migrated is not state:
                self.save(realm, migrated)
                raw = json.dumps(
                    migrated, sort_keys=True, separators=(",", ":"), allow_nan=False
                )
                state = migrated
            self.simulation.validate(state)
            self.cache[realm] = (raw, state)
        return self.cache[realm][1]

    def save(self, realm, state):
        raw = json.dumps(state, sort_keys=True, separators=(",", ":"), allow_nan=False)
        self.store.save(realm, raw)
        if (
            state.get("version") == 1
            and state.get("catalog") == self.simulation.identity
        ):
            self.cache[realm] = (raw, state)
        else:
            self.cache.pop(realm, None)

    def current(self, realm, now):
        cached = self.cache.get(realm)
        return cached[1] if cached is not None else self.load(realm, now)

    def advance(self, realm, now):
        state = self.load(realm, now)
        updated, count = self.simulation.advance(state, now * self.speed)
        if updated is not state:
            self.save(realm, updated)
        return updated

    def view(self, realm, now, map_id=None):
        state = self.advance(realm, now)
        return self.simulation.view(state, now * self.speed, map_id)
