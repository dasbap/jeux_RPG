
from . import content, day_night, mob_rules, progression, tactics, world
from .map_assets import configured
from .map_building import create_mob, migrate_behavior, spawners
from .simulation_copy import clone_simulation_tree


def terrain(identifier, name, width, height, cover, exits, mobs=(), sites=()):
    return {
        "id": "field_" + identifier,
        "name": name,
        "width": width,
        "height": height,
        "cell_metres": 2,
        "cover": [list(point) for point in cover],
        "exits": exits,
        "spawns": [list(point) for point in mobs],
        "sites": list(sites),
    }


def gate(x, y, destination, entry, name):
    return {
        "position": [x, y],
        "destination": destination,
        "entry": entry,
        "name": name,
    }


def arrival_point(identifier, source=None):
    definition = MAPS[identifier]
    entry = world.travel_entry(source, identifier)
    if entry is not None:
        return entry
    if source in world.ROAD_POINTS:
        route = next(route for route in world.ROUTES if route["id"] == source)
        endpoint = "from" if route["from"] == identifier else "to"
        if route.get(endpoint + "_entry") is not None:
            return route[endpoint + "_entry"][:]
    origin = world.zone_of(source)
    if source in world.ROAD_POINTS:
        route = next(route for route in world.ROUTES if route["id"] == source)
        origin = (
            route["to"] if route["from"] == world.zone_of(identifier) else route["from"]
        )
    passage = next(
        (
            item
            for item in definition["exits"]
            if item["destination"] == origin or item.get("fast_destination") == origin
        ),
        definition["exits"][0],
    )
    x, y = passage["position"]
    return [
        1 if x == 0 else definition["width"] - 2 if x == definition["width"] - 1 else x,
        1
        if y == 0
        else definition["height"] - 2
        if y == definition["height"] - 1
        else y,
    ]


MAPS = configured()
tactics.PRESETS.update({definition["id"]: definition for definition in MAPS.values()})


def start(party, now):
    from . import tutorial

    tutorial.migrate(party, now)
    party["field_mode"] = True
    party["fields"] = {}
    start = content.gameplay()["rules"]["start"]
    return enter(party, start["map"], [start["x"], start["y"]], now)


