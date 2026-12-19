import json
import os
import sys
import threading
import time
from collections import OrderedDict
from pathlib import Path

from jeuxRPG._class.character import Character, CharacterMeta
from jeuxRPG._class.res.character.alteration import alteration
from jeuxRPG._class.res.character.invocation.invocation_pocket import InvocationPocket
from jeuxRPG._class.res.character.stats import basic_stat
from jeuxRPG._class.res.classType import SkillType
from jeuxRPG._class.sub_character.invocations.invocation import Invocation

from . import (
    achievements,
    bleeding,
    content,
    day_night,
    economy,
    encounters,
    fields,
    forge,
    inns,
    money,
    progression,
    tactics,
    world,
)
from .simulation_copy import clone_simulation_tree

TRAVEL_RULES = content.DATA["gameplay"]["rules"]["travel"]
TRAVEL_ENCOUNTER_CHANCE = TRAVEL_RULES["encounter_chance"]
_BLUEPRINTS = OrderedDict()
_BLUEPRINT_LOCK = threading.RLock()
_BLUEPRINT_LIMIT = 128
_BLUEPRINT_CONTEXT = None
_BLUEPRINT_STATS = {
    "hits": 0,
    "misses": 0,
    "invalidations": 0,
    "builds": 0,
    "build_time_ns": 0,
}
STEPS = {
    key: (value["name"], value["description"])
    for key, value in content.DATA["gameplay"]["story"].items()
}


def resume_transit_clock(transit, now):
    delay = now - transit.pop("paused_at")
    transit["started_at"] += delay
    transit["ready_at"] += delay


def _blueprint_context():
    from . import map_building

    source = map_building.source
    source_version = None
    if source:
        path = Path(source)
        try:
            stat = path.stat()
        except OSError:
            source_version = (source, None, None)
        else:
            source_version = (source, stat.st_mtime_ns, stat.st_size)
    class_versions = tuple(
        (name, id(actor_type))
        for name, actor_type in sorted(CharacterMeta._classes.items())
    )
    return id(content.DATA), id(map_building.MOBS), class_versions, source_version


def _blueprint_key(class_name, level):
    return class_name, level


def _store_blueprint(key, character):
    with _BLUEPRINT_LOCK:
        _BLUEPRINTS[key] = character
        _BLUEPRINTS.move_to_end(key)
        while len(_BLUEPRINTS) > _BLUEPRINT_LIMIT:
            _BLUEPRINTS.popitem(last=False)


def _build_blueprint(class_name, level):
    started = time.perf_counter_ns()
    character = progression.configure(
        Character.create(class_name, "blueprint", "Modèle")
    )
    if level > 1:
        character.gain_exp(
            sum(progression.required(value) for value in range(1, level))
        )
    with _BLUEPRINT_LOCK:
        _BLUEPRINT_STATS["builds"] += 1
        _BLUEPRINT_STATS["build_time_ns"] += time.perf_counter_ns() - started
    return character


def _cached_blueprint(class_name, level):
    global _BLUEPRINT_CONTEXT

    if os.environ.get("P2P_DISABLE_BLUEPRINT_CACHE") == "1":
        return _build_blueprint(class_name, level)

    key = _blueprint_key(class_name, level)
    context = _blueprint_context()
    with _BLUEPRINT_LOCK:
        if context != _BLUEPRINT_CONTEXT:
            if _BLUEPRINT_CONTEXT is not None:
                _BLUEPRINT_STATS["invalidations"] += 1
            _BLUEPRINTS.clear()
            _BLUEPRINT_CONTEXT = context
        character = _BLUEPRINTS.get(key)
        if character is not None:
            _BLUEPRINT_STATS["hits"] += 1
            _BLUEPRINTS.move_to_end(key)
            return character
        _BLUEPRINT_STATS["misses"] += 1
        character = _build_blueprint(class_name, level)
        _store_blueprint(key, character)
        return character


def _clear_blueprints():
    global _BLUEPRINT_CONTEXT

    with _BLUEPRINT_LOCK:
        _BLUEPRINTS.clear()
        _BLUEPRINT_CONTEXT = None
        for key in _BLUEPRINT_STATS:
            _BLUEPRINT_STATS[key] = 0


def _estimate_blueprint_cache_bytes():
    visited = set()

    def size(value):
        identity = id(value)
        if identity in visited:
            return 0
        visited.add(identity)
        total = sys.getsizeof(value)
        if (
            value is None
            or isinstance(value, (str, bytes, int, float, bool, complex, type))
            or callable(value)
        ):
            return total
        if isinstance(value, dict):
            return total + sum(
                size(key) + size(nested) for key, nested in value.items()
            )
        if isinstance(value, (list, tuple, set, frozenset)):
            return total + sum(size(nested) for nested in value)
        attributes = getattr(value, "__dict__", None)
        if attributes is not None:
            total += size(attributes)
        for cls in type(value).__mro__:
            slots = cls.__dict__.get("__slots__", ())
            if isinstance(slots, str):
                slots = (slots,)
            for name in slots:
                if name not in ("__dict__", "__weakref__") and hasattr(value, name):
                    total += size(getattr(value, name))
        return total

    return size(_BLUEPRINTS)


def _blueprint_cache_info(include_memory=False):
    with _BLUEPRINT_LOCK:
        result = {
            **_BLUEPRINT_STATS,
            "currsize": len(_BLUEPRINTS),
            "maxsize": _BLUEPRINT_LIMIT,
        }
        if include_memory:
            result["estimated_memory_bytes"] = _estimate_blueprint_cache_bytes()
        return result


def create_character(player):
    from . import fatigue

    actor = progression.configure(
        Character.create(player["class_name"], player["id"], player["name"])
    )
    _cached_blueprint(actor.char_class, actor.level)
    if fatigue.settings():
        for energy in actor.energie:
            if type(energy).__name__ == "Foie":
                energy.current_value = 0
    return actor


def pack(character):
    effects = []
    groups = character.status["alteration"]
    for group in ("buff", "debuff", "stun", "invulnerability"):
        for effect in groups[group]:
            if effect.duration > 0:
                effects.append(
                    {
                        "group": group,
                        "type": effect.type.name,
                        "name": effect.name,
                        "value": effect.value,
                        "duration": effect.duration,
                        "stat": effect.stat_target.__name__
                        if effect.stat_target
                        else None,
                    }
                )
    return {
        **(
            {"religion": clone_simulation_tree(character._religion)}
            if getattr(character, "_religion", None)
            else {}
        ),
        "class_name": character.char_class,
        "id": character.user_id,
        "name": character.name,
        "level": character.level,
        "exp": character.exp,
        "stats": {
            key: {
                "max": getattr(character, key).value,
                "current": getattr(character, key).current_value,
            }
            for key in ("hp", "force", "endurance", "intelligence", "sagesse")
        },
        "energies": [
            {
                "type": type(e).__name__,
                "max": e.value,
                "current": e.current_value,
                "regen": e.regen_rate,
            }
            for e in character.energie
        ],
        "cooldowns": {
            key: value.current_cooldown for key, value in character.skills.items()
        },
        "effects": effects,
        "invocations": [
            pack(i) for i in character.invocations.get_all() if i.is_alive()
        ],
    }


