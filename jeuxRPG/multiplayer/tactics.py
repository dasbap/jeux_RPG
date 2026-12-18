import json
import math
from functools import lru_cache
from heapq import heappop, heappush

from . import (
    achievements,
    content,
    day_night,
    forge,
    inns,
    lighting,
    mob_abilities,
    mob_rules,
    progression,
)
from .map_assets import read_catalog
from .simulation_copy import clone_simulation_tree

PRESETS = read_catalog("encounters")
PLAYER_VISION = content.WORLD["player_vision"]
GAMEPLAY = content.DATA["gameplay"]
SUMMON_VISION = GAMEPLAY["rules"]["combat"]["summon_vision"]
CALL_TIME = GAMEPLAY["rules"]["movement"]["call_seconds"]
SEARCH_TIME = GAMEPLAY["rules"]["movement"]["search_real_seconds"] * progression.RATIO
MOVE_TIME = GAMEPLAY["rules"]["movement"]["move_seconds"]
STEALTH_MOVE_TIME = GAMEPLAY["rules"]["movement"]["stealth_move_seconds"]
GOBLIN_MOVE_TIME = GAMEPLAY["rules"]["movement"]["mob_move_seconds"]
CONTROL_RULES = GAMEPLAY["summon_control"]
AI_RULES = GAMEPLAY["rules"]["ai"]


def distance(a, b):
    return math.dist(a, b)


def schedule_action(party, player, now):
    from . import fatigue

    party["ready"][player] = (
        now
        + progression.ACTION_SECONDS
        * progression.RATIO
        * fatigue.duration_factor(party, player)
    )


def walkable(preset, position):
    if isinstance(position, (list, tuple)) and any(type(v) is float for v in position):
        from .free_movement import fits

        return fits(preset, position)
    return (
        isinstance(position, (list, tuple))
        and len(position) == 2
        and all(type(v) is int for v in position)
        and 0 <= position[0] < preset["width"]
        and 0 <= position[1] < preset["height"]
        and (
            tuple(position) not in preset["cover"]
            if isinstance(preset["cover"], frozenset)
            else list(position) not in preset["cover"]
        )
        and list(position) not in preset.get("blocked", [])
    )


def valid_step(preset, source, destination):
    if not walkable(preset, destination):
        return False
    dx, dy = destination[0] - source[0], destination[1] - source[1]
    return max(abs(dx), abs(dy)) == 1 and (
        not dx
        or not dy
        or (
            walkable(preset, [source[0] + dx, source[1]])
            and walkable(preset, [source[0], source[1] + dy])
        )
    )


def step_time(source, destination, duration=MOVE_TIME, unit=None):
    return (
        duration
        * distance(source, destination)
        / max(
            1e-6,
            (unit or {}).get("carry_speed_factor", 1)
            * (unit or {}).get("fatigue_speed_factor", 1),
        )
    )


def path(preset, source, destination):
    from .free_movement import cell

    source, destination = cell(source), cell(destination)
    if not walkable(preset, destination):
        return None
    result = cached_path(
        preset["width"],
        preset["height"],
        tuple(tuple(point) for point in preset["cover"] + preset.get("blocked", [])),
        tuple(source),
        tuple(destination),
    )
    return None if result is None else [list(point) for point in result]


@lru_cache(maxsize=4096)
def path_coordinate(x, y):
    return x, y


@lru_cache(maxsize=128)
def cached_path(width, height, cover, source, destination):
    from array import array

    source, destination = tuple(source), tuple(destination)
    if not (0 <= source[0] < width and 0 <= source[1] < height):
        return None
    if not (0 <= destination[0] < width and 0 <= destination[1] < height):
        return None
    first = source[0] * height + source[1]
    goal = destination[0] * height + destination[1]
    blocked = bytearray(width * height)
    for x, y in cover:
        if 0 <= x < width and 0 <= y < height:
            blocked[x * height + y] = 1
    costs = array("d", [math.inf]) * (width * height)
    previous = array("i", [-1]) * (width * height)
    costs[first] = 0
    queue = [(0, first)]
    diagonal = math.dist((0, 0), (1, 1))
    while queue:
        cost, node = heappop(queue)
        if cost > costs[node]:
            continue
        if node == goal:
            route = []
            while node != first:
                route.append(path_coordinate(*divmod(node, height)))
                node = previous[node]
            return tuple(reversed(route))
        x, y = divmod(node, height)
        for dx, dy in (
            (1, 0),
            (-1, 0),
            (0, 1),
            (0, -1),
            (1, 1),
            (1, -1),
            (-1, 1),
            (-1, -1),
        ):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            point = nx * height + ny
            if blocked[point]:
                continue
            if dx and dy and (blocked[nx * height + y] or blocked[x * height + ny]):
                continue
            next_cost = cost + (diagonal if dx and dy else 1.0)
            if next_cost < costs[point]:
                costs[point] = next_cost
                previous[point] = node
                heappush(queue, (next_cost, point))
    return None


def sight(preset, source, target, target_obstacle=False):
    from .free_movement import cell

    x, y = cell(source)
    tx, ty = cell(target)
    dx, dy = abs(tx - x), abs(ty - y)
    sx, sy = 1 if x < tx else -1, 1 if y < ty else -1
    error = dx - dy
    while (x, y) != (tx, ty):
        twice = error * 2
        if twice > -dy:
            error -= dy
            x += sx
        if twice < dx:
            error += dx
            y += sy
        if [x, y] in preset["cover"] and not (target_obstacle and (x, y) == (tx, ty)):
            return False
    return True


def sees(preset, mob, unit, party=None):
    if unit.get("in_inn"):
        return False
    base = (
        AI_RULES["hidden_detection_range"]
        if unit.get("hidden")
        else AI_RULES["detection_range"]
    )
    if party is not None:
        return lighting.can_see(party, preset, mob, unit, base, limited=True)
    return distance(mob["position"], unit["position"]) <= base and sight(
        preset, mob["position"], unit["position"]
    )


def begin(party, now, origin):
    day_night.sync(party, now)
    from . import world

    zone = (
        "road"
        if party["position"] in world.ROAD_POINTS
        else world.zone_of(party["position"])
    )
    transit = party.get("transit") or {}
    road = next(
        (
            r
            for r in world.ROUTES
            if r["id"]
            in (transit.get("source"), transit.get("destination"), party["position"])
        ),
        None,
    )
    combat_map = road.get("combat_map") if road and origin == "travel" else None
    variant = str(1 + (party.get("encounter_number", 1) - 1) % 3)
    map_id = combat_map or party.get("field_map")
    if map_id:
        preset = PRESETS["field_" + map_id]
    elif zone + "_" + variant in PRESETS:
        preset = PRESETS[zone + "_" + variant]
    else:
        map_id = party["position"]
        if "field_" + map_id not in PRESETS:
            map_id = next(
                key for key in world.WORLD_MAP_DATA if world.zone_of(key) == zone
            )
        preset = PRESETS["field_" + map_id]
    players = {
        key: {
            "position": [1, 6 + index],
            "hidden": origin == "explore",
            "route": [],
            "next_move": now,
        }
        for index, key in enumerate(party["characters"])
    }
    occupied = []
    for unit in players.values():
        unit["position"] = free_position(preset, unit["position"], occupied)
        occupied.append(unit["position"])
    party["battle"] = {
        "preset": preset["id"],
        "players": players,
        "corpses": [],
        "origin": origin,
        "started_at": now,
        "next_brain": now,
        "terrain_version": preset.get("terrain_version", 1),
    }
    party["battle"].update(
        initial_mobs=len(party["mobs"]),
        initial_players=sum(
            c["stats"]["hp"]["current"] > 0 for c in party["characters"].values()
        ),
        higher_level=any(
            m["level"] > max(c["level"] for c in party["characters"].values())
            for m in party["mobs"]
        ),
        enemy_alerted=False,
        damage_received=False,
    )
    party["battle"]["level_difference"] = max(
        (
            m["level"] - max(c["level"] for c in party["characters"].values())
            for m in party["mobs"]
        ),
        default=0,
    )
    occupied = [u["position"] for u in players.values()]
    identifiers = [m["combat_id"] for m in party["mobs"]]
    for index, mob in enumerate(party["mobs"]):
        mob.update(
            position=[9 + index % 2, 2 + index],
            home=[9 + index % 2, 2 + index],
            state="patrol",
            target=None,
            last_known=None,
            search_until=None,
            next_move=now + GOBLIN_MOVE_TIME,
            next_call=now,
            calling_until=None,
            windup_until=None,
            known_dead=[],
            allies=[i for i in identifiers if i != mob["combat_id"]],
            intent="Patrouille",
            stunned_until=0,
        )
        if origin != "explore":
            mob["position"] = [4 + index % 2, 6 - index]
            mob["home"] = mob["position"][:]

        mob["position"] = free_position(preset, mob["position"], occupied)
        occupied.append(mob["position"])
        mob["home"] = mob["position"][:]
        mob["patrol_route"] = patrol_route(preset, index)
        mob["patrol_index"] = 0
    sync_summons(party, now)