def enter(party, identifier, entry, now, pursuers=()):
    day_night.sync(party, now)

    from . import tutorial

    definition = MAPS[identifier]
    expire_corpses(party, now)
    companions = (
        clone_simulation_tree(party.get("battle", {}).get("companions", {}))
        if party.get("battle")
        else clone_simulation_tree(party.get("linked_companions", {}))
    )
    party["position"] = identifier
    party["field_map"] = identifier
    from . import forge

    forge.discover(party, identifier)
    from . import cartography

    cartography.explore(party, identifier)
    if identifier == "rosee" and party["step"] == "road":
        party["step"] = "village"
    if identifier == "brume":
        party["step"] = "complete"
    party["visited"] = sorted(
        set(party.get("visited", [])) | {world.zone_of(identifier)}
    )
    from . import achievements

    achievements.record(party)
    saved = party.setdefault("fields", {}).pop(identifier, None)
    party["encounter_number"] = party.get("encounter_number", 0) + 1
    party["training"] = False
    if saved:
        party["mobs"] = saved["mobs"]
        party["battle"] = saved["battle"]
        party.setdefault("hp_regen", {}).update(saved.get("hp_regen", {}))
        for mob in party["mobs"]:
            mob.update(
                target=None,
                state="patrol",
                last_known=None,
                calling_until=None,
                windup_until=None,
                next_move=now + tactics.GOBLIN_MOVE_TIME,
            )
        party["battle"].update(next_brain=now, summons={})
    else:
        party["mobs"] = []
        first = identifier == "clearing" and party["step"] == "clearing"
        party["combat_step"] = "first_fight" if first else party["step"]
        if first:
            party["step"] = "first_fight"
        configurations = spawners(definition)
        for index, config in enumerate(configurations):
            mob = create_mob(MAPS, identifier, config, index, first)
            party["mobs"].append(
                {
                    **mob,
                    "combat_id": f"{identifier}-mob-{index}",
                    "next_attack": now + 6,
                }
            )
        tactics.begin(party, now, "explore")
        from .field_spawners import manifest

        party["battle"]["spawn_manifest"] = manifest(definition, MAPS, identifier)
        occupied = []
        for mob, config in zip(party["mobs"], configurations, strict=True):
            position = tactics.free_position(definition, config["position"], occupied)
            occupied.append(position)
            mob.update(
                position=position,
                home=position[:],
                patrol_route=clone_simulation_tree(config.get("patrol"))
                or [
                    tactics.free_position(
                        definition, [position[0] + dx, position[1] + dy]
                    )
                    for dx, dy in ((0, 0), (4, 0), (4, 4), (-3, 4))
                ],
                patrol_index=0,
            )
    from . import spawn_cycles

    if (
        saved
        and not spawn_cycles.profiles()
        and now - saved["saved_at"] >= content.WORLD["repop_seconds"]
    ):
        progression.health_resources(party, now)
        repop(party, identifier, now, pursuers)
    occupied = []
    party["battle"]["players"] = {}
    for key in party["characters"]:
        position = tactics.free_position(definition, entry, occupied)
        occupied.append(position)
        party["battle"]["players"][key] = {
            "position": position,
            "hidden": False,
            "route": [],
            "next_move": now,
            "detected": False,
        }
    party["battle"]["companions"] = companions
    for unit in companions.values():
        owner = party["battle"]["players"].get(unit["owner"])
        if owner:
            unit.update(
                position=tactics.free_position(definition, owner["position"], occupied),
                next_move=now,
            )
            occupied.append(unit["position"])
    party["linked_companions"] = clone_simulation_tree(companions)
    party["battle"]["combat_step"] = party["combat_step"]
    party["battle"].setdefault("arrivals", [])
    for enemy in pursuers:
        enemy = clone_simulation_tree(enemy)
        enemy.update(
            position=tactics.free_position(definition, entry, occupied),
            home=entry[:],
            target=None,
            state="search",
            last_known=entry[:],
            search_until=now + tactics.SEARCH_TIME,
            next_move=now + tactics.GOBLIN_MOVE_TIME,
            calling_until=None,
            windup_until=None,
            next_call=now + tactics.CALL_TIME,
            alerted=True,
            patrol_route=tactics.patrol_route(definition, 0),
            patrol_index=0,
        )
        occupied.append(enemy["position"])
        party["battle"]["arrivals"].append(
            {"mob": enemy, "arrive_at": enemy.pop("arrive_at", now), "entry": entry[:]}
        )
    if pursuers:
        party["battle"].update(
            initial_mobs=party["battle"].get("initial_mobs", 0) + len(pursuers),
            awarded=False,
            started_at=now,
        )
    from .field_spawners import sync

    sync(party, identifier, now)
    identifiers = [mob["combat_id"] for mob in party["mobs"]]
    for mob in party["mobs"]:
        mob["allies"] = [key for key in identifiers if key != mob["combat_id"]]
    party["combat_step"] = party["battle"].get("combat_step", party["step"])
    tutorial.sync_mobs(party)
    progression.health_resources(party, now)
    if party["mobs"]:
        party["seen_mobs"] = sorted(
            set(party.get("seen_mobs", []))
            | {mob.get("mob_id", "goblin") for mob in party["mobs"]}
        )
        party["seen_spawnpoints"] = sorted(
            set(party.get("seen_spawnpoints", [])) | {identifier}
        )
    reveal(party)
    return [f"Vous entrez dans {definition['name']}."]


