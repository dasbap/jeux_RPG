"""World-clock daylight shared by rendering, exploration and combat validation."""

from . import content, progression


def sync(party, now):
    rules = content.DATA["world"]
    cycle = rules.get("day_cycle_real_seconds", 0)
    hour = (12 + now / progression.RATIO / cycle * 24) % 24 if cycle else 12
    if 5 <= hour < 7:
        phase, light = "dawn", (hour - 5) / 2
    elif 7 <= hour < 18:
        phase, light = "day", 1
    elif 18 <= hour < 20:
        phase, light = "dusk", (20 - hour) / 2
    else:
        phase, light = "night", 0
    light = light * light * (3 - 2 * light)
    night = rules.get("night_vision_factor", 0.42)
    party["environment"] = {
        "enabled": bool(cycle),
        "hour": round(hour, 3),
        "phase": phase,
        "daylight": round(light, 4),
        "vision_factor": night + (1 - night) * light,
    }


def radius(party, base, preset=None):
    state = party.get("environment", {})
    if not state.get("enabled"):
        return base
    factor = 0.5 if preset and preset.get("biome") == "cave" else state["vision_factor"]
    return max(1, round(base * factor))


def view(party, preset, base):
    state = dict(party.get("environment", {}))
    state.update(
        vision_radius=radius(party, base, preset),
        underground=preset.get("biome") == "cave",
    )
    return state