def free_position(preset, wanted, occupied=()):
    if walkable(preset, wanted) and wanted not in occupied:
        return list(wanted)
    cells = [
        [x, y]
        for x in range(preset["width"])
        for y in range(preset["height"])
        if walkable(preset, [x, y]) and [x, y] not in occupied
    ]
    return min(cells, key=lambda p: (distance(p, wanted), p[1], p[0]))


def patrol_route(preset, index):
    wanted = ((8, 1), (12, 1), (12, 8), (8, 8), (4, 8), (4, 4))
    route = [free_position(preset, list(p)) for p in wanted]
    offset = index % len(route)
    return route[offset:] + route[:offset]


def cast_view(party, player, now):
    cast = party.get("battle") and party["battle"]["players"][player].get("casting")
    return (
        {
            "name": cast["skill_name"],
            "remaining_seconds": max(0, cast["ends_at"] - now) / progression.RATIO,
            "concentration": cast["concentration"],
        }
        if cast
        else None
    )


def complete_casts(party, now, random):
    from .service import GameError
    from .tutorial import execute_one, unpack

    if not party.get("battle"):
        return []
    messages = []
    for key, unit in party["battle"]["players"].items():
        cast = unit.get("casting")
        if not cast:
            continue
        actor = unpack(party["characters"][key])
        if not actor.is_alive() or actor.is_stunned():
            unit.pop("casting", None)
            messages.append(f"{actor.name} : incantation interrompue.")
        elif cast["ends_at"] <= now:
            unit.pop("casting", None)
            try:
                result, _ = execute_one(
                    party,
                    key,
                    "skill",
                    {"skill_name": cast["skill_name"], "target": cast["target"]},
                    now,
                    GameError,
                    random,
                    resolved=True,
                )
                messages.extend(result)
            except GameError:
                messages.append(
                    f"{actor.name} : {cast['skill_name']} annulé, cible devenue inaccessible."
                )
    return messages


def sync_summons(party, now):
    battle = party.get("battle")
    if not battle:
        return
    summons = battle.setdefault("summons", {})
    active = set()
    reserved = {
        i["id"]
        for data in party["characters"].values()
        for i in data["invocations"]
        if i["id"] != "-1"
    }
    occupied = [p["position"] for p in battle["players"].values()] + [
        m["position"] for m in party["mobs"]
    ]
    for owner, data in party["characters"].items():
        for index, invocation in enumerate(data["invocations"]):
            if invocation["id"] == "-1":
                sequence = battle.get("summon_sequence", 0)
                key = f"{owner}:summon:{sequence}"
                while key in summons or key in reserved:
                    sequence += 1
                    key = f"{owner}:summon:{sequence}"
                battle["summon_sequence"] = sequence + 1
                invocation["id"] = key
                reserved.add(key)
            key = invocation["id"]
            active.add(key)
            if key not in summons:
                summons[key] = {
                    "owner": owner,
                    "index": index,
                    "position": free_position(
                        PRESETS[battle["preset"]],
                        battle["players"][owner]["position"],
                        occupied,
                    ),
                    "next_move": now,
                    "next_attack": now,
                    "hidden": False,
                    "route": [],
                }
                occupied.append(summons[key]["position"])
            summons[key].update(
                index=index,
                class_name=invocation["class_name"],
                name=invocation["name"],
                hp=invocation["stats"]["hp"]["current"],
                max_hp=invocation["stats"]["hp"]["max"],
                stats=clone_simulation_tree(invocation["stats"]),
                energies=clone_simulation_tree(invocation["energies"]),
                effects=clone_simulation_tree(invocation["effects"]),
                control_cost=clone_simulation_tree(
                    CONTROL_RULES.get(
                        invocation["class_name"], {"energy": None, "per_second": 0}
                    )
                ),
            )
            from .tutorial import unpack

            actor = unpack(invocation)
            summons[key]["skills"] = [
                {
                    "name": skill.name,
                    "description": skill.description,
                    "cost": skill.energie_cost,
                    "energy": skill.energie_target.__name__,
                    "range": progression.attack_range(actor, skill),
                    "cast_seconds": progression.casting(skill)["seconds"],
                    "cooldown": max(
                        0, summons[key].get("skill_ready", {}).get(skill.name, 0) - now
                    )
                    / progression.RATIO,
                    "available": skill.can_afford(actor)
                    and summons[key].get("skill_ready", {}).get(skill.name, 0) <= now,
                    "type": skill.skill_type.name,
                }
                for skill in actor.skills.values()
            ]
    battle["summons"] = {key: unit for key, unit in summons.items() if key in active}


def follow_owner(preset, unit, owner, now):
    if (
        distance(unit["position"], owner["position"]) <= AI_RULES["summon_follow_range"]
        or unit.get("next_move", 0) > now
    ):
        return
    route = path(preset, unit["position"], owner["position"])
    if route:
        unit["next_move"] = now + step_time(unit["position"], route[0])
        unit["position"] = route[0]


def advance_companions(party, characters, preset, now):
    battle = party["battle"]
    companions = battle.setdefault("companions", {})
    for site in preset.get("sites", []):
        owner = site.get("owner")
        if owner == "leader":
            owner = next(iter(battle["players"]), None)
        if owner not in battle["players"] or not characters[owner].is_alive():
            continue
        key = site["id"]
        if key not in companions:
            companions[key] = {
                **clone_simulation_tree(site),
                "owner": owner,
                "next_move": now,
            }
        unit = companions[key]
        unit.setdefault("hp", site.get("hp", 20))
        unit.setdefault("max_hp", unit["hp"])
        unit.setdefault("route", [])
        unit["control_cost"] = {"energy": None, "per_second": 0}
        unit["energies"] = []
        if unit.get("controlled"):
            if unit["route"] and unit["next_move"] <= now:
                destination = unit["route"].pop(0)
                if walkable(preset, destination):
                    unit["position"] = destination
                unit["next_move"] = now + progression.ACTION_SECONDS * progression.RATIO
            continue
        follow_owner(preset, unit, battle["players"][owner], now)


def _defeated_summon_target(party, target, characters, now, random, messages):
    from .tutorial import pack, sync_mobs, unpack

    if not advance_boss_phase(target, messages):
        party["mobs"].remove(target)
        party["characters"] = {key: pack(c) for key, c in characters.items()}
        defeated(party, target, now, random, messages)
        for key, data in party["characters"].items():
            characters[key] = unpack(data)
    sync_mobs(party)


