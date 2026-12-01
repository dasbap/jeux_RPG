import math

from . import religion

DEFAULT_RULES = {
    "enabled": False,
    "stamina_base": 50,
    "stamina_per_endurance": 5,
    "stamina_walk_cost": 0.05,
    "stamina_run_multiplier": 3.0,
    "run_speed_multiplier": 1.5,
    "run_min_percent": 10.0,
    "stamina_travel_cost_per_game_minute": 2.5,
    "stamina_craft_cost": 2.0,
    "stamina_harvest_cost": 2.0,
    "stamina_strike_cost": 3.0,
    "stamina_skill_cost": 5.0,
    "fatigue_duration_max": 3.0,
    "health_idle_percent": 1.0,
    "health_rest_percent": 15.0,
    "stamina_idle_percent": 1.0,
    "stamina_rest_percent": 10.0,
    "stamina_meditation_percent": 4.0,
    "stamina_prayer_percent": 2.0,
    "energy_active_percent": 1.0,
    "energy_idle_percent": 2.0,
    "energy_meditation_percent": 10.0,
}

ACTIVITIES = ("idle", "rest", "meditation", "prayer")


def settings():
    from . import content

    rules = content.gameplay()["rules"].get("fatigue")
    if not rules or not rules.get("enabled"):
        return None
    return rules if DEFAULT_RULES.keys() <= rules.keys() else {**DEFAULT_RULES, **rules}


def capacity(data, rules):
    return max(
        1,
        rules["stamina_base"]
        + rules["stamina_per_endurance"] * data["stats"]["endurance"]["max"],
    )


def state(party, player, now, rules):
    data = party["characters"][player]
    maximum = capacity(data, rules)
    record = party.setdefault("fatigue", {}).setdefault(
        player,
        {
            "current": float(maximum),
            "max": maximum,
            "at": now,
            "mode": "idle",
            "fractions": {},
            "hp": data["stats"]["hp"]["current"],
        },
    )
    record.setdefault("pace", "walk")
    record["max"] = maximum
    record["current"] = max(0.0, min(float(maximum), record["current"]))
    return record


def duration_factor(party, player):
    rules = settings()
    record = party.get("fatigue", {}).get(player)
    if not rules or not record:
        return 1.0
    ratio = max(0.0, min(1.0, record["current"] / record["max"]))
    return 1 + (rules["fatigue_duration_max"] - 1) * (1 - ratio) ** 2


def running(party, player):
    record = party.get("fatigue", {}).get(player, {})
    unit = (party.get("battle") or {}).get("players", {}).get(player, {})
    return (
        record.get("pace") == "run"
        and record.get("current", 0) > 0
        and not unit.get("hidden")
        and not party.get("transit")
    )


def speed_factor(party, player):
    rules = settings()
    pace = rules["run_speed_multiplier"] if rules and running(party, player) else 1
    return pace / duration_factor(party, player)


def set_pace(party, player, pace, now, error, params=None):
    rules = settings()
    if not rules or not isinstance(pace, str) or pace not in ("walk", "run"):
        raise error("invalid_pace", "Allure inconnue.", 409)
    unit = (party.get("battle") or {}).get("players", {}).get(player)
    if unit is None or party.get("transit"):
        raise error(
            "pace_unavailable", "Changez d’allure pendant l’exploration à pied.", 409
        )
    from . import progression, tactics
    from .free_movement import (
        advance_player,
        current_speed,
        position_budget,
        report_player_position,
    )

    actor = tactics.ready(party, player, now, error, redirect=True)
    record = state(party, player, now, rules)
    if pace == record.get("pace", "walk"):
        return []
    if now < record.get("pace_ready_at", 0):
        raise error(
            "pace_cooldown", "Attendez une seconde avant de changer d’allure.", 409
        )
    params = params or {}
    if "position" in params:
        report_player_position(
            party,
            player,
            actor,
            params["position"],
            now,
            error,
            params.get("position_seq"),
        )
    else:
        advance_player(
            party, player, actor, tactics.PRESETS[party["battle"]["preset"]], now
        )
    if unit.get("position_client"):
        position_budget(unit, now)
    if pace == "run" and (
        unit.get("hidden")
        or record["current"] <= 0
        or record["current"] < record["max"] * rules["run_min_percent"] / 100
    ):
        raise error("pace_unavailable", "Vous ne pouvez pas courir dans cet état.", 409)
    record["pace"] = pace
    record["pace_ready_at"] = now + progression.RATIO
    interrupt(party, player)
    sync_unit(party, player)
    unit["motion_speed"] = current_speed(unit, now)
    return [
        "Vous choisissez de courir." if pace == "run" else "Vous reprenez la marche."
    ]