def transition(party, gate, player, now):
    seamless = MAPS["clearing"].get("seamless_transitions", False)
    destination = (
        gate["destination"]
        if seamless
        else None
        if gate.get("world_exit")
        else gate["destination"]
    )
    if seamless and destination is None:
        return [
            "Ce passage ne mène pas à une autre zone. Consultez les départs au relais."
        ]
    battle = party["battle"]
    definition = MAPS[party["field_map"]]
    unit = battle["players"][player]
    current_dungeon = definition.get("dungeon")
    target_dungeon = (
        MAPS.get(gate.get("destination"), {}).get("dungeon")
        if gate.get("destination")
        else None
    )
    if (
        current_dungeon
        and target_dungeon
        and current_dungeon["id"] == target_dungeon["id"]
        and target_dungeon["room"] > current_dungeon["room"]
        and current_dungeon["lock_until_clear"]
        and any(mob_rules.is_hostile(mob) for mob in party["mobs"])
    ):
        return [
            f"Le passage vers la salle {target_dungeon['room']} est verrouillé : éliminez les ennemis de cette salle."
        ]
    pursuers = (
        [
            mob
            for mob in party["mobs"]
            if mob.get("alerted")
            and not mob.get("stunned_until", 0) > now
            and tactics.sees(definition, mob, unit, party)
            and tactics.path(definition, mob["position"], unit["position"]) is not None
        ]
        if destination and (seamless or not gate.get("travel_minutes", 0))
        else []
    )
    remaining = [mob for mob in party["mobs"] if mob not in pursuers]
    party["fields"][party["field_map"]] = snapshot(party, now, remaining)
    # Crossing a physical gate replaces any itinerary from a previous outing.
    party.update(journey=[], transit=None)
    if destination and not seamless and gate.get("travel_minutes", 0) > 0:
        from . import fatigue

        travel_factor = fatigue.travel_factor(party)
        duration = gate["travel_minutes"] * 60 * travel_factor
        party["linked_companions"] = clone_simulation_tree(battle.get("companions", {}))
        party.update(battle=None, mobs=[], mob=None, journey=[])
        party.pop("field_map", None)
        party["transit"] = {
            "source": party["position"],
            "destination": gate["destination"],
            "field_entry": gate["entry"][:],
            "remaining": duration,
            "total": duration,
            "segment": duration,
            "started_at": now,
            "ready_at": now + duration,
            "hazard": False,
        }
        if fatigue.settings():
            party["transit"]["fatigue_travel_factor"] = travel_factor
        return [f"Vous empruntez {gate['name']} ({duration / 60:g} min en jeu)."]
    if destination:
        followers = []
        for mob in pursuers:
            follower = clone_simulation_tree(mob)
            route = tactics.path(definition, mob["position"], unit["position"])
            previous = mob["position"]
            duration = tactics.GOBLIN_MOVE_TIME
            for point in route:
                duration += tactics.step_time(previous, point, tactics.GOBLIN_MOVE_TIME)
                previous = point
            follower["arrive_at"] = now + duration
            followers.append(follower)
        messages = enter(party, gate["destination"], gate["entry"], now, followers)
        if pursuers:
            messages.append(
                f"{len(pursuers)} ennemi(s) vous poursuivent dans cette zone."
            )
        return messages
    party["field_return_from"] = party["field_map"]
    x, y = gate["position"]
    party["field_return_entry"] = [
        1 if x == 0 else definition["width"] - 2 if x == definition["width"] - 1 else x,
        1
        if y == 0
        else definition["height"] - 2
        if y == definition["height"] - 1
        else y,
    ]
    party["linked_companions"] = clone_simulation_tree(battle.get("companions", {}))
    party.update(battle=None, mobs=[], mob=None)
    party.pop("field_map", None)
    party["position"] = definition.get("fast_travel_origin", party["position"])
    if party["step"] in ("clearing", "first_fight"):
        party["step"] = "road"
    return [
        "Vous quittez complètement la zone et rejoignez les chemins rapides. Les ennemis cessent la poursuite."
    ]


def interactions(party, player):
    if not party.get("field_map") or not party.get("battle"):
        return []
    definition = MAPS[party["field_map"]]
    unit = party["battle"]["players"][player]
    sites = [site for site in definition["sites"] if not site.get("owner")] + list(
        party["battle"].get("companions", {}).values()
    )
    return [
        site
        for site in sites
        if tactics.distance(unit["position"], site["position"]) <= 1.5
    ]