def advance_summons(party, characters, now, random, messages):
    from .tutorial import pack, unpack

    battle = party["battle"]
    preset = PRESETS[battle["preset"]]
    for summon_id, unit in battle.get("summons", {}).items():
        if not characters[unit["owner"]].is_alive():
            continue
        invocations = characters[unit["owner"]].invocations.get_all()
        if (
            unit["index"] >= len(invocations)
            or not invocations[unit["index"]].is_alive()
            or invocations[unit["index"]].is_stunned()
        ):
            continue
        invocation = invocations[unit["index"]]
        cast = unit.get("casting")
        if cast:
            if cast["ends_at"] > now:
                continue
            unit.pop("casting", None)
            skill = invocation.skills.get(cast["skill_name"])
            target = next(
                (mob for mob in party["mobs"] if mob["combat_id"] == cast["target"]),
                None,
            )
            if (
                not target
                or not visible(party, unit["owner"], target)
                or distance(unit["position"], target["position"])
                > progression.attack_range(invocation, skill)
                or not sight(preset, unit["position"], target["position"])
            ):
                messages.append(
                    f"{invocation.name} : cible perdue pendant l’incantation."
                )
                continue
            enemy = unpack(target)
            enemy.drop_xp = lambda killer: ""
            invocation.get_energie(
                skill.energie_target
            ).current_value += skill.energie_cost
            skill.current_cooldown = 0
            progression.scale_skill(invocation, skill)
            success, _ = invocation.use_skill(skill.name, enemy)
            target.update(pack(enemy))
            if success:
                from .combat_visuals import emit

                emit(
                    party,
                    summon_id,
                    target["combat_id"],
                    now,
                    "skill",
                    skill.skill_type.name,
                    skill.name,
                    progression.attack_range(invocation, skill),
                )
                damaged(party, target, summon_id, now)
                messages.append(f"{invocation.name} utilise {skill.name}.")
                if not enemy.is_alive():
                    _defeated_summon_target(
                        party, target, characters, now, random, messages
                    )
            continue
        if unit.get("controlled"):
            order = unit.get("order", {"type": "hold"})
            if order["type"] == "move":
                if unit["route"] and unit["next_move"] <= now:
                    unit["position"] = unit["route"].pop(0)
                    unit["next_move"] = now + (
                        step_time(unit["position"], unit["route"][0], unit=unit)
                        if unit["route"]
                        else MOVE_TIME
                    )
                continue
            if order["type"] != "attack":
                continue
            candidates = [
                mob
                for mob in party["mobs"]
                if mob["combat_id"] == order["target"]
                and visible(party, unit["owner"], mob)
            ]
        else:
            candidates = [
                mob
                for mob in party["mobs"]
                if mob_rules.is_hostile(mob)
                and distance(unit["position"], mob["position"]) <= SUMMON_VISION
                and sight(preset, unit["position"], mob["position"])
            ]
        if not candidates:
            if not unit.get("controlled"):
                follow_owner(preset, unit, battle["players"][unit["owner"]], now)
            continue
        target = min(
            candidates,
            key=lambda m: (
                distance(unit["position"], m["position"]),
                m["stats"]["hp"]["current"],
                m["combat_id"],
            ),
        )
        if distance(unit["position"], target["position"]) <= AI_RULES[
            "melee_range"
        ] and sight(preset, unit["position"], target["position"]):
            if unit["next_attack"] > now:
                continue
            enemy = unpack(target)
            enemy.drop_xp = lambda killer: ""
            before_hp = enemy.hp.current_value
            enemy.lose_hp(invocation, progression.simple_damage(invocation))
            target.update(pack(enemy))
            from .combat_visuals import emit

            emit(
                party,
                summon_id,
                target["combat_id"],
                now,
                amount=before_hp - enemy.hp.current_value,
            )
            damaged(party, target, summon_id, now)
            unit["next_attack"] = (
                now + AI_RULES["summon_attack_seconds"] * progression.RATIO
            )
            messages.append(
                f"{invocation.name} termine son attaque contre {target['name']} : {max(0, before_hp - enemy.hp.current_value)} dégâts."
            )
            if not enemy.is_alive():
                _defeated_summon_target(
                    party, target, characters, now, random, messages
                )
        elif unit["next_move"] <= now:
            route = path(preset, unit["position"], target["position"])
            if route:
                unit["next_move"] = now + step_time(unit["position"], route[0])
                unit["position"] = route[0]


def advance_boss_phase(mob, messages):
    phases = mob.get("phases", [])
    index = mob.get("phase_index", 0)
    if index >= len(phases):
        return False
    phase = phases[index]
    mob["phase_index"] = index + 1
    maximum = max(
        1,
        round(
            mob.get("phase_base_hp", mob["stats"]["hp"]["max"]) * phase["hp_multiplier"]
        ),
    )
    mob["stats"]["hp"].update(max=maximum, current=maximum)
    mob["attack_damage"] = max(
        0,
        round(
            mob.get("phase_base_damage", mob.get("attack_damage", 0))
            * phase["damage_multiplier"]
        ),
    )
    mob["name"] = f"{mob.get('base_name', mob['name'])} · {phase['name']}"
    mob["phase_name"] = phase["name"]
    mob["effects"] = []
    mob["bleeding"] = []
    mob["stunned_until"] = 0
    mob["calling_until"] = None
    mob["windup_until"] = None
    mob.pop("ability_cast", None)
    mob["intent"] = f"Phase {index + 2} · {phase['name']}"
    messages.append(f"{mob['name']} entre dans une nouvelle phase.")
    return True


def release_control(unit):
    unit.update(controlled=False, order=None, route=[])


def charge_control(party, characters, now, messages):
    for owner, character in characters.items():
        units = [
            u
            for u in party["battle"].get("summons", {}).values()
            if u["owner"] == owner and u.get("controlled")
        ]
        if not units:
            continue
        totals = {}
        for unit in units:
            cost = unit["control_cost"]
            if cost["per_second"]:
                elapsed = max(0, now - unit.get("control_at", now)) / progression.RATIO
                totals[cost["energy"]] = (
                    totals.get(cost["energy"], 0) + elapsed * cost["per_second"]
                )
            unit["control_at"] = now
        energies = {type(e).__name__: e for e in character.energie}
        credits = party.setdefault("control_credit", {}).setdefault(owner, {})
        fees = {
            key: max(0, math.ceil(amount - credits.get(key, 0) - 1e-9))
            for key, amount in totals.items()
        }
        exhausted = (
            not character.is_alive()
            or character.is_stunned()
            or any(
                key not in energies or energies[key].current_value < fee
                for key, fee in fees.items()
            )
        )
        for key, amount in totals.items():
            if key in energies:
                paid = min(energies[key].current_value, fees[key])
                energies[key].current_value -= paid
                credits[key] = max(0, round(credits.get(key, 0) + paid - amount, 6))
        if exhausted:
            for unit in units:
                release_control(unit)
            messages.append(
                f"{character.name} : contrôle interrompu, les alliés reprennent leur autonomie."
            )


def _control_units(party, player, params, now, error, units, characters):
    from .tutorial import pack

    battle = party["battle"]
    ids = params["units"]
    charge_control(party, characters, now, [])
    energy = {type(e).__name__: e.current_value for e in characters[player].energie}
    if any(
        u["control_cost"]["per_second"]
        and energy.get(u["control_cost"]["energy"], 0) <= 0
        and party.get("control_credit", {})
        .get(player, {})
        .get(u["control_cost"]["energy"], 0)
        <= 0
        for u in units
    ):
        raise error(
            "control_energy", "Énergie insuffisante pour prendre le contrôle.", 409
        )
    for key, unit in {**battle["summons"], **battle.get("companions", {})}.items():
        if unit["owner"] != player:
            continue
        if key in ids:
            if not unit.get("controlled"):
                unit.update(
                    controlled=True,
                    order={"type": "hold"},
                    route=[],
                    control_at=now,
                )
        else:
            release_control(unit)
    party["characters"] = {key: pack(c) for key, c in characters.items()}
    return ["Contrôle des alliés mis à jour."]