def sync_unit(party, player):
    unit = (party.get("battle") or {}).get("players", {}).get(player)
    if unit is not None:
        record = party.get("fatigue", {}).get(player)
        if record and unit.get("hidden"):
            record["pace"] = "walk"
        unit["fatigue_speed_factor"] = speed_factor(party, player)
        if record and record.get("mode") == "inn":
            unit["in_inn"] = True
        else:
            unit.pop("in_inn", None)


def view(party, player):
    rules = settings()
    record = party.get("fatigue", {}).get(player)
    if not rules or not record:
        return None
    return {
        "type": "Stamina",
        "max": record["max"],
        "current": round(record["current"], 4),
        "activity": record["mode"],
        "inn_id": record.get("inn_id"),
        "duration_factor": duration_factor(party, player),
        "pace": record.get("pace", "walk"),
        "pace_ready_at": record.get("pace_ready_at", 0),
        "can_run": record["current"] > 0
        and record["current"] >= record["max"] * rules["run_min_percent"] / 100,
        "strike_cost": rules["stamina_strike_cost"],
        "skill_cost": rules["stamina_skill_cost"],
    }


def threatened(party):
    from .mob_rules import is_hostile

    return any(
        is_hostile(mob) and (mob.get("alerted") or not party.get("field_map"))
        for mob in party.get("mobs", [])
    )


def activity(party, player, record, instant, hostile):
    unit = (party.get("battle") or {}).get("players", {}).get(player, {})
    transit = party.get("transit")
    walking = (
        transit
        and transit.get("mode") != "coach"
        and not transit.get("waiting")
        and transit.get("paused_at") is None
        and transit.get("started_at", -math.inf)
        <= instant
        < transit.get("ready_at", math.inf)
    )
    if (
        walking
        or (not transit and party.get("journey"))
        or unit.get("route")
        or (any(unit.get("motion_axis", [])) and instant < unit.get("motion_until", 0))
    ):
        return "movement"
    if (
        hostile
        or instant < party.get("ready", {}).get(player, 0)
        or instant < (unit.get("casting") or {}).get("ends_at", 0)
    ):
        return "combat"
    if record["mode"] == "inn" and instant >= record.get("inn_until", 0):
        return "idle"
    return record["mode"]


def rates(mode, rules):
    if mode == "inn":
        return (
            min(100, 5 * rules["health_rest_percent"]),
            min(100, 5 * rules["stamina_rest_percent"]),
            min(100, 5 * rules["energy_idle_percent"]),
        )
    health = (
        rules["health_rest_percent"] if mode == "rest" else rules["health_idle_percent"]
    )
    stamina = {
        "idle": rules["stamina_idle_percent"],
        "rest": rules["stamina_rest_percent"],
        "meditation": rules["stamina_meditation_percent"],
        "prayer": rules["stamina_prayer_percent"],
    }.get(mode, 0)
    energy = (
        0
        if mode == "prayer"
        else rules["energy_meditation_percent"]
        if mode == "meditation"
        else rules["energy_active_percent"]
        if mode in ("movement", "combat")
        else rules["energy_idle_percent"]
    )
    return health, stamina, energy


def gain(resource, amount, fractions, key):
    if resource["current"] >= resource["max"]:
        fractions.pop(key, None)
        return False
    if amount <= 0:
        return False
    total = amount + fractions.get(key, 0.0)
    whole = math.floor(total + 1e-9)
    resource["current"] = min(resource["max"], resource["current"] + whole)
    if resource["current"] == resource["max"]:
        fractions.pop(key, None)
    else:
        fractions[key] = max(0.0, total - whole)
    return whole > 0