def _clone_blueprint(model):
    character = clone_simulation_tree(model)
    character.invocations = InvocationPocket(character)
    character._init_status_stats()
    character._init_navigation()
    return character


def blueprint(class_name, level):
    return _clone_blueprint(_cached_blueprint(class_name, level))


blueprint.cache_clear = _clear_blueprints
blueprint.cache_metrics = _blueprint_cache_info


def unpack(data, master=None):
    if master is None:
        character_type = CharacterMeta._classes.get(data["class_name"].lower())
        if character_type is not None and issubclass(character_type, Invocation):
            character = Character.create(
                data["class_name"],
                None,
                name=data["name"],
            )
            Invocation.all_invocation.remove(character)
            character.drop_xp = lambda killer: ""
        else:
            character = _clone_blueprint(
                _cached_blueprint(data["class_name"], data["level"])
            )
            character.user_id = data["id"]
            character.name = data["name"]
    else:
        character = Character.create(
            data["class_name"], master=master, name=data["name"]
        )
        Invocation.all_invocation.remove(character)
        character.drop_xp = lambda killer: ""
    character.user_id = data["id"]
    character.level = data["level"]
    character.exp = data["exp"]
    character._religion = clone_simulation_tree(data.get("religion", {}))
    for key, value in data["stats"].items():
        stat = getattr(character, key)
        stat.value = value["max"]
        stat.current_value = value["current"]
    character.energie = []
    for value in data["energies"]:
        energy = getattr(basic_stat, value["type"])(value["max"], value["regen"])
        energy.current_value = value["current"]
        character.add_energie(energy)
    character._init_status_stats()
    for name, cooldown in data["cooldowns"].items():
        if name in character.skills:
            character.skills[name].current_cooldown = cooldown
    for value in data["effects"]:
        if value.get("synthetic"):
            continue
        stat = getattr(basic_stat, value["stat"]) if value["stat"] else None
        effect = alteration.Alteration(
            value["name"],
            character,
            value["value"],
            value["duration"],
            character,
            stat,
            alteration.AlterationType[value["type"]],
        )
        character.status["alteration"][value["group"]].append(effect)
        if value["group"] in ("buff", "debuff"):
            getattr(
                character.get_stat(stat.__name__),
                "buffs" if value["group"] == "buff" else "debuffs",
            ).append(effect)
    for value in data["invocations"]:
        character.invocations.add_invocation(unpack(value, character))
    return progression.configure(character)


def recover(character):
    from . import fatigue

    character.hp.current_value = character.hp.value
    for energy in character.energie:
        if not fatigue.settings() or type(energy).__name__ != "Foie":
            energy.current_value = energy.value
    for skill in character.skills.values():
        skill.reset_cooldown()


def new_party(players):
    return {
        "step": "clearing",
        "kills": 0,
        "quest": "unaccepted",
        "mob": None,
        "characters": {p["id"]: pack(create_character(p)) for p in players},
        "inventory": {p["id"]: {} for p in players},
        "gold": {p["id"]: content.WORLD.get("starting_gold", 0) for p in players},
        "equipment": {},
        "ready": {p["id"]: 0 for p in players},
        "visited": [content.gameplay()["rules"]["start"]["map"]],
        "seen_mobs": [],
        "position": content.gameplay()["rules"]["start"]["map"],
        "journey": [],
        "mobs": [],
        "combat_step": "clearing",
        "transit": None,
    }


def npc(now):
    stay = content.WORLD["merchant_stay_hours"] * 3600
    crossing = (
        next((r["distance_km"] for r in world.ROUTES if r["id"] == "rosee_brume"), 0)
        / 6
        * 3600
    )
    phase = now % (2 * (stay + crossing))
    location = (
        "Rosée"
        if phase < stay
        else "Brume"
        if stay + crossing <= phase < 2 * stay + crossing
        else None
    )
    return {
        "name": "Léon, marchand itinérant",
        "location": location,
        "travelling": location is None,
    }


def can_target(actor, skill, target, mob):
    if (
        target is None
        or not actor.is_alive()
        or actor.is_stunned()
        or not skill.is_ready()
        or not skill.can_afford(actor)
    ):
        return False
    if progression.attack_range(actor, skill) == 0 and target is not actor:
        return False
    if skill.skill_type in (SkillType.DAMAGE, SkillType.DEBUFF):
        return target is mob and target.is_alive()
    if skill.skill_type == SkillType.INVOCATION:
        return target is actor and actor.invocations.can_summon()
    if target is mob or target is not actor and not skill.can_target_others:
        return False
    if skill.skill_type == SkillType.RESURRECT:
        return not target.is_alive()
    if not target.is_alive():
        return False
    if skill.skill_type == SkillType.HEAL:
        return target.hp.current_value < target.hp.value
    return skill.skill_type == SkillType.BUFF


def status_view(party, key, effects, now):
    interval = progression.ACTION_SECONDS * progression.RATIO
    next_tick = party.get("effect_at", {}).get(key, now + interval)
    return [
        {
            **clone_simulation_tree(effect),
            "remaining_seconds": max(
                0,
                (next_tick - now + max(0, effect["duration"] - 1) * interval)
                / progression.RATIO,
            ),
        }
        for effect in effects
    ]