def _unit_skill(party, player, params, now, error, units, characters):
    from .tutorial import pack

    battle = party["battle"]
    if len(units) != 1:
        raise error(
            "invalid_units", "Une compétence exige une seule invocation contrôlée."
        )
    unit = units[0]
    if "index" not in unit:
        raise error(
            "invalid_units", "Ce suiveur ne possède pas de compétence de combat."
        )
    invocation = characters[player].invocations.get_all()[unit["index"]]
    skill = (
        invocation.skills.get(params["skill_name"])
        if isinstance(params["skill_name"], str)
        else None
    )
    enemy = next(
        (mob for mob in party["mobs"] if mob["combat_id"] == params["target"]), None
    )
    if not skill or skill.skill_type.name != "DAMAGE":
        raise error("unknown_skill", "Compétence offensive non acquise.")
    if (
        unit.get("casting")
        or invocation.is_stunned()
        or unit.get("skill_ready", {}).get(skill.name, 0) > now
        or not skill.can_afford(invocation)
    ):
        raise error(
            "skill_unavailable", "Énergie, incantation ou délai insuffisant.", 409
        )
    if (
        not enemy
        or not visible(party, player, enemy)
        or distance(unit["position"], enemy["position"])
        > progression.attack_range(invocation, skill)
        or not sight(PRESETS[battle["preset"]], unit["position"], enemy["position"])
    ):
        raise error("out_of_range", "Cible invisible, masquée ou hors de portée.", 409)
    charge_control(party, characters, now, [])
    if not unit.get("controlled"):
        raise error("control_energy", "Le contrôle a expiré.", 409)
    timing = progression.casting(skill)
    invocation.consume_energie(skill.energie_cost, skill.energie_target)
    unit.update(
        route=[],
        order={"type": "hold"},
        casting={
            "skill_name": skill.name,
            "target": enemy["combat_id"],
            "ends_at": now + timing["seconds"] * progression.RATIO,
            "concentration": timing["concentration"],
        },
    )
    unit.setdefault("skill_ready", {})[skill.name] = (
        unit["casting"]["ends_at"] + skill.cooldown * progression.RATIO
    )
    from .combat_visuals import emit

    emit(
        party,
        params["units"][0],
        enemy["combat_id"],
        now,
        "cast",
        skill.skill_type.name,
        skill.name,
        progression.attack_range(invocation, skill),
        duration=timing["seconds"],
    )
    party["characters"] = {key: pack(c) for key, c in characters.items()}
    schedule_action(party, player, now)
    return [f"{invocation.name} commence {skill.name}."]


def _validate_unit_routes(party, ids, units, target, routes, params, error):
    preset = PRESETS[party["battle"]["preset"]]
    if not walkable(preset, target) or set(routes) != set(ids):
        raise error("invalid_path", "Destination ou chemins invalides.")
    for key, unit in zip(ids, units, strict=True):
        route = routes[key]
        if (
            isinstance(route, list)
            and len(route) <= preset["width"] * preset["height"]
            and params.get("encounter") is not None
            and unit["position"] in route
            and all(walkable(preset, point) for point in route)
        ):
            route = route[route.index(unit["position"]) + 1 :]
            routes = {**routes, key: route}
        if (
            not isinstance(route, list)
            or len(route) > preset["width"] * preset["height"]
            or (route[-1] if route else unit["position"]) != target
        ):
            raise error("invalid_path", "Chemin d’allié invalide.")
        previous = unit["position"]
        for point in route:
            if not valid_step(preset, previous, point):
                raise error(
                    "invalid_path", "Chemin d’allié bloqué ou vitesse impossible."
                )
            previous = point
    return routes


def require_combat_units(units, error):
    if any("index" not in unit for unit in units):
        raise error("invalid_order", "Les suiveurs civils ne peuvent pas attaquer.")


def control(party, player, action, params, now, error):
    from .tutorial import pack, unpack

    battle = party.get("battle")
    if not battle:
        raise error("not_fighting", "Aucun champ de bataille actif.", 409)
    sync_summons(party, now)
    characters = {key: unpack(data) for key, data in party["characters"].items()}
    advance_companions(party, characters, PRESETS[battle["preset"]], now)
    allies = {**battle["summons"], **battle.get("companions", {})}
    ids = params["units"]
    if (
        not isinstance(ids, list)
        or len(ids) > len(allies)
        or any(not isinstance(key, str) for key in ids)
        or len(set(ids)) != len(ids)
    ):
        raise error("invalid_units", "Sélection d’alliés invalide.")
    units = [allies.get(key) for key in ids]
    if any(not unit or unit["owner"] != player or unit["hp"] <= 0 for unit in units):
        raise error(
            "forbidden_unit", "Vous ne pouvez contrôler que vos alliés vivants.", 403
        )
    unpack(party["characters"][player])
    if ids:
        ready(
            party,
            player,
            now,
            error,
            redirect=action == "unit_order" and params.get("order") == "move",
        )
    characters = {key: unpack(data) for key, data in party["characters"].items()}
    if action == "control_units":
        return _control_units(party, player, params, now, error, units, characters)
    if not ids or any(not u.get("controlled") for u in units):
        raise error(
            "not_controlled",
            "Prenez le contrôle des alliés avant de leur donner un ordre.",
            409,
        )
    if action == "unit_skill" and any("index" not in unit for unit in units):
        raise error(
            "invalid_units", "Ce suiveur ne possède pas de compétence de combat."
        )
    if action == "unit_skill":
        return _unit_skill(party, player, params, now, error, units, characters)
    if any(unit.get("casting") for unit in units):
        raise error(
            "casting", "L’invocation est immobilisée pendant son incantation.", 409
        )
    order, target, routes = params["order"], params["target"], params["paths"]
    if (
        not isinstance(order, str)
        or order not in ("move", "attack", "hold")
        or not isinstance(routes, dict)
    ):
        raise error("invalid_order", "Ordre invalide.")
    if order == "move":
        routes = _validate_unit_routes(party, ids, units, target, routes, params, error)
    elif order == "attack":
        require_combat_units(units, error)
        enemy = (
            next((m for m in party["mobs"] if m["combat_id"] == target), None)
            if isinstance(target, str)
            else None
        )
        if not enemy or not visible(party, player, enemy):
            raise error(
                "invisible_target",
                "Cet ennemi n’est pas visible pour votre groupe.",
                409,
            )
        if routes:
            raise error(
                "invalid_order", "L’attaque ne reçoit pas de chemins du client."
            )
    elif target is not None or routes:
        raise error("invalid_order", "L’attente ne reçoit pas de cible ni de chemins.")
    charge_control(party, characters, now, [])
    if any(not unit.get("controlled") for unit in units):
        raise error("control_energy", "Le contrôle a expiré faute d’énergie.", 409)
    party["characters"] = {key: pack(c) for key, c in characters.items()}
    for key, unit in zip(ids, units, strict=True):
        old_route = unit["route"]
        unit["order"] = {"type": order, "target": clone_simulation_tree(target)}
        unit["route"] = clone_simulation_tree(routes.get(key, []))
        if unit["route"]:
            duration = step_time(unit["position"], unit["route"][0], unit=unit)
            unit["next_move"] = now + (
                max(0, unit["next_move"] - now)
                * duration
                / step_time(unit["position"], old_route[0])
                if old_route
                else duration
            )
    if order != "move":
        schedule_action(party, player, now)
    return [f"Ordre {order} transmis à {len(ids)} allié(s)."]