def prayer_rate(energy, time_rules):
    return min(
        time_rules["energy_regen_max"],
        max(
            time_rules["energy_regen_min"],
            energy["max"]
            * min(time_rules["energy_regen_fraction"], energy["regen"])
            / time_rules["energy_regen_divisor"],
        ),
    )


def travel_factor(party):
    return max(
        (
            duration_factor(party, player)
            for player, data in party["characters"].items()
            if data["stats"]["hp"]["current"] > 0
        ),
        default=1.0,
    )


def travel_effort(party, record, start, end, rules):
    transit = party.get("transit")
    if (
        not transit
        or transit.get("mode") == "coach"
        or transit.get("waiting")
        or transit.get("paused_at") is not None
        or party.get("battle")
        or "started_at" not in transit
        or "ready_at" not in transit
    ):
        return 0.0
    elapsed = max(0, min(end, transit["ready_at"]) - max(start, transit["started_at"]))
    factor = max(1.0, transit.get("fatigue_travel_factor", 1.0))
    cost = elapsed / factor / 60 * rules["stamina_travel_cost_per_game_minute"]
    before = record["current"]
    record["current"] = max(0.0, before - cost)
    if record["current"] <= 0:
        record["pace"] = "walk"
    return before - record["current"]


def tick(party, now, ratio, time_rules, force=False):
    rules = settings()
    if not rules:
        return False
    changed = False
    hostile = threatened(party)
    for player, data in party["characters"].items():
        changed |= religion.sync_capacity(party, player)
        was_present = player in party.get("fatigue", {})
        record = state(party, player, now, rules)
        changed |= not was_present
        hp = data["stats"]["hp"]
        start = record["at"]
        if now < start:
            continue
        unit = (party.get("battle") or {}).get("players", {}).get(player, {})
        damaged = hp["current"] < record["hp"]
        if party.get("transit") or party.get("journey"):
            record["pace"] = "walk"
        if record["mode"] != "idle" and (
            damaged
            or hp["current"] <= 0
            or party.get("transit")
            or party.get("journey")
            or activity(party, player, record, start, hostile) in ("movement", "combat")
        ):
            interrupt(party, player)
            changed = True
        if hp["current"] > 0 and record["hp"] <= 0:
            interrupt(party, player)
            record.update(
                at=now, hp=hp["current"], mode="idle", pace="walk", fractions={}
            )
            sync_unit(party, player)
            changed = True
            continue
        if not force and now - start < time_rules["resource_interval_real"] * ratio:
            sync_unit(party, player)
            continue
        if hp["current"] <= 0:
            record.update(at=now, hp=hp["current"], pace="walk", fractions={})
            sync_unit(party, player)
            continue
        changed |= travel_effort(party, record, start, now, rules) > 0
        transit = party.get("transit") or {}
        boundaries = sorted(
            {
                start,
                now,
                *(
                    end
                    for end in (
                        unit.get("motion_until", 0),
                        party.get("ready", {}).get(player, 0),
                        (unit.get("casting") or {}).get("ends_at", 0),
                        transit.get("started_at", 0),
                        transit.get("ready_at", 0),
                        record.get("inn_until", 0),
                    )
                    if start < end < now
                ),
            }
        )
        for left, right in zip(boundaries, boundaries[1:], strict=False):
            mode = activity(party, player, record, (left + right) / 2, hostile)
            seconds = (right - left) / ratio
            health, stamina, energy_rate = rates(mode, rules)
            changed |= gain(
                hp, hp["max"] * health * seconds / 6000, record["fractions"], "hp"
            )
            previous = record["current"]
            record["current"] = min(
                record["max"], previous + record["max"] * stamina * seconds / 6000
            )
            changed |= record["current"] != previous
            for energy in data.get("energies", []):
                if energy["type"] == "Foie":
                    amount = (
                        prayer_rate(energy, time_rules)
                        * seconds
                        * religion.prayer_multiplier(party, player)
                        if mode == "prayer"
                        else 0
                    )
                else:
                    amount = energy["max"] * energy_rate * seconds / 6000
                changed |= gain(energy, amount, record["fractions"], energy["type"])
        if record["mode"] == "inn" and now >= record.get("inn_until", 0):
            interrupt(party, player)
            changed = True
        record.update(at=now, hp=hp["current"])
        sync_unit(party, player)
    return changed


