"""Persistent personal charts distinguish exploration from received directions."""

from copy import deepcopy

from . import content


def enabled():
    return content.gameplay()["rules"].get("cartography", {}).get("enabled", False)


def _legacy_maps(party):
    from . import world

    points = {
        content.gameplay()["rules"]["start"]["map"],
        party.get("field_map"),
        party.get("position"),
        *party.get("visited", []),
        *party.get("fields", {}),
    }
    return {
        world.map_for_point(point) for point in points if isinstance(point, str)
    } & set(world.WORLD_MAP_DATA)


def _chart(party, player, create=False):
    existing = party.get("cartography", {}).get(player)
    if existing is not None:
        return existing
    initial = {"explored": sorted(_legacy_maps(party)), "known": [], "reports": {}}
    return (
        party.setdefault("cartography", {}).setdefault(player, initial)
        if create
        else initial
    )


def explored_maps(party, player):
    return set(_chart(party, player)["explored"])


def known_maps(party, player):
    saved = _chart(party, player)
    return set(saved["explored"]) | set(saved["known"])


def explore(party, map_id):
    if not enabled():
        return
    for player in party["characters"]:
        chart = _chart(party, player, True)
        chart["explored"] = sorted(set(chart["explored"]) | {map_id})


def learn(party, player, maps, source):
    if not enabled() or not maps:
        return
    from . import fields

    if any(map_id not in fields.MAPS for map_id in maps):
        raise ValueError("Renseignement cartographique : carte inconnue.")
    chart = _chart(party, player, True)
    chart["known"] = sorted(set(chart["known"]) | set(maps))
    chart["reports"][source] = list(dict.fromkeys(maps))


def _place(place, known, explored):
    from . import world

    result = deepcopy(place)
    zone = result["id"]
    visited = any(world.zone_of(map_id) == zone for map_id in explored)
    result.update(visited=visited, knowledge="explored" if visited else "reported")
    if not visited:
        result.update(
            level=None,
            description="Renseignements reçus ; cette région n’a pas encore été explorée.",
        )
        result["points"] = [
            deepcopy(point)
            for point in world.PLACES[zone]["points"]
            if point["id"] in known
        ]
    result["points"] = [
        point
        for point in result["points"]
        if world.map_for_point(point["id"]) in known
        and (point["id"] in known or world.map_for_point(point["id"]) in explored)
    ]
    for point in result["points"]:
        point["explored"] = world.map_for_point(point["id"]) in explored
        point["knowledge"] = "explored" if point["explored"] else "reported"
        if not point["explored"]:
            point.update(
                action=None,
                local=False,
                can_interact=False,
                description="Carte renseignée, pas encore explorée.",
            )
    result["passages"] = [
        passage
        for passage in result.get("passages", [])
        if passage["source"] in known and passage["destination"] in known
    ]
    return result


def project(party, player, result):
    if not enabled():
        return result
    from . import world

    known, explored = known_maps(party, player), explored_maps(party, player)
    current = world.map_for_point(party.get("field_map") or party.get("position"))
    if current in world.WORLD_MAP_DATA:
        known.add(current)
        explored.add(current)
    known &= set(world.WORLD_MAP_DATA)
    explored &= set(world.WORLD_MAP_DATA)
    zones = {world.zone_of(map_id) for map_id in known}
    result["places"] = [
        _place(place, known, explored)
        for place in result["places"]
        if place["id"] in zones
    ]
    visible = (
        known
        | zones
        | {point["id"] for place in result["places"] for point in place["points"]}
    )
    result["routes"] = [
        route
        for route in result["routes"]
        if route["from"] in zones
        and route["to"] in zones
        and world.map_for_point(route["from_point"]) in known
        and world.map_for_point(route["to_point"]) in known
    ]
    visible.update(route["id"] for route in result["routes"])
    result["graph"] = {
        key: [target for target in targets if target in visible]
        for key, targets in result["graph"].items()
        if key in visible
    }
    result["zone_entries"] = {
        zone: entry
        for zone, entry in result["zone_entries"].items()
        if zone in zones and entry in known
    }
    result["objectives"] = [
        objective
        for objective in result["objectives"]
        if objective["zone"] in zones and objective["point"] in visible
    ]
    return result


def project_exits(party, player, battle):
    if not enabled() or player is None or battle is None:
        return battle
    known = known_maps(party, player)
    for gate in battle["map"].get("exits", []):
        if gate.get("destination") and gate["destination"] not in known:
            gate.update(
                name="Passage à explorer",
                destination_known=False,
                destination_zone_name="",
            )
        else:
            gate["destination_known"] = True
    return battle