def _players_view(party, result, now, viewer):
    from . import carrying, catalogue, fatigue, mob_rules, religion, reputation

    players = []
    characters = {key: unpack(value) for key, value in party["characters"].items()}
    enemies = {m["combat_id"]: unpack(m) for m in result["mobs"]}
    if not enemies and result["mob"]:
        enemies = {"mob": unpack(result["mob"])}
    mob = next(iter(enemies.values()), None)
    targets = {**characters, **enemies}
    for player_id, data in party["characters"].items():
        character = characters[player_id]
        recovery = fatigue.view(party, player_id)
        for name, skill in character.skills.items():
            skill.current_cooldown = max(
                0,
                (party["skill_ready"].get(player_id, {}).get(name, 0) - now)
                / progression.RATIO,
            )
        in_combat = bool(
            character.is_alive()
            and any(
                mob_rules.is_hostile(enemy)
                and enemy.get("state") == "chase"
                and enemy.get("target") == player_id
                for enemy in party["mobs"]
            )
        )
        actionable = bool(
            party["mobs"]
            and character.is_alive()
            and not character.is_stunned()
            and party["ready"][player_id] <= now
            and not party["battle"]["players"][player_id].get("casting")
        )
        players.append(
            {
                "id": player_id,
                "in_combat": in_combat,
                "name": character.name,
                "class_name": character.char_class,
                "class_description": catalogue.class_profile(character.char_class)[
                    "description"
                ],
                "reputation": reputation.view(party, player_id),
                "level": character.level,
                "exp": character.exp,
                "next_level_exp": progression.required(character.level),
                "hp": character.hp.current_value,
                "max_hp": character.hp.value,
                "stats": {
                    key: getattr(character, key).current_value
                    for key in ("force", "endurance", "intelligence", "sagesse")
                },
                "effects": status_view(party, player_id, data["effects"], now),
                "stunned": character.is_stunned(),
                "invocation_limit": character.invocations.get_limit(),
                "can_attack": actionable
                and fatigue.can_afford(party, player_id, character)
                and not party["battle"]["players"][player_id].get("casting")
                if party["battle"]
                else False,
                "casting": tactics.cast_view(party, player_id, now),
                "energies": data["energies"]
                + (
                    [{key: recovery[key] for key in ("type", "current", "max")}]
                    if recovery
                    else []
                ),
                "fatigue": recovery,
                "religion": religion.view(party, player_id)
                if player_id == viewer
                else None,
                "attack_stamina_cost": fatigue.attack_cost(character),
                "inventory": party["inventory"][player_id],
                "bag": carrying.view(party, player_id),
                "gold": party["gold"][player_id],
                "coins": money.coins(party["gold"][player_id]),
                "market": economy.catalogue(),
                "gear_market": forge.sales(party, player_id),
                "market_max_quantity": content.WORLD["trade_max_quantity"],
                "equipment": " · ".join(
                    f"{v['name']} +{v['level']}"
                    for v in party["equipment"].get(player_id, {}).values()
                )
                or None,
                "gear": list(party["equipment"].get(player_id, {}).values()),
                "stored_gear": list(
                    party.get("stored_equipment", {}).get(player_id, {}).values()
                ),
                "equipment_locked_reason": forge.equipment_lock_reason(
                    party, player_id
                ),
                "equipment_sets": forge.set_catalogue(
                    party["equipment"].get(player_id, {}), include_inactive=True
                ),
                "forge": forge.catalogue(party, player_id)
                if player_id == viewer
                else [],
                "attack_range": progression.attack_range(character),
                "cooldown_real_seconds": max(0, party["ready"][player_id] - now)
                / progression.RATIO,
                "skills": [
                    {
                        "name": s.name,
                        "description": s.description,
                        "type": s.skill_type.name,
                        "range": progression.attack_range(character, s),
                        "cast_seconds": progression.casting(s)["seconds"]
                        * fatigue.duration_factor(party, player_id),
                        "concentration": progression.casting(s)["concentration"],
                        "cost": s.energie_cost,
                        "stamina_cost": fatigue.attack_cost(character, s),
                        "energy": s.energie_target.__name__,
                        "cooldown": max(
                            0,
                            party["skill_ready"].get(player_id, {}).get(s.name, 0)
                            - now,
                        )
                        / progression.RATIO,
                        "can_target_others": s.can_target_others,
                        "targets": [
                            key
                            for key, target in targets.items()
                            if actionable
                            and can_target(
                                character, s, target, target if key in enemies else mob
                            )
                            and tactics.allowed(
                                party,
                                player_id,
                                key,
                                progression.attack_range(character, s),
                            )
                        ],
                        "available": party["skill_ready"]
                        .get(player_id, {})
                        .get(s.name, 0)
                        <= now
                        and s.can_afford(character)
                        and fatigue.can_afford(party, player_id, character, s),
                    }
                    for s in character.skills.values()
                ],
                "upcoming_skills": [
                    {"level": int(level.split()[1]), "name": s.name}
                    for level, skills in character.class_skills_dict.items()
                    if level.startswith("level ")
                    and character.level < int(level.split()[1]) <= character.level + 5
                    for s in skills.values()
                ],
                "invocations": [
                    {
                        "id": i.user_id,
                        "name": i.name,
                        "hp": i.hp.current_value,
                        "max_hp": i.hp.value,
                        "stats": {
                            key: getattr(i, key).current_value
                            for key in ("force", "endurance", "intelligence", "sagesse")
                        },
                        "effects": status_view(
                            party, i.user_id, pack(i)["effects"], now
                        ),
                        "energies": pack(i)["energies"],
                        "control_cost": clone_simulation_tree(
                            tactics.CONTROL_RULES.get(
                                i.char_class, {"energy": None, "per_second": 0}
                            )
                        ),
                    }
                    for i in character.invocations.get_all()
                ],
            }
        )
    return players