def interrupt(party, player):
    religion.clear_prayer(party, player)
    record = party.get("fatigue", {}).get(player)
    if record:
        if record.get("mode") == "inn":
            party["autosave_checkpoint"] = party.get("autosave_checkpoint", 0) + 1
        record["mode"] = "idle"
        record.pop("inn_id", None)
        record.pop("inn_until", None)
        unit = (party.get("battle") or {}).get("players", {}).get(player, {})
        unit.pop("in_inn", None)


def set_mode(party, player, mode, now, error):
    rules = settings()
    if not rules or not isinstance(mode, str) or mode not in ACTIVITIES:
        raise error("invalid_recovery", "Activité de récupération inconnue.", 409)
    if mode != "idle":
        from . import economy

        reason = economy.lock_reason(party, player)
        if reason or threatened(party) or party.get("ready", {}).get(player, 0) > now:
            raise error(
                "recovery_unavailable",
                reason or "Attendez d’être disponible et en sécurité.",
                409,
            )
    record = state(party, player, now, rules)
    unit = (party.get("battle") or {}).get("players", {}).get(player)
    if unit is not None:
        from .free_movement import stop

        stop(unit, now)
    religion.clear_prayer(party, player)
    record["mode"] = mode
    if mode != "idle":
        record["pace"] = "walk"
    sync_unit(party, player)
    return [
        {
            "idle": "Vous reprenez vos activités.",
            "rest": "Vous prenez le temps de vous reposer.",
            "meditation": "Vous commencez à méditer.",
            "prayer": "Vous commencez à prier.",
        }[mode]
    ]


def walk(party, player, distance, now):
    rules = settings()
    if not rules or distance <= 0:
        return
    record = state(party, player, now, rules)
    multiplier = rules["stamina_run_multiplier"] if running(party, player) else 1
    _consume_effort(
        party, player, record, distance * rules["stamina_walk_cost"] * multiplier
    )


def attack_cost(actor, skill=None):
    rules = settings()
    if not rules:
        return 0
    if skill is None:
        return (
            rules["stamina_strike_cost"]
            if actor.combat_profile.get("attack_stat", "force") == "force"
            else 0
        )
    return (
        rules["stamina_skill_cost"]
        if skill.DamageType and skill.DamageType.name == "PHYSICAL"
        else 0
    )


def _effort_record(party, player, now):
    rules = settings()
    return state(party, player, now, rules) if rules else None


def check_effort(party, player, cost, now, error):
    record = _effort_record(party, player, now)
    if record is not None and record["current"] + 1e-9 < cost:
        raise error(
            "stamina_empty", "Vous êtes trop fatigué pour cet effort physique.", 409
        )


def _consume_effort(party, player, record, cost):
    record["current"] = max(0.0, record["current"] - cost)
    if record["current"] <= 0:
        record["pace"] = "walk"
    interrupt(party, player)
    sync_unit(party, player)


def spend_effort(party, player, cost, now):
    record = _effort_record(party, player, now)
    if record is not None:
        _consume_effort(party, player, record, cost)


def spend_attack(party, player, actor, skill, now, error):
    cost = attack_cost(actor, skill)
    check_effort(party, player, cost, now, error)
    spend_effort(party, player, cost, now)


def prepare_work(party, player, kind, now, error):
    rules = settings()
    if not rules or now is None:
        return None
    data = party["characters"][player]
    if (
        data["stats"]["hp"]["current"] <= 0
        or any(effect.get("group") == "stun" for effect in data.get("effects", []))
        or party.get("ready", {}).get(player, 0) > now
    ):
        raise error(
            "work_unavailable",
            "Vous n’êtes pas encore en état d’effectuer ce travail.",
            409,
        )
    cost = rules[f"stamina_{kind}_cost"]
    check_effort(party, player, cost, now, error)
    return cost, duration_factor(party, player)


def finish_work(party, player, effort, now, action_seconds, ratio):
    if effort is None:
        return
    cost, factor = effort
    spend_effort(party, player, cost, now)
    party.setdefault("ready", {})[player] = now + action_seconds * ratio * factor


def can_afford(party, player, actor, skill=None):
    record = party.get("fatigue", {}).get(player)
    return not record or record["current"] + 1e-9 >= attack_cost(actor, skill)