def execute(party, player, action, params, now, error, random):
    from . import economy, forge, tutorial

    if action in ("buy", "sell", "bag_upgrade"):
        from .free_movement import report_attack_position

        report_attack_position(
            party,
            player,
            params,
            tutorial.unpack(party["characters"][player]),
            now,
            error,
        )
    nearby = interactions(party, player)
    if action == "talk":
        counter = next(
            (
                site
                for site in nearby
                if site["id"] == params.get("npc")
                and any(
                    site.get(key)
                    for key in ("municipal_service", "bank", "lore_seller")
                )
            ),
            None,
        )
        if counter:
            return [
                counter.get("dialogue", "Les registres sont disponibles au comptoir.")
            ], False
    if action == "talk" and any(
        site.get("inn") and site["id"] == params.get("npc") for site in nearby
    ):
        from . import inns

        inn = inns.visit(party, player, params["npc"], error)
        return [
            inn["name"]
            + " : une chambre coûte 15 bronze pour 7 jours du monde. Votre premier point d’auberge est automatiquement enregistré."
        ], False
    from . import coaches

    if action == "talk" and params.get("npc") in coaches.settings().get(
        "coach_stations", {}
    ):
        stop = next(
            (
                s
                for s in coaches.view(party, player)["nearby"]
                if s["id"] == params["npc"]
            ),
            None,
        )
        if stop is None:
            raise error("wrong_location", "Approchez-vous du relais.", 409)
        return [
            stop["name"]
            + (
                " : choisissez une destination au relais."
                if stop["boarding"]
                else " : d\u00e9pose uniquement, aucun d\u00e9part ici."
            )
        ], False

    site = (
        params.get("npc")
        if action in ("talk", "buy", "sell", "bag_upgrade")
        else "forge"
    )
    if site not in {item["id"] for item in nearby}:
        raise error("wrong_location", "Approchez-vous du lieu pour interagir.", 409)
    unit = party["battle"]["players"][player]
    if any(
        mob_rules.is_hostile(mob)
        and tactics.sees(MAPS[party["field_map"]], mob, unit, party)
        for mob in party["mobs"]
    ):
        raise error(
            "in_combat", "Les ennemis vous menacent : impossible d’interagir.", 409
        )
    if action in ("buy", "sell"):
        merchant = next(item for item in nearby if item["id"] == site)
        return economy.execute(
            party,
            player,
            merchant,
            action,
            params["item"],
            params["quantity"],
            error,
            unit_price=params.get("unit_price"),
            now=now,
            bank_permission=params.get("bank_permission"),
        ), False
    if action == "bag_upgrade":
        from . import carrying

        merchant = next(item for item in nearby if item["id"] == site)
        return carrying.purchase_upgrade(
            party,
            player,
            merchant,
            params["unit_price"],
            error,
            now=now,
            bank_permission=params.get("bank_permission"),
        ), False
    from . import fatigue

    if action in ("craft", "upgrade") and fatigue.settings():
        tactics.ready(party, player, now, error)
    battle, position = party["battle"], party["position"]
    party.update(battle=None, position=site)
    try:
        if action in ("craft", "upgrade"):
            return forge.execute(
                party, player, action, params["recipe"], error, now=now
            )
        return tutorial.execute_one(party, player, action, params, now, error, random)
    finally:
        party.update(battle=battle, position=position)


def reveal(party):
    if not party.get("field_map") or not party.get("battle"):
        return
    battle = party["battle"]
    visible = tactics.vision_cells(party)
    positions = battle["vision_positions"]
    if positions == battle.get("explored_positions"):
        return
    explored = {tuple(point) for point in battle.get("explored", [])}
    explored.update(map(tuple, visible))
    battle["explored"] = [list(point) for point in sorted(explored)]
    battle["explored_positions"] = clone_simulation_tree(positions)


def expire_corpses(party, now):
    for identifier, saved in party.get("fields", {}).items():
        if identifier != party.get("field_map") and now - saved["saved_at"] >= 120:
            saved["battle"]["corpses"] = []