def vision_observers(party):
    battle = party.get("battle")
    if not battle:
        return []
    preset = PRESETS[battle["preset"]]
    observers = [
        (unit, day_night.radius(party, PLAYER_VISION, preset))
        for key, unit in battle["players"].items()
        if party["characters"][key]["stats"]["hp"]["current"] > 0
    ]
    observers.extend(
        (unit, day_night.radius(party, SUMMON_VISION, preset))
        for unit in battle.get("summons", {}).values()
        if unit["hp"] > 0
        and party["characters"][unit["owner"]]["stats"]["hp"]["current"] > 0
    )
    return observers


def vision_cells(party):
    from .free_movement import cell

    battle = party["battle"]
    preset = PRESETS[battle["preset"]]
    positions = [
        [
            cell(unit["position"]),
            radius,
            PLAYER_VISION if unit in battle["players"].values() else SUMMON_VISION,
        ]
        for unit, radius in vision_observers(party)
    ]
    lights = lighting.sources(party, preset)
    signature = [
        preset["id"],
        preset["width"],
        preset["height"],
        positions,
        lights,
        [point[:] for point in preset["cover"]],
    ]
    if battle.get("vision_positions") == signature:
        return battle["visible_cells"]
    cells = set()
    for (x, y), normal, base in positions:
        radius = max(normal, base) if lights else normal
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                if (
                    dx * dx + dy * dy <= radius * radius
                    and 0 <= x + dx < preset["width"]
                    and 0 <= y + dy < preset["height"]
                    and (
                        not party.get("environment", {}).get("enabled")
                        or lighting.can_see(
                            party,
                            preset,
                            {"position": [x, y]},
                            {"position": [x + dx, y + dy]},
                            base,
                            lights,
                            terrain=True,
                        )
                    )
                ):
                    cells.add((x + dx, y + dy))
    battle["visible_cells"] = [list(p) for p in sorted(cells)]
    battle["vision_positions"] = signature
    return battle["visible_cells"]


def visible(party, player, mob):
    battle = party.get("battle")
    if not battle or player not in battle["players"]:
        return False
    return any(
        lighting.can_see(
            party,
            PRESETS[battle["preset"]],
            unit,
            mob,
            PLAYER_VISION if unit in battle["players"].values() else SUMMON_VISION,
        )
        for unit, radius in vision_observers(party)
    )


def unalerted_allies(party, mob):
    return [
        ally
        for ally in party["mobs"]
        if ally is not mob
        and mob_rules.is_hostile(ally)
        and ally["combat_id"] in mob["allies"]
        and not ally.get("alerted", False)
        and distance(ally["position"], mob["position"]) < AI_RULES["ally_call_range"]
    ]


