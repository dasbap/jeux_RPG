"""Persistent patrol-tended torches and authoritative, occluded light visibility."""

from . import day_night, progression

TORCH_RADIUS = 5
CARRIED_RADIUS = 4
TEND_SECONDS = 0.6 * progression.RATIO


def wanted(party, preset):
    state = party.get("environment", {})
    return bool(state.get("enabled") and state.get("phase") in ("dusk", "night"))


def dark(party, preset):
    state = party.get("environment", {})
    return bool(
        state.get("enabled")
        and (preset.get("biome") == "cave" or state.get("daylight", 1) < 1)
    )


def stations(preset):
    return {
        ",".join(map(str, item["position"])): item["position"]
        for item in preset.get("decorations", [])
        if item["kind"] == "torch"
    }


def states(party, preset):
    state = party["battle"].setdefault("torches", {})
    for key in stations(preset):
        state.setdefault(key, {"lit": False})
    for key in list(state):
        if key not in stations(preset):
            del state[key]
    return state


def bearer(mob):
    if "torch_bearer" in mob:
        return mob["torch_bearer"] is True
    from .map_building import MOBS

    identifier, seen = mob.get("mob_id"), set()
    while identifier in MOBS and identifier not in seen:
        seen.add(identifier)
        definition = MOBS[identifier]
        if "torch_bearer" in definition:
            return definition["torch_bearer"] is True
        identifier = definition.get("parent")
    return False


def carried(party, preset, mob):
    return (
        dark(party, preset)
        and bearer(mob)
        and mob.get("stats", {}).get("hp", {}).get("current", 0) > 0
    )


def sources(party, preset):
    if not dark(party, preset):
        return []
    result = []
    state = party.get("battle", {}).get("torches", {})
    for item in preset.get("decorations", []):
        kind, position = item["kind"], item["position"]
        key = ",".join(map(str, position))
        if (
            kind == "torch"
            and state.get(key, {}).get("lit")
            or kind in ("crystal", "lighthouse")
            or kind == "camp"
            and preset.get("biome") == "cave"
        ):
            result.append(
                {
                    "id": "light:" + key,
                    "kind": kind,
                    "position": position[:],
                    "radius": 7 if kind == "lighthouse" else TORCH_RADIUS,
                }
            )
    for mob in party.get("mobs", []):
        if carried(party, preset, mob):
            result.append(
                {
                    "id": "carried:" + mob["combat_id"],
                    "kind": "torch",
                    "carrier": mob["combat_id"],
                    "position": mob["position"][:],
                    "radius": CARRIED_RADIUS,
                }
            )
    return result


def can_see(
    party, preset, observer, target, base, lights=None, limited=False, terrain=False
):
    from .tactics import distance, sight

    normal = day_night.radius(party, base, preset)
    separation = distance(observer["position"], target["position"])
    if not sight(
        preset, observer["position"], target["position"], target_obstacle=terrain
    ):
        return False
    if separation <= normal:
        return True
    maximum = (
        min(base - 1, max(normal, round(base * 0.8)))
        if limited and dark(party, preset)
        else base
    )
    if separation > maximum:
        return False
    if limited and carried(party, preset, observer):
        return True
    return any(
        distance(light["position"], target["position"]) <= light["radius"]
        and sight(
            preset, light["position"], target["position"], target_obstacle=terrain
        )
        for light in (sources(party, preset) if lights is None else lights)
    )


def tend(party, preset, unit, now, move):
    """Walk to one reachable station; mutate it only from an adjacent cell."""
    from .tactics import distance, path, sight

    state, places, desired = (
        states(party, preset),
        stations(preset),
        wanted(party, preset),
    )
    if unit.get("torch_action", {}).get("until", 0) > now:
        return True
    unit.pop("torch_action", None)
    pending = [key for key in places if state[key]["lit"] != desired]
    task = unit.get("torch_task")
    if task not in pending:
        unit.pop("torch_task", None)
        candidates = sorted(
            pending, key=lambda key: (distance(unit["position"], places[key]), key)
        )
        task = next(
            (
                key
                for key in candidates
                if path(preset, unit["position"], places[key]) is not None
            ),
            None,
        )
    if task is None:
        return False
    unit["torch_task"] = task
    if distance(unit["position"], places[task]) <= 1.5 and sight(
        preset, unit["position"], places[task]
    ):
        state[task].update(
            lit=desired, by=unit.get("id", unit.get("combat_id")), changed_at=now
        )
        unit["torch_action"] = {
            "kind": "light" if desired else "extinguish",
            "position": places[task][:],
            "until": now + TEND_SECONDS,
        }
        unit["next_move"] = max(unit.get("next_move", 0), now + TEND_SECONDS)
        unit.pop("torch_task", None)
    else:
        move(places[task])
    return True