def advance(party, now):
    day_night.sync(party, now)
    expire_corpses(party, now)
    if not party.get("field_map") or not party.get("battle"):
        return []
    from .spawn_cycles import advance as advance_spawns

    advance_spawns(party, party["field_map"], now)
    battle = party["battle"]
    definition = MAPS[party["field_map"]]
    messages = []
    waiting = []
    occupied = [unit["position"] for unit in battle["players"].values()] + [
        mob["position"] for mob in party["mobs"]
    ]
    for arrival in battle.get("arrivals", []):
        if now < arrival["arrive_at"]:
            waiting.append(arrival)
            continue
        mob = arrival["mob"]
        mob.update(
            position=tactics.free_position(definition, arrival["entry"], occupied),
            next_move=now + tactics.GOBLIN_MOVE_TIME,
            next_attack=now + tactics.GOBLIN_MOVE_TIME,
            search_until=now + tactics.SEARCH_TIME,
        )
        occupied.append(mob["position"])
        party["mobs"].append(mob)
        messages.append(f"{mob['name']} vous a suivi dans la zone.")
    battle["arrivals"] = waiting
    identifiers = [mob["combat_id"] for mob in party["mobs"]]
    for mob in party["mobs"]:
        mob["allies"] = [key for key in identifiers if key != mob["combat_id"]]
    if messages:
        from . import tutorial

        tutorial.sync_mobs(party)
    return messages


def snapshot(party, now, mobs=None):
    battle = party["battle"]
    prefix = f"mob:{battle['started_at']}:"
    return {
        "battle": clone_simulation_tree(battle),
        "mobs": clone_simulation_tree(party["mobs"] if mobs is None else mobs),
        "saved_at": now,
        "hp_regen": {
            key: clone_simulation_tree(value)
            for key, value in party.get("hp_regen", {}).items()
            if key.startswith(prefix)
        },
    }


def repop(
    party, identifier, now, pursuers=(), *, skip_origins=(), refresh_encounter=True
):
    definition = MAPS[identifier]
    existing = list(party["mobs"]) + list(pursuers)
    existing.extend(arrival["mob"] for arrival in party["battle"].get("arrivals", []))
    for saved in party.get("fields", {}).values():
        existing.extend(saved["mobs"])
        existing.extend(
            arrival["mob"] for arrival in saved["battle"].get("arrivals", [])
        )
    origins = {mob["combat_id"].split(":repop:")[0] for mob in existing}
    origins.update(skip_origins)
    count = 0
    for index, config in enumerate(spawners(definition)):
        position = config["position"]
        origin = f"{identifier}-mob-{index}"
        if origin in origins:
            continue
        mob = create_mob(MAPS, identifier, config, index, identifier == "clearing")
        party["spawn_sequence"] = party.get("spawn_sequence", 0) + 1
        spawn_id = f"{party['spawn_sequence']:012d}"
        party["mobs"].append(
            {
                **mob,
                "combat_id": origin + ":repop:" + spawn_id,
                "next_attack": now + 6,
                "position": tactics.free_position(
                    definition, position, [mob["position"] for mob in party["mobs"]]
                ),
                "home": position[:],
                "state": "patrol",
                "target": None,
                "last_known": None,
                "search_until": None,
                "next_move": now + tactics.GOBLIN_MOVE_TIME,
                "next_call": now,
                "calling_until": None,
                "windup_until": None,
                "known_dead": [],
                "allies": [],
                "intent": "Patrouille",
                "stunned_until": 0,
                "patrol_route": clone_simulation_tree(config.get("patrol"))
                or [
                    tactics.free_position(
                        definition, [position[0] + dx, position[1] + dy]
                    )
                    for dx, dy in ((0, 0), (4, 0), (4, 4), (-3, 4))
                ],
                "patrol_index": 0,
            }
        )
        count += 1
    if count and not refresh_encounter:
        party["battle"]["initial_mobs"] = party["battle"].get("initial_mobs", 0) + count
        party["battle"]["awarded"] = False
    if count and refresh_encounter:
        party["battle"].update(
            initial_mobs=len(party["mobs"]),
            awarded=False,
            started_at=now,
            combat_step=party["step"],
            defeated_targets=[],
            enemy_alerted=False,
            damage_received=False,
            higher_level=any(
                mob["level"] > max(c["level"] for c in party["characters"].values())
                for mob in party["mobs"]
            ),
        )


def reachable_terrain(definition):
    from collections import deque

    anchors = [gate["position"] for gate in definition.get("exits", [])]
    queue = deque(
        tuple(point) for point in anchors if tactics.walkable(definition, point)
    )
    reachable = set(queue)
    while queue:
        x, y = queue.popleft()
        for point in [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]:
            if point not in reachable and tactics.walkable(definition, point):
                reachable.add(point)
                queue.append(point)
    return reachable