def view(party, me, now, traveller=None):
    party = json.loads(json.dumps(party, ensure_ascii=False, separators=(",", ":")))
    migrate(party, now)
    progression.resources(party, now)
    if party.get("battle"):
        tactics.sync_summons(party, now)
    result = json.loads(
        json.dumps(
            {
                key: value
                for key, value in party.items()
                if key
                not in (
                    "characters",
                    "ready",
                    "battle",
                    "mobs",
                    "mob",
                    "narrative_state",
                    "npc_notes",
                    "social_memory",
                    "kill_experience",
                    "_merchant_ledger",
                    "_simulation_rng",
                    "bank_accounts",
                    "bank_permissions",
                    "bestiary_notes",
                    "known_equipment",
                    "bags",
                    "cartography",
                    "fatigue",
                )
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
    )
    result["achievements"] = achievements.view(party)
    result["quest_journal"] = content.quest_journal(party, me)
    from . import npc_notes

    result["npc_notebook"] = npc_notes.view(party, me)
    from .interface_catalog import settings as interface_settings

    result["interface"] = interface_settings(content.DATA)
    result["forge_unlocked"] = forge.rosee_unlocked(party, me)
    from . import narrative

    if narrative.enabled():
        result["narrative"] = narrative.view(party, me)
        result["achievements"]["unlocked_titles"] = list(
            dict.fromkeys(
                result["achievements"]["unlocked_titles"]
                + result["narrative"]["titles"]
            )
        )
    result["forge_unlock_quest"] = forge.rosee_unlock_quest()
    result["endgame"] = content.endgame_view(party)
    hunt = content.HUNT or {
        "id": None,
        "npc": None,
        "target": None,
        "zone": None,
        "map": None,
        "count": 0,
        "name": "",
        "description": "",
    }
    result["hunt_objective"] = {
        key: hunt.get(key) for key in ("id", "npc", "target", "zone", "map", "count")
    }
    result["repop_seconds"] = content.WORLD["repop_seconds"]
    result["hunt_goal"] = hunt["count"]
    result["hunt_name"] = hunt["name"]
    result["hunt_description"] = hunt["description"]
    result["material_names"] = {
        key: item["name"] for key, item in content.gameplay()["materials"].items()
    }
    result["location"], result["objective"] = STEPS[party["step"]]
    if party["step"] == "hunt":
        result["objective"] = (
            f"{hunt['description']} · {party['kills']}/{hunt['count']} gobelin(s)."
        )
    result["location"] = world.point_name(
        party.get("position", world.CURRENT[party["step"]])
    )
    transit = party.get("transit")
    result["moving"] = bool(
        transit and not party["battle"] and transit.get("paused_at") is None
    )
    result["travel_remaining_real_seconds"] = (
        max(
            0,
            transit["remaining"]
            - (
                min(now, transit.get("paused_at", transit["ready_at"]))
                - transit["started_at"]
            ),
        )
        / progression.RATIO
        if transit
        else 0
    )
    from .sprite_catalog import catalog as sprite_catalog

    sprites = sprite_catalog(content.DATA)
    if sprites["assets"]:
        result["sprites"] = sprites
    result["traveller"] = npc(now) if traveller is None else traveller
    result["travel_progress"] = (
        max(
            0,
            min(
                1,
                1
                - result["travel_remaining_real_seconds"]
                * progression.RATIO
                / transit["total"],
            ),
        )
        if transit and transit.get("total", 0) > 0
        else 0
    )
    if transit:
        result["travel_source_name"] = world.point_name(
            transit.get("source") or party["position"]
        )
        result["travel_destination_name"] = world.point_name(transit["destination"])
        result["travel_goal_name"] = world.point_name(
            (party.get("journey") or [transit["destination"]])[-1]
        )
    result["world"] = world.view(party, me, result["traveller"])
    from . import coaches

    result["coaches"] = coaches.view(party, me)
    if inns.catalogue():
        result["inns"] = inns.view(party, me, now)
    result.pop("spawn_timers", None)
    result.pop("fields", None)
    fields.reveal(party)
    result["field_interactions"] = fields.interactions(party, me)
    merchant = next(
        (site for site in result["field_interactions"] if site.get("merchant")), None
    )
    if merchant is None:
        merchant = next(
            (
                site
                for definition in fields.MAPS.values()
                for site in definition.get("sites", [])
                if site.get("merchant") and site["id"] == party.get("position")
            ),
            None,
        )
    result["merchant"] = (
        {
            "id": merchant["id"],
            "name": merchant["name"],
            "locked_reason": economy.lock_reason(party, me),
        }
        if merchant
        else None
    )
    result["battle"] = tactics.view(party, now, me)
    from . import cartography

    cartography.project_exits(party, me, result["battle"])
    result["mobs"] = [
        clone_simulation_tree(m) for m in party["mobs"] if tactics.visible(party, me, m)
    ]
    for enemy in result["mobs"]:
        enemy["effects"] = status_view(
            party, enemy["combat_id"], enemy["effects"], now
        ) + bleeding.status(enemy, now)
        enemy["stunned"] = enemy.get("stunned_until", 0) > now
    result["mob"] = result["mobs"][0] if result["mobs"] else None
    result["players"] = _players_view(party, result, now, me)
    from . import banks

    result["bank"] = banks.view(party, me)
    result["bank_permission"] = banks.permission(party, me, now)
    from . import bestiary_notes

    result["guild_lore"] = bestiary_notes.guild_view(party, me)
    if result["battle"]:
        for key, unit in result["battle"]["summons"].items():
            unit["effects"] = status_view(party, key, unit.get("effects", []), now)
    result["me"] = me
    return result


def _attack_survivors(
    party, enemies, target_id, action, resolved, skill, player_id, actor, now, messages
):
    survivors = []
    defeated = []
    for data in party["mobs"]:
        enemy = enemies[data["combat_id"]]
        data.update(pack(enemy))
        if data["combat_id"] == target_id:
            if (
                action == "skill"
                and resolved
                and getattr(skill, "balance", {}).get("bleeding", False)
                and enemy.is_alive()
            ):
                bleeding.apply(data, player_id, actor.force.current_value, now)
                messages.append(
                    f"{enemy.name} saigne : {len(data['bleeding'])} cumul(s)."
                )
            tactics.damaged(party, data, player_id, now)
        if enemy.is_alive() or tactics.advance_boss_phase(data, messages):
            survivors.append(data)
        else:
            defeated.append(data)
    party["mobs"] = survivors
    return defeated


def _spend_simple_attack(party, player_id, actor, now, error, resolved):
    from . import fatigue

    if not resolved:
        fatigue.spend_attack(party, player_id, actor, None, now, error)


def _execute_attack(party, player_id, action, params, now, error, random, resolved):
    from . import fatigue

    characters = {key: unpack(value) for key, value in party["characters"].items()}
    actor = characters[player_id]
    messages = []
    if not resolved:
        tactics.ready(party, player_id, now, error)
        from .free_movement import report_attack_position

        report_attack_position(party, player_id, params, actor, now, error)
    duration_factor = fatigue.duration_factor(party, player_id)
    enemies = {m["combat_id"]: unpack(m) for m in party["mobs"]}
    for target in [*characters.values(), *enemies.values()]:
        target.drop_xp = lambda killer: ""
    target_id = params["target"]
    if not isinstance(target_id, str):
        raise error("invalid_target", "Cible invalide.")
    target = enemies.get(target_id) or characters.get(target_id)
    mob = target if target_id in enemies else next(iter(enemies.values()), None)
    if target is None:
        raise error("invalid_target", "Cible absente de ce combat.")
    skill = None
    if action == "strike":
        if target_id not in enemies:
            raise error("invalid_target", "L'attaque simple doit viser un ennemi.")
        if not tactics.allowed(
            party, player_id, target_id, progression.attack_range(actor)
        ):
            raise error(
                "out_of_range",
                "La cible est hors de portée ou masquée par une couverture.",
                409,
            )
        before_hp = target.hp.current_value
        from .free_movement import attacking

        _spend_simple_attack(party, player_id, actor, now, error, resolved)
        attacking(party, player_id, now)
        target.lose_hp(actor, progression.simple_damage(actor))
        messages.append(
            f"{actor.name} termine son attaque simple contre {target.name} : {max(0, before_hp - target.hp.current_value)} dégâts."
        )
    else:
        skill = (
            actor.skills.get(params["skill_name"])
            if isinstance(params["skill_name"], str)
            else None
        )
        if skill is None:
            raise error("unknown_skill", "Compétence non acquise.")
        skill.current_cooldown = (
            0
            if resolved
            else max(
                0,
                (party["skill_ready"].get(player_id, {}).get(skill.name, 0) - now)
                / progression.RATIO,
            )
        )
        if resolved:
            actor.get_energie(skill.energie_target).current_value += skill.energie_cost
        if not skill.is_ready() or not skill.can_afford(actor):
            raise error("skill_unavailable", "Énergie ou délai insuffisant.", 409)
        if not can_target(actor, skill, target, mob):
            raise error("invalid_target", "Aucune action utile sur cette cible.")
        if not tactics.allowed(
            party, player_id, target_id, progression.attack_range(actor, skill)
        ):
            raise error("out_of_range", "La cible est hors de portée ou masquée.", 409)
        if not resolved:
            fatigue.spend_attack(party, player_id, actor, skill, now, error)
            timing = progression.casting(skill)
            timing["seconds"] *= duration_factor
            unit = party["battle"]["players"][player_id]
            from .free_movement import attacking

            attacking(
                party, player_id, now, now + timing["seconds"] * progression.RATIO
            )
            if not unit.get("free_motion"):
                unit["route"] = []
            unit["hidden"] = False
            unit["casting"] = {
                "skill_name": skill.name,
                "target": target_id,
                "started_at": now,
                "ends_at": now + timing["seconds"] * progression.RATIO,
                "concentration": timing["concentration"],
            }
            actor.consume_energie(skill.energie_cost, skill.energie_target)
            party["characters"][player_id] = pack(actor)
            party["skill_ready"].setdefault(player_id, {})[skill.name] = (
                unit["casting"]["ends_at"] + skill.cooldown * progression.RATIO
            )
            party["ready"][player_id] = (
                now + progression.ACTION_SECONDS * progression.RATIO * duration_factor
            )
            from .combat_visuals import emit

            emit(
                party,
                player_id,
                target_id,
                now,
                "cast",
                skill.skill_type.name,
                skill.name,
                progression.attack_range(actor, skill),
                duration=timing["seconds"],
            )
            return [
                f"{actor.name} commence {skill.name} ({timing['seconds']:g} s)."
            ], False
        progression.scale_skill(actor, skill)
        before_hp = target.hp.current_value
        try:
            success, _ = actor.use_skill(skill.name, target)
        finally:
            for invocation in list(Invocation.all_invocation):
                if invocation.master is actor:
                    Invocation.all_invocation.remove(invocation)
        if not success:
            raise error(
                "skill_unavailable", "La compétence ne peut pas être utilisée.", 409
            )
        party["skill_ready"].setdefault(player_id, {})[skill.name] = (
            now + skill.cooldown * progression.RATIO
        )
        messages.append(
            f"{actor.name} utilise {skill.name} : sort terminé sur {target.name}{' · ' + str(max(0, before_hp - target.hp.current_value)) + ' dégâts' if target_id in enemies else ''}."
        )
        party["effect_at"][target_id] = (
            now + progression.ACTION_SECONDS * progression.RATIO
        )
    from .combat_visuals import emit

    emit(
        party,
        player_id,
        target_id,
        now,
        action,
        skill.skill_type.name if skill else "DAMAGE",
        skill.name if skill else "",
        progression.attack_range(actor, skill),
        before_hp - target.hp.current_value,
    )
    party["characters"] = {key: pack(c) for key, c in characters.items()}
    tactics.sync_summons(party, now)
    defeated = _attack_survivors(
        party,
        enemies,
        target_id,
        action,
        resolved,
        skill,
        player_id,
        actor,
        now,
        messages,
    )
    sync_mobs(party)
    for data in defeated:
        tactics.defeated(party, data, now, random, messages)
    if not resolved:
        party["ready"][player_id] = (
            now + progression.ACTION_SECONDS * progression.RATIO * duration_factor
        )
    return messages, False


def _execute_talk(party, params, error):
    messages = []
    npc_id = params["npc"]
    if party["battle"] or party.get("transit") or party.get("position") != npc_id:
        raise error(
            "invalid_npc", "PNJ inaccessible depuis votre position actuelle.", 409
        )
    npc = next(
        (
            site
            for definition in fields.MAPS.values()
            for site in definition.get("sites", [])
            if site["id"] == npc_id
        ),
        None,
    )
    if npc is None:
        raise error("invalid_npc", "PNJ introuvable.", 404)
    states = content.quest_states(party)
    before = {key: value.get("status") for key, value in states.items()}
    messages.extend(content.quest_dialogue(party, npc_id))
    tutorial_quests = [
        quest
        for quest in content.DATA["quests"]
        if content.is_hunt(quest) and quest["npc"] == npc_id
    ]
    for quest in tutorial_quests:
        previous = before.get(quest["id"])
        current = states.get(quest["id"], {}).get("status")
        if current == "active" and previous != "active" and party["step"] == "village":
            party.update(step="hunt", quest="active")
        elif (
            current == "completed"
            and previous != "completed"
            and party["step"] == "hunt"
        ):
            party.update(step="craft", quest="completed")
    return [
        f"{npc['name']} : {npc.get('dialogue') or 'Bonjour, voyageur.'}",
        *messages,
    ], False


def execute_one(party, player_id, action, params, now, error, random, resolved=False):
    if action in ("strike", "skill"):
        return _execute_attack(
            party, player_id, action, params, now, error, random, resolved
        )
    characters = {key: unpack(value) for key, value in party["characters"].items()}
    actor = characters[player_id]
    if action == "endgame_claim":
        return [content.claim_endgame(party, params["challenge"], error)], False
    if action == "talk":
        return _execute_talk(party, params, error)
    if action == "rest" and not party["battle"]:
        actor.hp.current_value = actor.hp.value
        party["characters"][player_id] = pack(actor)
        return [
            f"{actor.name} se repose. Son énergie se régénère avec le temps."
        ], False
    raise error("invalid_command", "Action inconnue.")


def migrate(party, now):
    day_night.sync(party, now)
    if "position" not in party:
        world.record(party)
    party.setdefault("combat_step", party["step"])
    party.setdefault("position", world.CURRENT[party["step"]])
    party.setdefault("journey", [])
    party.setdefault("transit", None)
    party.setdefault("battle", None)
    party.setdefault("resource_at", now)
    party.setdefault("skill_ready", {})
    party.setdefault("effect_at", {})
    forge.migrate(party)
    economy.migrate(party)
    if inns.catalogue():
        inns.migrate(party)
    if "mobs" not in party or party["mob"] and not party["mobs"]:
        party["mobs"] = (
            [{**party["mob"], "combat_id": "mob", "next_attack": now + 40}]
            if party["mob"]
            else []
        )
    if party.get("rules_version", 0) < 8:
        party["ready"] = {
            key: min(value, now + 3.6) for key, value in party["ready"].items()
        }
        party["rules_version"] = 8
        if party["mobs"] and not party["battle"]:
            tactics.begin(party, now, "explore")

    if "hp_regen" not in party:
        progression.health_resources(party, now)
    fields.migrate_terrain(party, now)
    world.migrate_journey(party)
    from . import coaches

    coaches.restore_field(party, now)


def sync_mobs(party):
    party["mob"] = party["mobs"][0] if party["mobs"] else None


def spawn(party, now, random, messages, origin="travel"):
    zone = world.zone_of(party["position"])
    level = min(c["level"] for c in party["characters"].values())
    count = encounters.group_size(
        "D",
        level,
        (4 if party["position"] == "rosee_brume" else world.LEVELS[zone]),
        random,
    )
    if not count:
        messages.append("Vous ne croisez aucun gobelin.")
        return
    party["encounter_number"] = party.get("encounter_number", 0) + 1
    party["combat_size"] = count
    party["seen_spawnpoints"] = sorted(
        set(party.get("seen_spawnpoints", [])) | {party["position"]}
    )
    first = party["step"] == "clearing"
    party["training"] = party["position"] == "training"
    party["combat_step"] = "first_fight" if first else party["step"]
    if first:
        party["step"] = "first_fight"
    party["mobs"] = []
    for index in range(count):
        mob = Character.create(
            "Goblin", "tutorial-mob", f"Gobelin des bois {index + 1}"
        )
        mob.hp.value = world.GOBLIN["hp_first"] if first else world.GOBLIN["hp_hunt"]
        mob.hp.current_value = mob.hp.value
        party["mobs"].append(
            {
                **pack(mob),
                "combat_id": "mob" if index == 0 else f"mob-{index + 1}",
                "rank": "D",
                "next_attack": now + random() * 6,
            }
        )
    tactics.begin(party, now, origin)
    sync_mobs(party)
    progression.health_resources(party, now)
    messages.append(f"Vous rencontrez {count} gobelin(s) de rang D.")


def arrive(party, destination, messages):
    party["position"] = destination
    # Arrival must persist even when both points belong to the same zone.
    party["autosave_checkpoint"] = party.get("autosave_checkpoint", 0) + 1
    zone = world.zone_of(destination)
    if destination == "forge":
        forge.discover(party, zone)
    party["visited"] = sorted(set(party["visited"]) | {zone})
    from . import cartography

    map_id = world.map_for_point(destination)
    if map_id in world.WORLD_MAP_DATA:
        cartography.explore(party, map_id)
    messages.append(f"Vous arrivez à {world.point_name(destination)}.")
    if destination == "rosee" and party["step"] == "road":
        party["step"] = "village"
    if destination in ("brume", "arrival"):
        party["step"] = "complete"
        party["journey"] = []
    world.record(party)
    if (
        party.get("field_mode")
        and not party.get("journey")
        and (destination in fields.MAPS or destination in world.ZONE_ENTRIES)
    ):
        party["journey"] = []
        messages.extend(
            fields.enter(
                party,
                world.map_for_point(destination),
                (party.get("transit") or {}).get("field_entry")
                or fields.arrival_point(
                    world.map_for_point(destination),
                    party.get("transit", {}).get("source")
                    if party.get("transit")
                    else None,
                ),
                party.get("field_now", 0),
            )
        )


def continue_journey(party, now, random, messages):
    from . import fatigue

    if party["battle"] or party["mobs"]:
        return
    party["field_now"] = now
    transit = party["transit"]
    if transit:
        if (
            fatigue.settings()
            and not transit.get("waiting")
            and transit.get("paused_at") is None
            and (transit["remaining"] <= 0 or now >= transit["ready_at"])
        ):
            fatigue.tick(
                party, now, progression.RATIO, progression.RULES["time"], force=True
            )
        if transit.get("waiting"):
            if transit.get("next_encounter", now + 1) <= now:
                transit["next_encounter"] = now + 150
                if transit.get("hazard") and random() < TRAVEL_ENCOUNTER_CHANCE:
                    spawn(party, now, random, messages)
            return
        if transit.get("paused_at") is not None:
            resume_transit_clock(transit, now)
        if transit["remaining"] <= 0:
            arrive(party, transit["destination"], messages)
            party["transit"] = None
        elif now < transit["ready_at"]:
            return
        else:
            transit["remaining"] = max(0, transit["remaining"] - transit["segment"])
            if transit["hazard"] and random() < TRAVEL_ENCOUNTER_CHANCE:
                spawn(party, now, random, messages)
                if party["mobs"]:
                    transit["paused_at"] = now
            if transit["remaining"] <= 0 and not party["mobs"]:
                arrive(party, transit["destination"], messages)
                party["transit"] = None
            elif transit["remaining"] > 0:
                transit["segment"] = min(150, transit["remaining"])
                transit["started_at"] = now
                transit["ready_at"] = now + transit["segment"]
            if party["mobs"] or party["transit"]:
                return
    if party["journey"] and not party["mobs"] and not party.get("battle"):
        destination = party["journey"].pop(0)
        source = party["position"]
        travel_factor = fatigue.travel_factor(party)
        duration = world.walking_seconds(source, destination) * travel_factor
        first_segment = min(
            TRAVEL_RULES["segment_max_seconds"],
            duration
            * (
                TRAVEL_RULES["segment_min_fraction"]
                + TRAVEL_RULES["segment_random_fraction"] * random()
            ),
        )
        dangerous = (
            source in world.ROAD_POINTS
            or destination in world.ROAD_POINTS
            or world.hazard(destination)
        )
        if destination in world.ROAD_POINTS:
            party["position"] = destination
        party["transit"] = {
            "source": source,
            "total": duration,
            "destination": destination,
            "remaining": duration,
            "started_at": now,
            "ready_at": now + first_segment,
            "segment": first_segment,
            "hazard": dangerous,
        }
        if fatigue.settings():
            party["transit"]["fatigue_travel_factor"] = travel_factor
        entry = world.travel_entry(source, destination)
        if entry is not None:
            party["transit"]["field_entry"] = entry
        messages.append(f"Vous partez vers {world.point_name(destination)}.")
        if duration == 0:
            # Instant Builder passages do not spend an extra polling interval.
            continue_journey(party, now, random, messages)


def proposed_path(start, destination, known, paths, error):
    if paths is None:
        return world.path(start, destination, known)
    proposed = paths.get(start)
    if proposed is None:
        return None
    if not world.validate_path(start, destination, known, proposed):
        raise error(
            "invalid_path",
            "L’itinéraire proposé ne respecte pas les chemins connus.",
            409,
        )
    return proposed[:]


def redirect_journey(
    party, destination, known, now, random, messages, error, paths=None
):
    from . import fatigue

    transit = party["transit"]
    if not transit:
        route = proposed_path(party["position"], destination, known, paths, error)
        if route is None:
            raise error(
                "invalid_destination",
                "Ce point n'est pas accessible par les chemins connus.",
                409,
            )
        party["journey"] = route
        continue_journey(party, now, random, messages)
        return
    source = transit.get("source")
    if source is None:
        road = (
            transit["destination"]
            if transit["destination"] in world.ROAD_POINTS
            else party["position"]
        )
        definition = next((r for r in world.ROUTES if r["id"] == road), None)
        source = (
            (
                road
                if transit["destination"] != road
                else (
                    definition["from"]
                    if next(iter(party.get("journey", [])), None) == definition["to"]
                    else definition["to"]
                )
            )
            if definition
            else party["position"]
        )
    total = transit.get("total", world.walking_seconds(source, transit["destination"]))
    elapsed = max(0, min(transit["remaining"], now - transit["started_at"]))
    remaining = max(0, transit["remaining"] - elapsed)
    travelled = total - remaining
    candidates = []
    for endpoint, duration in (
        (source, travelled),
        (transit["destination"], remaining),
    ):
        route = proposed_path(endpoint, destination, known, paths, error)
        if route is not None:
            cost = duration
            previous = endpoint
            for point in route:
                cost += world.walking_seconds(previous, point) * fatigue.travel_factor(
                    party
                )
                previous = point
            detours = world.dungeon_detours(source, destination, [endpoint, *route])
            candidates.append((detours, cost, endpoint, duration, route))
    if not candidates:
        raise error(
            "invalid_destination",
            "Ce point n'est pas accessible par les chemins connus.",
            409,
        )
    _, _, endpoint, duration, route = min(candidates, key=lambda item: item[:2])
    reverse = endpoint == source
    segment = min(duration, max(0, transit["ready_at"] - now))
    if fatigue.settings():
        fatigue.tick(
            party, now, progression.RATIO, progression.RULES["time"], force=True
        )
    party["journey"] = route
    party["transit"] = {
        "source": transit["destination"] if reverse else source,
        "destination": endpoint,
        "total": total,
        "remaining": duration,
        "started_at": now,
        "ready_at": now + segment,
        "segment": segment,
        "hazard": transit["hazard"],
        **(
            {"fatigue_travel_factor": transit.get("fatigue_travel_factor", 1.0)}
            if fatigue.settings()
            else {}
        ),
    }
    messages.append(
        f"Vous {'faites demi-tour' if reverse else 'changez d’itinéraire'} vers {world.point_name(destination)}."
    )
    continue_journey(party, now, random, messages)


def _enter_world_zone(party, now, error):
    if party.get("battle") or party.get("transit"):
        raise error(
            "moving", "Rejoignez un lieu hors combat avant d’explorer à pied.", 409
        )
    identifier = (
        party["position"]
        if party["position"] in fields.MAPS
        else world.zone_of(party["position"])
    )
    site_map = next(
        (
            key
            for key, definition in fields.MAPS.items()
            if any(
                site["id"] == party["position"] for site in definition.get("sites", [])
            )
        ),
        None,
    )
    if identifier not in fields.MAPS:
        identifier = site_map or next(
            (
                key
                for key in fields.MAPS
                if fields.zone_of(fields.MAPS, key) == identifier
            ),
            identifier,
        )
    previous = party.get("field_return_from")
    if (
        previous in fields.MAPS
        and fields.MAPS[previous].get("fast_travel_origin") == party["position"]
    ):
        identifier = previous
    if identifier not in fields.MAPS:
        raise error(
            "wrong_location", "Ce chemin rapide n’est pas une entrée de zone.", 409
        )
    party["field_mode"] = True
    party.setdefault("fields", {})
    return fields.enter(
        party,
        identifier,
        party["field_return_entry"]
        if party.get("field_return_from") == identifier
        and party.get("field_return_entry")
        else fields.arrival_point(identifier),
        now,
    ), False


def _execute_travel(party, player_id, params, now, error, random):
    messages = []
    from . import coaches

    if coaches.enabled() and party.get("field_mode"):
        raise error(
            "coach_only",
            "Rejoignez une sortie pour marcher ou un relais pour voyager en diligence.",
            409,
        )
    if party["battle"] or party["mobs"] or party["mob"]:
        raise error("in_combat", "Terminez le combat avant de vous déplacer.", 409)
    destination = params.get("destination")
    if not isinstance(destination, str):
        raise error("invalid_destination", "Destination invalide.", 409)
    destination = world.ZONE_ENTRIES.get(destination, destination)
    known = {p["id"] for p in world.view(party, player_id)["places"]}
    paths = params.get("paths")
    sources = {party["position"]}
    if party["transit"]:
        sources.update((party["transit"]["source"], party["transit"]["destination"]))
    if "paths" in params and (
        not isinstance(paths, dict) or not paths or set(paths) - sources
    ):
        raise error("invalid_path", "Origine d’itinéraire invalide.", 409)
    if party["transit"] or party["journey"]:
        redirect_journey(party, destination, known, now, random, messages, error, paths)
        return messages, party["step"] == "complete"
    path = proposed_path(party["position"], destination, known, paths, error)
    if path is None:
        raise error(
            "invalid_destination",
            "Ce point n'est pas accessible par les chemins connus.",
            409,
        )
    party["journey"] = path
    if not path:
        arrive(party, destination, messages)
        return messages, party["step"] == "complete"
    continue_journey(party, now, random, messages)
    return messages, party["step"] == "complete"


def _merchant_command(party, player_id, action, params, error, now):
    from . import carrying

    if party["battle"] or party.get("transit") or party["position"] != params["npc"]:
        raise error("wrong_location", "Rejoignez le marchand avant d’échanger.", 409)
    merchant = next(
        (
            site
            for definition in fields.MAPS.values()
            for site in definition.get("sites", [])
            if site["id"] == params["npc"]
        ),
        None,
    )
    if action == "bag_upgrade":
        return carrying.purchase_upgrade(
            party,
            player_id,
            merchant,
            params["unit_price"],
            error,
            now=now,
            bank_permission=params.get("bank_permission"),
        ), False
    return economy.execute(
        party,
        player_id,
        merchant,
        action,
        params["item"],
        params["quantity"],
        error,
        unit_price=params.get("unit_price"),
        now=now,
        bank_permission=params.get("bank_permission"),
    ), False


def _recovery_command(party, player_id, action, params, now, error):
    from . import fatigue, religion

    if action == "religion":
        return religion.command(party, player_id, params, now, error)
    if action == "pace":
        return (
            fatigue.set_pace(party, player_id, params.get("pace"), now, error, params),
            False,
        )
    if action == "recovery" or action == "rest" and fatigue.settings():
        mode = params.get("mode") if action == "recovery" else "rest"
        return fatigue.set_mode(party, player_id, mode, now, error), False
    if action not in ("move_axis", "stop_move") or (
        action == "move_axis" and (params.get("x") or params.get("y"))
    ):
        fatigue.interrupt(party, player_id)
    return None


def execute(party, player_id, action, params, now, error, random):
    migrate(party, now)
    progression.resources(party, now, force=True)
    messages = []
    from . import banks, bestiary_notes, carrying

    carrying.sync(party, now)
    if party.get("fatigue", {}).get(player_id, {}).get("mode") == "inn":
        if action == "inn" and params.get("operation") == "leave":
            return inns.command(party, player_id, params, now, error)
        if action == "stop_move":
            return [], False
        if action in ("equip", "unequip"):
            return forge.change_equipment(
                party, player_id, action, params.get("recipe"), error
            )
        raise error(
            "in_inn", "Quittez l’auberge avant de reprendre vos activités.", 409
        )
    recovery = _recovery_command(party, player_id, action, params, now, error)
    if recovery is not None:
        return recovery
    if action in ("bank", "inn", "lore"):
        return {
            "bank": banks.command,
            "inn": inns.command,
            "lore": bestiary_notes.command,
        }[action](party, player_id, params, now, error)
    if action == "discard":
        return carrying.discard(
            party, player_id, params["item"], params["quantity"], error
        ), False
    from . import narrative

    if narrative.enabled() and (
        action == "story"
        or action == "talk"
        and params.get("npc") in narrative.catalogue()["npcs"]
    ):
        return narrative.interact(
            party, player_id, params.get("npc"), params.get("choice", "open"), error
        ), False
    if action == "coach":
        from . import coaches

        return coaches.depart(
            party,
            player_id,
            params.get("station"),
            params.get("destination"),
            now,
            error,
            expected_cost=params.get("expected_cost"),
        )
    if action == "enter_zone":
        return _enter_world_zone(party, now, error)
    if action in ("equip", "unequip"):
        return forge.change_equipment(
            party, player_id, action, params.get("recipe"), error
        )
    if party.get("field_map") and action in (
        "talk",
        "craft",
        "upgrade",
        "buy",
        "sell",
        "bag_upgrade",
    ):
        return fields.execute(party, player_id, action, params, now, error, random)
    if action in ("travel", "move"):
        return _execute_travel(party, player_id, params, now, error, random)
    if action in ("control_units", "unit_order", "unit_skill"):
        return tactics.control(party, player_id, action, params, now, error), False
    if action in (
        "walk",
        "move_axis",
        "battle_move",
        "stop_move",
        "hide",
        "harvest",
        "leave_battle",
    ):
        messages = tactics.execute(party, player_id, action, params, now, error)
        if action == "leave_battle":
            continue_journey(party, now, random, messages)
        return messages, party["step"] == "complete"
    if action in ("craft", "upgrade"):
        return forge.execute(party, player_id, action, params["recipe"], error, now=now)
    return _execute_local_action(
        party, player_id, action, params, now, error, random, messages
    )


def _execute_local_action(
    party, player_id, action, params, now, error, random, messages
):
    position = party["position"]
    if party["transit"] and not party["battle"]:
        raise error("moving", "Attendez votre arrivée pour interagir.", 409)
    if action in ("buy", "sell", "bag_upgrade"):
        return _merchant_command(party, player_id, action, params, error, now)
    if action == "talk" and params["npc"] == "leon":
        merchant = npc(now)
        if (
            party["battle"]
            or not merchant["location"]
            or world.zone_of(position) not in ("rosee", "brume")
            or merchant["location"] not in world.PLACES[world.zone_of(position)]["name"]
            or position in world.ROAD_POINTS
        ):
            raise error("invalid_npc", "Léon n'est pas présent dans votre zone.", 409)
        return [
            f"Léon : je séjourne {content.WORLD['merchant_stay_hours']:g} heures dans chaque village. Ma boutique n'est pas encore ouverte."
        ], False
    if (
        action == "talk"
        and position != params["npc"]
        or action == "craft"
        and position != "forge"
    ):
        raise error(
            "wrong_location", "Rejoignez ce point avant d'y effectuer une action.", 409
        )
    if action == "explore":
        if (
            party["battle"]
            or party["mobs"]
            or position
            not in ("clearing", "clearing_fight", "hunt", "lisiere", "training")
        ):
            raise error(
                "wrong_location", "Aucune exploration possible à votre position.", 409
            )
        spawn(party, now, random, messages, origin="explore")
        world.record(party)
        return messages, False
    return execute_one(party, player_id, action, params, now, error, random)


def advance(party, now, random):
    migrate(party, now)
    progression.resources(party, now)
    from . import carrying

    carrying.sync(party, now)
    messages = fields.advance(party, now)
    messages.extend(tactics.complete_casts(party, now, random))
    messages.extend(bleeding.advance(party, now, random))
    messages.extend(tactics.advance(party, now, random))
    from . import narrative

    messages.extend(narrative.combat_messages(party))
    fields.reveal(party)
    from . import npc_notes

    npc_notes.observe_fields(party)
    timed_units = [
        *(
            (invocation["id"], invocation)
            for character in party["characters"].values()
            for invocation in character["invocations"]
        ),
        *party["characters"].items(),
        *((mob["combat_id"], mob) for mob in party["mobs"]),
    ]
    for key, data in timed_units:
        if data["effects"]:
            party["effect_at"].setdefault(
                key, now + progression.ACTION_SECONDS * progression.RATIO
            )
        if data["effects"] and party["effect_at"].get(key, now + 1) <= now:
            character = unpack(data)
            character._update_status()
            data.update(pack(character))
            party["effect_at"][key] = (
                now + progression.ACTION_SECONDS * progression.RATIO
            )
    sync_mobs(party)
    continue_journey(party, now, random, messages)
    meeting = party.get("rendezvous")
    if (
        meeting
        and not meeting.get("arriving")
        and not party.get("battle")
        and not party.get("transit")
        and not party.get("journey")
        and party["position"] == meeting["source"]
    ):
        duration = meeting["duration"]
        party["transit"] = {
            "source": meeting["source"],
            "destination": meeting["source"],
            "remaining": duration,
            "total": duration,
            "segment": duration,
            "started_at": now,
            "ready_at": now + duration,
            "hazard": meeting["transit"].get("hazard", False),
        }
        meeting["arriving"] = True
    elif (
        meeting
        and meeting.get("arriving")
        and not party.get("battle")
        and not party.get("transit")
    ):
        transit = clone_simulation_tree(meeting["transit"])
        delay = now - transit["paused_at"]
        transit["paused_at"] = now
        transit["started_at"] += delay
        transit["ready_at"] += delay
        transit["next_encounter"] = now + 150
        party["transit"] = transit
        party["position"] = meeting.get("point", meeting["source"])
        party.pop("rendezvous", None)
        messages.append(
            "Vous rejoignez votre allié sur la route. Reprenez le trajet quand vous le souhaitez."
        )
    achievements.record(party)
    messages.extend(achievements.settle(party))
    carrying.sync(party, now)
    return messages