def exit_cell(party):
    preset = PRESETS[party["battle"]["preset"]]
    return (
        preset["exits"][0]["position"]
        if party.get("field_map")
        else [0, preset["height"] // 2]
    )


def leave_field(party):
    fleeing = any(mob_rules.is_hostile(mob) for mob in party["mobs"])
    if fleeing and party["combat_step"] == "first_fight":
        party["step"] = "clearing"
    party.update(battle=None, mobs=[], mob=None)
    return [
        "Le groupe quitte le champ de bataille par la sortie"
        + (" et fuit les ennemis restants." if fleeing else ".")
    ]


def view(party, now, player=None):
    day_night.sync(party, now)
    battle = party.get("battle")
    if not battle:
        return None
    preset = PRESETS[battle["preset"]]
    if party.get("environment", {}).get("enabled"):
        vision_cells(party)
    result = {
        **clone_simulation_tree(battle),
        "map": json.loads(json.dumps(preset, separators=(",", ":"))),
        "hostiles_alive": sum(mob_rules.is_hostile(mob) for mob in party["mobs"]),
        "exit": exit_cell(party),
        "environment": day_night.view(party, preset, PLAYER_VISION),
    }
    if party.get("field_map"):
        from .world import WORLD_MAP_DATA
        from .zone_navigation import passages

        if party["field_map"] in WORLD_MAP_DATA:
            crossings = {
                tuple(p["position"]): p
                for p in passages(WORLD_MAP_DATA, party["field_map"])
            }
            for gate in result["map"].get("exits", []):
                crossing = crossings.get(tuple(gate["position"]))
                gate["changes_zone"] = bool(crossing)
                if crossing:
                    gate["destination_zone_name"] = crossing["zone_name"]
    result["corpse_interact_range"] = AI_RULES["corpse_interact_range"]
    result["light_sources"] = [
        light
        for light in lighting.sources(party, preset)
        if player is None or visible(party, player, light)
    ]
    result["torches"] = clone_simulation_tree(lighting.states(party, preset))
    result["map"]["lit_torches"] = [
        light["position"]
        for light in result["light_sources"]
        if light["kind"] == "torch" and not light.get("carrier")
    ]
    result["movement_model"] = "continuous-v1"
    from .free_movement import ATTACK_SLOW_FACTOR

    result["motion_rules"] = {
        "ratio": progression.RATIO,
        "speed": 1 / MOVE_TIME,
        "stealth_speed": 1 / STEALTH_MOVE_TIME,
        "attack_factor": ATTACK_SLOW_FACTOR,
    }
    from .combat_visuals import public

    result["visual_events"] = public(party, player, now)
    result["visual_now"] = now
    result["map"]["sites"] = [
        site for site in result["map"].get("sites", []) if not site.get("owner")
    ] + list(result.get("companions", {}).values())
    result.pop("arrivals", None)
    result.pop("explored_positions", None)
    result.pop("vision_positions", None)
    if party.get("environment", {}).get("enabled") and player is not None:
        result["corpses"] = [c for c in result["corpses"] if visible(party, player, c)]
    if not party.get("environment", {}).get("enabled"):
        result.pop("visible_cells", None)
    for key, unit in result["players"].items():
        from . import carrying, fatigue

        unit["carry_speed_factor"] = (
            carrying.speed_factor(party, key) if key in party["characters"] else 1
        )
        if fatigue.settings() and key in party["characters"]:
            unit["fatigue_speed_factor"] = fatigue.speed_factor(party, key)
        unit["can_hide"] = can_hide(party, key)
        unit["detected"] = any(mob.get("target") == key for mob in party["mobs"])
    result["intents"] = [
        {
            "id": mob["combat_id"],
            "name": mob["name"],
            "action": mob["intent"],
            "remaining_seconds": max(
                0,
                (
                    mob.get("ability_cast", {}).get("ends_at")
                    or mob.get("calling_until")
                    or mob.get("windup_until")
                    or mob.get("next_attack", now)
                )
                - now,
            )
            / progression.RATIO,
        }
        for mob in party["mobs"]
        if player is None or visible(party, player, mob)
    ]
    return result


def allowed(party, player, target, attack_range):
    battle = party.get("battle")
    if not battle or player not in battle["players"]:
        return False
    if attack_range == 0 and target != player:
        return False
    unit = battle["players"][player]
    enemy = next((m for m in party["mobs"] if m["combat_id"] == target), None)
    other = enemy or battle["players"].get(target)
    return bool(
        other
        and (enemy is None or visible(party, player, enemy))
        and distance(unit["position"], other["position"]) <= attack_range
        and sight(PRESETS[battle["preset"]], unit["position"], other["position"])
    )


def can_hide(party, player, position=None, retaining=False):
    battle = party.get("battle")
    if not battle:
        return False
    unit = {**battle["players"][player]}
    if position is not None:
        unit["position"] = position
    preset = PRESETS[battle["preset"]]
    if not any(
        distance(unit["position"], cover) <= AI_RULES["cover_range"]
        for cover in preset["cover"]
    ):
        return False
    return not any(
        (sees(preset, mob, {**unit, "hidden": retaining}, party))
        or (
            mob.get("state") in ("chase", "search")
            and mob.get("last_known") == unit["position"]
        )
        for mob in party["mobs"]
        if mob_rules.is_hostile(mob)
    )


def ready(party, player, now, error, redirect=False, moving_cast=False):
    from . import carrying, fatigue

    carrying.sync(party, now)
    if fatigue.settings():
        fatigue.sync_unit(party, player)
    from .tutorial import unpack

    actor = unpack(party["characters"][player])
    if not actor.is_alive() or actor.is_stunned():
        raise error(
            "stunned" if actor.is_stunned() else "defeated",
            "Votre personnage ne peut pas agir.",
            409,
        )
    if party["ready"][player] > now and not redirect:
        raise error(
            "cooldown",
            f"Attendez la fin du délai de {progression.ACTION_SECONDS:g} seconde(s).",
            409,
        )
    if (
        not moving_cast
        and party.get("battle")
        and party["battle"]["players"][player].get("casting")
    ):
        raise error("casting", "Votre incantation vous immobilise jusqu’à sa fin.", 409)
    return actor


def _battle_move(party, player, params, now, error, actor):
    if party["battle"]["players"][player].get("carry_speed_factor", 1) == 0:
        raise error(
            "overloaded",
            "La charge portée vous empêche de marcher. Allégez votre sac.",
            409,
        )
    unit = party["battle"]["players"][player]
    preset = PRESETS[party["battle"]["preset"]]
    destination = [params["x"], params["y"]]
    route = params["path"]
    if (
        not walkable(preset, destination)
        or not isinstance(route, list)
        or len(route) > preset["width"] * preset["height"]
        or not route
        or route[-1] != destination
    ):
        raise error("invalid_path", "Trajet invalide.")
    if (
        params.get("encounter") is not None
        and unit["position"] in route
        and all(walkable(preset, point) for point in route)
    ):
        route = route[route.index(unit["position"]) + 1 :]
    previous = unit["position"]
    for point in route:
        if not valid_step(preset, previous, point):
            raise error("invalid_path", "Trajet bloqué ou vitesse impossible.")
        previous = point
    moving = bool(unit["route"])
    previous_duration = (
        step_time(unit["position"], unit["route"][0], unit=unit)
        if moving
        else MOVE_TIME
    )
    unit["route"] = clone_simulation_tree(route)
    if moving and route:
        unit["next_move"] = (
            now
            + max(0, unit["next_move"] - now)
            * step_time(unit["position"], route[0], unit=unit)
            / previous_duration
        )
    if not moving:
        unit["next_move"] = now + (
            step_time(
                unit["position"],
                route[0],
                STEALTH_MOVE_TIME
                if unit.get("hidden")
                and can_hide(party, player, route[0], retaining=True)
                else MOVE_TIME,
                unit=unit,
            )
            if route
            else MOVE_TIME
        )
    messages = [f"{actor.name} se déplace sur le champ de bataille."]
    return messages


def execute(party, player, action, params, now, error):
    battle = party.get("battle")
    if not battle:
        raise error("not_fighting", "Aucun champ de bataille actif.", 409)
    if action == "stop_move":
        from .free_movement import report_player_position, stop

        if "position" in params:
            actor = ready(party, player, now, error, redirect=True, moving_cast=True)
            accepted = report_player_position(
                party,
                player,
                actor,
                params["position"],
                now,
                error,
                params.get("position_seq"),
            )
            if not accepted:
                return []
        stop(battle["players"][player], now)
        return []
    if action in ("move_axis", "walk"):
        from .free_movement import command

        return command(party, player, action, params, now, error)
    actor = ready(
        party, player, now, error, redirect=action in ("battle_move", "leave_battle")
    )
    if action == "harvest":
        from .free_movement import report_attack_position

        report_attack_position(party, player, params, actor, now, error)
    unit = battle["players"][player]
    preset = PRESETS[battle["preset"]]
    if action == "battle_move":
        messages = _battle_move(party, player, params, now, error, actor)
        unit.pop("free_motion", None)
    elif action == "hide":
        if not any(
            distance(unit["position"], cover) <= AI_RULES["cover_range"]
            for cover in preset["cover"]
        ):
            raise error(
                "no_cover", "Rejoignez une couverture pour vous dissimuler.", 409
            )
        if not can_hide(party, player):
            raise error(
                "still_detected",
                "Vous êtes encore repéré : quittez la dernière position connue et rompez la ligne de vue avant de vous cacher.",
                409,
            )
        unit["route"] = []
        unit["hidden"] = True
        from . import fatigue

        if fatigue.settings():
            fatigue.sync_unit(party, player)
        messages = [f"{actor.name} se cache derrière une couverture."]
    elif action == "harvest":
        corpse = next(
            (c for c in battle["corpses"] if c["id"] == params["target"]), None
        )
        if (
            not corpse
            or distance(unit["position"], corpse["position"])
            > AI_RULES["corpse_interact_range"]
        ):
            raise error("too_far", "Approchez-vous du corps pour le dépecer.", 409)
        if corpse["harvested"]:
            raise error("already_harvested", "Vous avez déjà dépecé ce corps.", 409)
        from . import carrying, fatigue

        effort = fatigue.prepare_work(party, player, "harvest", now, error)
        carrying.share_loot(party, corpse["loot"], error)
        corpse["harvested"].append(player)
        fatigue.finish_work(
            party, player, effort, now, progression.ACTION_SECONDS, progression.RATIO
        )
        messages = [
            f"{actor.name} dépèce {corpse['name']} : "
            + ", ".join(f"{v} {k}" for k, v in corpse["loot"].items())
        ]
    elif action == "leave_battle":
        if party.get("field_map"):
            raise error(
                "use_gate",
                "Rejoignez une sortie de la carte pour changer de zone.",
                409,
            )
        if unit["position"] != exit_cell(party):
            raise error(
                "not_at_exit", "Rejoignez la case Sortie au bord de la carte.", 409
            )
        return leave_field(party)
    else:
        raise error("invalid_command", "Action tactique inconnue.")
    if action != "battle_move" and (action != "harvest" or effort is None):
        schedule_action(party, player, now)
    return messages


def damaged(party, mob, actor, now):
    battle = party["battle"]
    if actor in party["characters"] or actor in battle.get("summons", {}):
        mob["player_assisted"] = True
    mob["provoked"] = True
    mob["last_hit_by"] = (
        actor
        if actor in party["characters"]
        else battle.get("summons", {}).get(actor, {}).get("owner") or actor
    )
    if mob.get("ability_cast", {}).get("concentration"):
        mob.pop("ability_cast", None)
    unit = (
        battle["players"].get(actor)
        or battle.get("summons", {}).get(actor)
        or battle.get("guard_patrol", {}).get("members", {}).get(actor)
    )
    unit["hidden"] = False
    unit["route"] = []
    was_calling = mob["calling_until"] is not None
    mob["calling_until"] = None
    mob["next_call"] = now + CALL_TIME if was_calling else mob["next_call"]
    if mob["stats"]["hp"]["current"] > 0:
        battle["enemy_alerted"] = True
    mob["alerted"] = True
    mob["needs_call"] = True
    if sees(PRESETS[battle["preset"]], mob, unit, party):
        mob["target"] = actor
        mob["last_known"] = unit["position"][:]
        mob["state"] = "chase"
    else:
        mob["target"] = None
        mob["last_known"] = unit["position"][:]
        mob["state"] = "search"
        mob["search_until"] = now + SEARCH_TIME
    stun = max(
        (e["duration"] for e in mob.get("effects", []) if e["group"] == "stun"),
        default=0,
    )
    if stun:
        mob["stunned_until"] = (
            now + stun * progression.ACTION_SECONDS * progression.RATIO
        )
        mob["intent"] = "Étourdi : aucune action"


def _defeat_message(party, mob, amounts):
    if len(set(amounts.values())) > 1:
        gains = ", ".join(
            f"{party['characters'][key]['name']} : {amount} XP"
            for key, amount in amounts.items()
        )
    else:
        gains = f"{next(iter(amounts.values()), 0)} XP"
    return f"{mob['name']} vaincu : {gains}. Approchez-vous pour le dépecer."


def defeated(party, mob, now, random, messages, credited=True):
    from .spawn_cycles import on_death

    on_death(party, mob, now)
    from . import kill_experience, world

    killer = mob.get("last_hit_by")
    killer_data = party["characters"].get(killer) or next(
        iter(party["characters"].values())
    )
    reward = (
        0
        if party.get("training") or not credited
        else mob_rules.experience(mob, killer_data["level"], content.WORLD["mob_xp"])
    )
    amounts = kill_experience.award(party, mob, reward, credited)
    rules = mob_rules.drop_rules(
        mob if "loot" in mob or "drops" in mob else {"loot": world.GOBLIN["loot"]},
        forge.RARE_DROPS,
    )
    loot = (
        {}
        if party.get("training") or not credited
        else mob_rules.roll_drops(rules, random)
    )
    party["battle"]["corpses"].append(
        {
            "id": mob["combat_id"],
            "name": mob["name"],
            "position": mob["position"][:],
            "loot": loot,
            "harvested": [],
        }
    )
    if (
        party.get("field_mode")
        and credited
        and not party.get("training")
        and mob.get("mob_id", "goblin") == "goblin"
    ):
        zone = world.zone_of(party["position"])
        kills = party.setdefault("zone_kills", {})
        kills[zone] = kills.get(zone, 0) + 1
    if not party.get("training") and credited:
        content.quest_event(
            party, "kill", mob.get("mob_id", "goblin"), world.zone_of(party["position"])
        )
        achievements.event(party, "kills", mob.get("mob_id", "goblin"))
        if content.HUNT:
            state = content.quest_states(party).get(content.HUNT["id"])
            if state:
                party["kills"] = state.get("progress", 0)
        content.endgame_event(
            party, "kill", mob.get("mob_id", "goblin"), world.zone_of(party["position"])
        )
    if credited:
        achievements.victory(party, now)
    messages.append(_defeat_message(party, mob, amounts))
    if not party["mobs"] and party["combat_step"] == "first_fight":
        party["step"] = "road"


def _move_hostile(party, mob, destination, preset, now):
    if mob["next_move"] > now:
        return
    if party["battle"].get("continuous_agents"):
        from .free_movement import agent_move

        agent_move(
            mob,
            preset,
            destination,
            now,
            GOBLIN_MOVE_TIME,
            party["battle"].get("agent_elapsed", 0),
        )
        return
    route = (
        path(preset, mob["position"], destination) if mob["next_move"] <= now else None
    )
    if route:
        mob["next_move"] = now + step_time(mob["position"], route[0], GOBLIN_MOVE_TIME)
        mob["position"] = route[0]


def _resolve_mob_intent(
    party, mob, characters, units, preset, now, random, messages, target, visible
):
    from .tutorial import unpack

    battle = party["battle"]
    attack_range = mob.get("attack_range", AI_RULES["melee_range"])
    attack_name = mob.get("attack_name", "Entaille")
    if (
        target
        and distance(mob["position"], units[target]["position"]) <= attack_range
        and sight(preset, mob["position"], units[target]["position"])
    ):
        mob.pop("agent_waypoint", None)
        if mob["windup_until"] is not None and mob["windup_until"] <= now:
            unit = units[target]
            from .free_movement import awaiting_position

            if awaiting_position(unit, now, mob["windup_until"]):
                # Wait for a report covering the end of the windup; an old
                # position is insufficient evidence that a moving target stayed.
                return
            enemy = unpack(mob)
            actor = characters[target]
            actor.drop_xp = lambda killer: ""
            before_hp = actor.hp.current_value
            before_invocations_hp = sum(
                invocation.hp.current_value
                for invocation in actor.invocations.get_all()
            )
            actor.lose_hp(enemy, max(1, mob.get("attack_damage", 3)))
            from .combat_visuals import emit

            emit(
                party,
                mob["combat_id"],
                target,
                now,
                reach=attack_range,
                amount=before_hp - actor.hp.current_value,
            )
            if target not in battle.get("guard_patrol", {}).get("members", {}) and (
                actor.hp.current_value < before_hp
                or sum(i.hp.current_value for i in actor.invocations.get_all())
                < before_invocations_hp
            ):
                battle["damage_received"] = True
            cast = units[target].get("casting")
            if cast and cast["concentration"] and actor.hp.current_value < before_hp:
                units[target].pop("casting", None)
                messages.append(f"{actor.name} : concentration brisée, sort annulé.")
            mob["windup_until"] = None
            mob["next_attack"] = (
                now
                + AI_RULES["mob_attack_min_seconds"]
                + random() * AI_RULES["mob_attack_random_seconds"]
            )
            messages.append(
                f"{mob['name']} utilise {attack_name} contre {actor.name} : {max(0, before_hp - actor.hp.current_value)} PV perdus{' · ' + str(max(0, before_invocations_hp - sum(invocation.hp.current_value for invocation in actor.invocations.get_all()))) + ' PV perdus par ses invocations' if before_invocations_hp else ''}."
            )
        elif mob["windup_until"] is None and mob["next_attack"] <= now:
            mob["windup_until"] = now + AI_RULES["mob_windup_seconds"]
        mob["intent"] = (
            f"Va utiliser {attack_name}"
            if mob["windup_until"]
            else "Prépare sa prochaine attaque"
        )
    else:
        mob["windup_until"] = None
        destination = (
            mob["last_known"]
            if mob["state"] == "search"
            else units[target]["position"]
            if target
            else None
        )
        if mob["state"] == "search" and mob.get("search_until", now) <= now:
            mob.update(
                state="patrol",
                target=None,
                last_known=None,
                search_until=None,
                needs_call=False,
                calling_until=None,
                windup_until=None,
            )
            destination = None
        if (
            mob["state"] == "search"
            and destination
            and distance(mob["position"], destination) < 1
        ):
            candidates = [
                [destination[0] + dx, destination[1] + dy]
                for dx, dy in ((2, 0), (0, 2), (-2, 0), (0, -2))
            ]
            candidates = [p for p in candidates if walkable(preset, p)]
            if candidates:
                destination = candidates[int(now / 6) % len(candidates)]
        if destination is None:
            if lighting.bearer(mob) and lighting.tend(
                party,
                preset,
                mob,
                now,
                lambda point: _move_hostile(party, mob, point, preset, now),
            ):
                mob["intent"] = "Entretient les torches"
                return
            if "patrol_route" not in mob:
                mob["patrol_route"] = patrol_route(preset, 0)
            patrol = mob["patrol_route"]
            index = mob.setdefault("patrol_index", 0)
            if mob["position"] == patrol[index]:
                index = (index + 1) % len(patrol)
                mob["patrol_index"] = index
            destination = patrol[index]
        _move_hostile(party, mob, destination, preset, now)
        mob["intent"] = (
            "Poursuit un joueur"
            if target
            else "Cherche à la dernière position connue"
            if mob["state"] == "search"
            else "Patrouille"
        )


def _advance_mob(party, mob, characters, units, preset, now, random, messages):

    battle = party["battle"]
    if not walkable(preset, mob["position"]):
        mob["position"] = free_position(preset, mob["position"])
    if mob.get("stunned_until", 0) > now:
        mob["calling_until"] = None
        mob["windup_until"] = None
        mob.pop("ability_cast", None)
        mob["intent"] = "Étourdi : aucune action"
        return
    if mob.get("stunned_until"):
        mob["stunned_until"] = 0
        mob["effects"] = [e for e in mob["effects"] if e["group"] != "stun"]
        if not any(
            c.is_alive() and sees(preset, mob, units[key], party)
            for key, c in characters.items()
        ):
            mob.update(
                state="patrol",
                target=None,
                last_known=None,
                search_until=None,
                needs_call=False,
            )
    for corpse in battle["corpses"]:
        if (
            distance(mob["position"], corpse["position"])
            <= AI_RULES["corpse_detection_range"]
            and sight(preset, mob["position"], corpse["position"])
            and corpse["id"] not in mob["known_dead"]
        ):
            mob["known_dead"].append(corpse["id"])
    visible = [
        (distance(mob["position"], unit["position"]), key)
        for key, unit in units.items()
        if characters[key].is_alive()
        and mob_rules.is_hostile(mob)
        and sees(preset, mob, unit, party)
        and path(preset, mob["position"], unit["position"]) is not None
    ]
    visible.sort()
    target = visible[0][1] if visible else None
    if target:
        battle["enemy_alerted"] = True
        mob["alerted"] = True
        previous = mob.get("target")
        if previous != target:
            messages.append(f"{characters[target].name} est repéré par {mob['name']}.")
        units[target]["hidden"] = False
        mob["target"] = target
        mob["last_known"] = units[target]["position"][:]
        if mob["state"] == "patrol" or previous != target:
            mob["needs_call"] = True
        if (
            mob.get("previous_distance", 0)
            <= mob.get("attack_range", AI_RULES["melee_range"])
            < visible[0][0]
        ):
            mob["needs_call"] = True
        mob["previous_distance"] = visible[0][0]
        mob["state"] = "chase"
    elif mob.get("target"):
        messages.append(
            f"{characters[mob['target']].name if mob['target'] in characters else 'La cible'} a rompu la ligne de vue ; {mob['name']} cherche sa dernière position connue."
        )
        mob["target"] = None
        mob["state"] = "search"
        mob["search_until"] = now + SEARCH_TIME
        mob["needs_call"] = True
        mob["windup_until"] = None
    if mob["calling_until"] is not None and not unalerted_allies(party, mob):
        mob["calling_until"] = None
    if mob["calling_until"] is not None:
        mob["intent"] = "Appel aux alliés"
        if mob["calling_until"] <= now:
            mob["calling_until"] = None
            mob["next_call"] = now + CALL_TIME
            messages.append(f"{mob['name']} appelle ses alliés.")
            for ally in unalerted_allies(party, mob):
                ally["alerted"] = True
                ally["last_known"] = clone_simulation_tree(mob["last_known"])
                ally["state"] = "search"
                ally["search_until"] = now + SEARCH_TIME
        return
    if (
        mob.get("needs_call")
        and mob["next_call"] <= now
        and unalerted_allies(party, mob)
    ):
        mob["calling_until"] = now + CALL_TIME
        mob["needs_call"] = False
        mob["windup_until"] = None
        mob["intent"] = "Appel aux alliés"
        return
    if mob_abilities.advance(
        party, mob, target, characters, units, preset, now, messages
    ):
        return
    _resolve_mob_intent(
        party, mob, characters, units, preset, now, random, messages, target, visible
    )


def recover_defeat(party, characters, now, messages):
    from .tutorial import pack, recover

    if party.get("field_map"):
        from . import fields

        party["fields"][party["field_map"]] = fields.snapshot(party, now)
        party.pop("field_map", None)
    party.update(
        mobs=[],
        mob=None,
        battle=None,
        journey=[],
        transit=None,
        position="rosee" if "rosee" in party["visited"] else "clearing",
    )
    if party["step"] == "first_fight":
        party["step"] = "clearing"
    for key in party["characters"]:
        character = characters[key]
        recover(character)
        party["characters"][key] = pack(character)
    if inns.return_after_defeat(party, now):
        messages.append(
            "Le groupe est secouru et rejoint son point de réapparition actif."
        )
    else:
        messages.append("Le groupe est secouru et quitte le champ de bataille.")


def advance(party, now, random):
    from . import carrying
    from .tutorial import pack, unpack

    carrying.sync(party, now)
    battle = party.get("battle")
    if not battle or now < battle.get("next_brain", 0):
        return []
    battle["next_brain"] = now + 0.12
    from .free_movement import advance_agents_clock

    advance_agents_clock(battle, now)
    preset = PRESETS[battle["preset"]]
    messages = []
    sync_summons(party, now)
    characters = {key: unpack(data) for key, data in party["characters"].items()}
    for key, unit in battle["players"].items():
        actor = characters[key]
        from .free_movement import advance_player

        if advance_player(party, key, actor, preset, now):
            continue
        if (
            unit["route"]
            and actor.is_alive()
            and not actor.is_stunned()
            and unit["next_move"] <= now
        ):
            from . import fatigue

            source = list(unit["position"])
            unit["position"] = unit["route"].pop(0)
            fatigue.walk(party, key, distance(source, unit["position"]), now)
            if unit.get("hidden"):
                unit["hidden"] = can_hide(party, key, retaining=True)
                if not unit["hidden"]:
                    messages.append(
                        f"{actor.name} quitte sa dissimulation en se déplaçant."
                    )
            unit["next_move"] = now + (
                step_time(
                    unit["position"],
                    unit["route"][0],
                    STEALTH_MOVE_TIME
                    if unit.get("hidden")
                    and can_hide(party, key, unit["route"][0], retaining=True)
                    else MOVE_TIME,
                    unit=unit,
                )
                if unit["route"]
                else MOVE_TIME
            )
    if party.get("field_map"):
        from . import fields

        fields.reveal(party)
        for key, unit in battle["players"].items():
            gate = next(
                (
                    gate
                    for gate in preset["exits"]
                    if distance(gate["position"], unit["position"])
                    <= (0.42 if unit.get("free_motion") else 0)
                ),
                None,
            )
            if gate and characters[key].is_alive():
                party["characters"] = {
                    identifier: pack(actor) for identifier, actor in characters.items()
                }
                return messages + fields.transition(party, gate, key, now)
    elif any(
        distance(unit["position"], exit_cell(party))
        <= (0.42 if unit.get("free_motion") else 0)
        and characters[key].is_alive()
        for key, unit in battle["players"].items()
    ):
        party["characters"] = {key: pack(c) for key, c in characters.items()}
        return messages + leave_field(party)
    advance_companions(party, characters, preset, now)
    charge_control(party, characters, now, messages)
    advance_summons(party, characters, now, random, messages)
    units = {**battle["players"], **battle.get("summons", {})}
    for key, unit in battle.get("summons", {}).items():
        invocations = characters[unit["owner"]].invocations.get_all()
        if unit["index"] < len(invocations):
            characters[key] = invocations[unit["index"]]
    from . import guard_patrols

    guard_actors, guard_units = guard_patrols.prepare(
        party, characters, preset, now, random, messages
    )
    characters.update(guard_actors)
    units.update(guard_units)
    for mob in party["mobs"]:
        if any(
            mob_rules.is_hostile(mob)
            and characters[key].is_alive()
            and sees(preset, mob, unit, party)
            for key, unit in units.items()
        ):
            battle["enemy_alerted"] = True
            mob["alerted"] = True
    for mob in party["mobs"]:
        _advance_mob(party, mob, characters, units, preset, now, random, messages)
        guard_patrols.react(battle.get("guard_patrol"), guard_actors, now, messages)
    guard_patrols.finish(party, battle.get("guard_patrol"), guard_actors, now, messages)
    party["characters"] = {key: pack(characters[key]) for key in party["characters"]}
    sync_summons(party, now)
    if not any(characters[key].is_alive() for key in party["characters"]):
        recover_defeat(party, characters, now, messages)
    return messages