_REACHABLE_TERRAIN_CACHE = {}
_REACHABLE_TERRAIN_CACHE_LIMIT = 16


def _cached_reachable_terrain(definition, signature):
    reachable = _REACHABLE_TERRAIN_CACHE.get(signature)
    if reachable is not None:
        return reachable
    reachable = reachable_terrain(definition)
    if len(_REACHABLE_TERRAIN_CACHE) >= _REACHABLE_TERRAIN_CACHE_LIMIT:
        del _REACHABLE_TERRAIN_CACHE[next(iter(_REACHABLE_TERRAIN_CACHE))]
    _REACHABLE_TERRAIN_CACHE[signature] = reachable
    return reachable


def migrate_terrain(party, now=0):
    migrate_behavior(party, MAPS)
    if (
        party.get("battle")
        and party.get("field_map") in MAPS
        and party["battle"]["preset"] in tactics.PRESETS
    ):
        from .field_spawners import sync

        sync(party, party["field_map"], now)
    retired = {
        name
        for definition in MAPS.values()
        for name in definition.get("retired_mob_names", [])
    }
    if retired:
        for snapshot in [party, *party.get("fields", {}).values()]:
            removed = {
                mob["combat_id"]
                for mob in snapshot.get("mobs", [])
                if mob["name"] in retired
            }
            if removed:
                snapshot["mobs"] = [
                    mob for mob in snapshot["mobs"] if mob["combat_id"] not in removed
                ]
                snapshot["mob"] = next(iter(snapshot["mobs"]), None)
            saved_battle = snapshot.get("battle")
            if saved_battle:
                saved_battle["arrivals"] = [
                    arrival
                    for arrival in saved_battle.get("arrivals", [])
                    if arrival["mob"]["name"] not in retired
                ]
                for unit in [
                    *saved_battle.get("players", {}).values(),
                    *saved_battle.get("summons", {}).values(),
                ]:
                    if (unit.get("casting") or {}).get("target") in removed:
                        unit["casting"] = None
    battle = party.get("battle")
    if not battle:
        return
    if battle["preset"] not in tactics.PRESETS:
        destination = (
            "cave_1"
            if party.get("field_map", "").startswith("cave_")
            else world.CURRENT[party["step"]]
        )
        party["linked_companions"] = clone_simulation_tree(battle.get("companions", {}))
        party.update(
            position=destination,
            battle=None,
            mobs=[],
            mob=None,
            transit=None,
            journey=[],
        )
        party.pop("field_map", None)
        party.pop("field_return_from", None)
        party.pop("field_return_entry", None)
        return
    definition = tactics.PRESETS[battle["preset"]]
    version = definition.get("terrain_version", 1)
    if not party.get("field_map") and battle.get("terrain_version") == version:
        return

    import hashlib
    import json

    signature = hashlib.sha256(
        json.dumps(
            [
                definition["width"],
                definition["height"],
                definition["cover"],
                definition.get("blocked", []),
                definition.get("exits", []),
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    if (
        battle.get("terrain_version") == version
        and battle.get("terrain_signature") == signature
        and all(
            tactics.walkable(definition, unit["position"])
            for unit in battle["players"].values()
        )
    ):
        return
    reachable = (
        _cached_reachable_terrain(definition, signature)
        if party.get("field_map")
        else set()
    )
    occupied = []
    for unit in [
        *battle["players"].values(),
        *battle.get("summons", {}).values(),
        *battle.get("companions", {}).values(),
        *party["mobs"],
    ]:
        wanted = unit["position"]
        if (
            unit in battle["players"].values()
            and reachable
            and tuple(wanted) not in reachable
        ):
            wanted = min(
                reachable, key=lambda point: tactics.distance(point, unit["position"])
            )
        unit["position"] = tactics.free_position(definition, wanted, occupied)
        occupied.append(unit["position"])
        if "route" in unit:
            unit["route"] = []
        if "home" in unit:
            unit["home"] = tactics.free_position(definition, unit["home"])
        if "patrol_route" in unit:
            unit["patrol_route"] = [
                tactics.free_position(definition, point)
                for point in unit["patrol_route"]
            ]
    battle["terrain_version"] = version
    battle["terrain_signature"] = signature
