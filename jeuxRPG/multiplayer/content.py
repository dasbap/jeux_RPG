import json
import math
import os
import re
from copy import deepcopy
from pathlib import Path

DEFAULTS = {
    "world": {
        "repop_seconds": 180,
        "mob_xp": 50,
        "xp_base": 500,
        "xp_exponent": 1.8,
        "merchant_stay_hours": 8,
        "player_vision": 12,
        "guild_max_members": 50,
        "pvp_enabled": False,
        "starting_gold": 100,
        "trade_max_quantity": 999,
        "trade_max_gold": 100000,
    },
    "quests": [
        {
            "id": "mira_hunt",
            "name": "Protéger la lisière",
            "npc": "mira",
            "kind": "kill",
            "target": "goblin",
            "zone": "lisiere",
            "count": 3,
            "reward_xp": 300,
            "category": "tutorial",
            "description": "Battez les gobelins puis rapportez la nouvelle à Mira.",
        }
    ],
    "economy": [
        {"id": "peau", "name": "Peau", "buy": 8, "sell": 4},
        {"id": "croc", "name": "Croc", "buy": 10, "sell": 5},
        {"id": "peau_gobelin", "name": "Peau de gobelin", "buy": 8, "sell": 4},
        {"id": "croc_gobelin", "name": "Croc de gobelin", "buy": 10, "sell": 5},
        {"id": "cristal_gobelin", "name": "Cristal gobelin", "buy": 80, "sell": 40},
        {"id": "noyau_gobelin", "name": "Noyau gobelin", "buy": 200, "sell": 100},
    ],
    "endgame": [
        {
            "id": "veteran_hunt",
            "name": "Chasse vétéran",
            "kind": "kill",
            "target": "goblin",
            "zone": "",
            "count": 10,
            "min_level": 5,
            "reward_xp": 500,
            "repeatable": True,
        }
    ],
    "achievements": [
        {
            "id": "silent",
            "name": "Victoire sans alerter d’ennemi",
            "condition": "silent",
            "threshold": 1,
            "title": "Ombre silencieuse",
        },
        {
            "id": "untouched",
            "name": "Victoire sans dégâts au groupe ni aux invocations",
            "condition": "untouched",
            "threshold": 1,
            "title": "Intouchable",
        },
        {
            "id": "fast",
            "name": "Victoire en 30 secondes réelles maximum",
            "condition": "fast",
            "threshold": 30,
            "title": "Éclair de la lisière",
        },
        {
            "id": "higher",
            "name": "Seul contre un ennemi de niveau supérieur",
            "condition": "higher",
            "threshold": 1,
            "title": "Briseur de limites",
        },
        {
            "id": "superiority",
            "name": "Victoire en supériorité numérique",
            "condition": "superiority",
            "threshold": 1,
            "title": "Force du nombre",
        },
        {
            "id": "inferiority",
            "name": "Victoire en infériorité numérique",
            "condition": "inferiority",
            "threshold": 1,
            "title": "Contre toute attente",
        },
        *[
            {
                "id": f"level_{level}",
                "name": f"Atteindre le niveau {level}",
                "condition": "level",
                "threshold": level,
                "title": title,
            }
            for level, title in [
                (5, "Aventurier confirmé"),
                (10, "Vétéran"),
                (20, "Légende vivante"),
            ]
        ],
        *[
            {
                "id": f"kills_{count}",
                "name": f"Vaincre {count} créatures",
                "condition": "kills",
                "threshold": count,
                "title": title,
            }
            for count, title in [
                (1, "Première victoire"),
                (10, "Chasseur"),
                (50, "Fléau des gobelins"),
                (100, "Gardien des chemins"),
            ]
        ],
    ],
}
CONDITIONS = (
    "silent",
    "untouched",
    "fast",
    "higher",
    "superiority",
    "inferiority",
    "level",
    "kills",
    "victories",
    "craft",
    "quests",
    "discover",
)


def number(value, minimum, maximum):
    return (
        type(value) in (int, float)
        and math.isfinite(value)
        and minimum <= value <= maximum
    )


def is_hunt(quest):
    return (
        quest.get("category") == "tutorial"
        or quest["id"] == "mira_hunt"
        or "mira_hunt" in quest.get("previous_ids", [])
    )


QUEST_CATEGORIES = (
    "hunt",
    "boss",
    "crafting",
    "upgrade",
    "standard",
    "main",
    "side",
    "tutorial",
    "investigation",
    "exploration",
    "service",
    "encounter",
    "dialogue",
)
QUEST_KINDS = ("kill", "craft", "upgrade", "story")
QUEST_TYPES = ("main", "side", "tutorial")


def quest_type(quest):
    """Keep narrative importance separate from objective category and recurrence."""
    category = quest.get("category")
    return quest.get("quest_type", category if category in QUEST_TYPES else "side")


def _validate_world_rules(data):
    limits = {
        "repop_seconds": (1, 86400),
        "mob_xp": (0, 100000),
        "xp_base": (1, 100000),
        "xp_exponent": (1, 5),
        "merchant_stay_hours": (0.1, 168),
        "player_vision": (1, 64),
        "guild_max_members": (2, 500),
        "starting_gold": (0, 1000000000),
        "trade_max_quantity": (1, 1000000),
        "trade_max_gold": (0, 1000000000),
    }
    if (
        not isinstance(data["world"], dict)
        or set(data["world"]) - {"day_cycle_real_seconds", "night_vision_factor"}
        != set(limits) | {"pvp_enabled"}
        or type(data["world"].get("pvp_enabled")) is not bool
    ):
        raise ValueError("Paramètres du monde invalides.")
    cycle = data["world"].get("day_cycle_real_seconds", 0)
    if type(cycle) is not int or not (cycle == 0 or 60 <= cycle <= 86400):
        raise ValueError("Cycle jour/nuit : 0 ou 60 à 86400 secondes réelles.")
    if not number(data["world"].get("night_vision_factor", 0.42), 0.1, 1):
        raise ValueError("Vision nocturne : fraction entre 0,1 et 1.")
    for key, (low, high) in limits.items():
        if not number(data["world"][key], low, high):
            raise ValueError(f"{key} : valeur entre {low} et {high}.")
    for key in (
        "player_vision",
        "mob_xp",
        "guild_max_members",
        "starting_gold",
        "trade_max_quantity",
        "trade_max_gold",
    ):
        if type(data["world"][key]) is not int:
            raise ValueError(f"{key} : nombre entier requis.")


def _validate_contracts(data):
    contracts = data["endgame"]
    if not isinstance(contracts, list) or len(contracts) > 200:
        raise ValueError("200 contrats endgame maximum.")
    endgame_ids = set()
    for item in contracts:
        if not isinstance(item, dict) or set(item) - {
            "previous_ids",
            "reward_bronze",
        } != {
            "id",
            "name",
            "kind",
            "target",
            "zone",
            "count",
            "min_level",
            "reward_xp",
            "repeatable",
        }:
            raise ValueError("Contrat endgame invalide.")
        if (
            not isinstance(item["id"], str)
            or not re.fullmatch(r"[a-z0-9_]{1,64}", item["id"])
            or item["id"] in endgame_ids
        ):
            raise ValueError("Identifiant endgame invalide ou dupliqué.")
        previous = item.get("previous_ids", [])
        if not isinstance(previous, list) or any(
            not isinstance(key, str)
            or not re.fullmatch(r"[a-z0-9_]{1,64}", key)
            or key in endgame_ids
            for key in previous
        ):
            raise ValueError("Ancien identifiant endgame invalide ou dupliqué.")
        endgame_ids.update([item["id"], *previous])
        if (
            not isinstance(item["name"], str)
            or not 1 <= len(item["name"]) <= 100
            or item["kind"] not in ("kill", "craft")
            or not isinstance(item["target"], str)
            or not 1 <= len(item["target"]) <= 80
            or not isinstance(item["zone"], str)
        ):
            raise ValueError("Cible ou type de contrat endgame invalide.")
        if (
            type(item["count"]) is not int
            or not 1 <= item["count"] <= 100000
            or type(item["min_level"]) is not int
            or not 1 <= item["min_level"] <= 100
            or type(item["reward_xp"]) is not int
            or not 0 <= item["reward_xp"] <= 10000000
            or type(item["repeatable"]) is not bool
        ):
            raise ValueError("Progression ou récompense endgame invalide.")


def _validate_economy(data):
    values = data["economy"]
    if not isinstance(values, list) or len(values) > 500:
        raise ValueError("500 matériaux économiques maximum.")
    economy_ids = set()
    for item in values:
        if (
            not isinstance(item, dict)
            or set(item) != {"id", "name", "buy", "sell"}
            or not isinstance(item.get("id"), str)
            or not re.fullmatch(r"[a-zA-Z0-9_:-]{1,80}", item["id"])
            or item["id"] in economy_ids
        ):
            raise ValueError("Matériau économique invalide ou dupliqué.")
        economy_ids.add(item["id"])
        if (
            not isinstance(item.get("name"), str)
            or not 1 <= len(item["name"]) <= 100
            or type(item.get("buy")) is not int
            or type(item.get("sell")) is not int
            or not 0 <= item["sell"] <= item["buy"] <= 1000000000
        ):
            raise ValueError(
                "Prix économique invalide : vente joueur <= achat joueur, entiers positifs."
            )


def _validate_achievement_target(item):
    if (
        type(item.get("reward_xp", 0)) is not int
        or not 0 <= item.get("reward_xp", 0) <= 10000000
    ):
        raise ValueError("Récompense de succès : XP entière entre 0 et 10000000.")
    if item.get("difficulty", "standard") not in (
        "easy",
        "standard",
        "hard",
        "exceptional",
    ):
        raise ValueError("Difficulté de succès invalide.")
    for key in ("target", "zone", "map"):
        if (
            not isinstance(item.get(key, ""), str)
            or item.get(key)
            and not re.fullmatch(r"[a-z0-9_]{1,64}", item[key])
        ):
            raise ValueError("Cible ou lieu de succès invalide.")
    if item["condition"] != "fast" and type(item["threshold"]) is not int:
        raise ValueError("Le seuil de ce succès doit être entier.")
    if item["condition"] == "level" and (
        item["threshold"] > 100
        or any(item.get(key) for key in ("target", "zone", "map"))
    ):
        raise ValueError("Succès de niveau : seuil 1–100, sans cible ni lieu.")
    if item["condition"] == "discover" and item.get("target"):
        raise ValueError("Une découverte utilise une zone ou une carte, pas une cible.")


def _validate_objectives(data):
    for section in ("quests", "achievements"):
        values = data[section]
        if not isinstance(values, list) or len(values) > 200:
            raise ValueError("200 définitions maximum par catalogue.")
        ids = set()
        for item in values:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("id"), str)
                or not re.fullmatch(r"[a-z0-9_]{1,64}", item["id"])
                or item["id"] in ids
            ):
                raise ValueError("Identifiant invalide ou dupliqué.")
            ids.add(item["id"])
            aliases = item.get("previous_ids", [])
            if (
                not isinstance(aliases, list)
                or len(aliases) > 100
                or any(
                    not isinstance(alias, str)
                    or not re.fullmatch(r"[a-z0-9_]{1,64}", alias)
                    for alias in aliases
                )
                or len(set(aliases)) != len(aliases)
            ):
                raise ValueError("Historique des identifiants invalide.")
            if (
                section == "quests"
                and item.get("category", "standard") not in QUEST_CATEGORIES
            ):
                raise ValueError("Catégorie de quête invalide.")
            for key in (
                ("name", "title")
                if section == "achievements"
                else ("name", "npc", "target", "description")
            ):
                if not isinstance(item.get(key), str) or not 1 <= len(item[key]) <= (
                    2000 if key == "description" else 100
                ):
                    raise ValueError(f"{key} : texte requis.")
            if section == "quests":
                if (
                    item.get("kind") not in QUEST_KINDS
                    or quest_type(item) not in QUEST_TYPES
                    or type(item.get("count")) is not int
                    or not 1 <= item["count"] <= 10000
                    or type(item.get("reward_xp")) is not int
                    or not 0 <= item["reward_xp"] <= 100000
                    or not isinstance(item.get("zone", ""), str)
                ):
                    raise ValueError("Objectif ou récompense de quête invalide.")
                if item.get("kind") == "upgrade" and (
                    type(item.get("upgrade_level", 1)) is not int
                    or not 1 <= item.get("upgrade_level", 1) <= 100
                    or item["count"] != 1
                ):
                    raise ValueError(
                        "Amélioration : palier entier de 1 à 100 et un équipement requis."
                    )
            elif item.get("condition") not in CONDITIONS or not number(
                item.get("threshold"), 0.01, 100000
            ):
                raise ValueError("Condition de succès invalide.")
            if section == "achievements":
                _validate_achievement_target(item)
    for section in ("quests", "achievements"):
        owners = {}
        for item in data[section]:
            for identifier in [item["id"], *item.get("previous_ids", [])]:
                if identifier in owners and owners[identifier] != item["id"]:
                    raise ValueError(
                        "Identifiant déjà utilisé ou réservé par un renommage."
                    )
                owners[identifier] = item["id"]


def _validate_quest_requirements(data):
    quests = {q["id"]: q for q in data["quests"]}
    achievements = {a["id"] for a in data["achievements"]}
    for quest in quests.values():
        requirements = quest.get("requirements", {})
        if (
            not isinstance(requirements, dict)
            or set(requirements) - {"level", "achievements", "quests"}
            or type(requirements.get("level", 1)) is not int
            or not 1 <= requirements.get("level", 1) <= 100
        ):
            raise ValueError("Prérequis de quête : niveau entier entre 1 et 100.")
        for key, known in [("quests", quests), ("achievements", achievements)]:
            identifiers = requirements.get(key, [])
            if (
                not isinstance(identifiers, list)
                or len(identifiers) > 200
                or any(
                    not isinstance(identifier, str) or identifier not in known
                    for identifier in identifiers
                )
                or len(set(identifiers)) != len(identifiers)
            ):
                raise ValueError("Prérequis : quête ou succès inconnu ou dupliqué.")
    _validate_requirement_cycles(quests, data["achievements"])


def _validate_requirement_cycles(quests, achievements):
    graph = {}
    for identifier, quest in quests.items():
        requirements = quest.get("requirements", {})
        graph["quest:" + identifier] = [
            *("quest:" + key for key in requirements.get("quests", [])),
            *("achievement:" + key for key in requirements.get("achievements", [])),
        ]
    for achievement in achievements:
        target = achievement.get("target")
        graph["achievement:" + achievement["id"]] = (
            ["quest:" + target]
            if achievement["condition"] == "quests" and target in quests
            else []
        )
    visited, active = set(), set()

    def check(identifier):
        if identifier in active:
            raise ValueError(
                "Cycle dans les prérequis de quêtes et de succès : " + identifier
            )
        if identifier in visited:
            return
        active.add(identifier)
        for dependency in graph.get(identifier, []):
            check(dependency)
        active.remove(identifier)
        visited.add(identifier)

    for identifier in graph:
        check(identifier)


def _validate_currency_rewards(data):
    for definition in [*data["quests"], *data["endgame"]]:
        if (
            type(definition.get("reward_bronze", 0)) is not int
            or not 0 <= definition.get("reward_bronze", 0) <= 1000000000
        ):
            raise ValueError(
                "Récompense monétaire : entier de 0 à 1 000 000 000 bronze requis."
            )


def validate_content(data):
    if not isinstance(data, dict) or set(data) - {
        "classes",
        "skills",
        "templates",
        "gameplay",
        "narrative",
        "interface",
        "sprites",
    } != set(DEFAULTS):
        raise ValueError("Sections monde, quêtes et succès requises.")
    _validate_world_rules(data)
    _validate_contracts(data)
    _validate_economy(data)
    _validate_objectives(data)
    _validate_currency_rewards(data)
    _validate_quest_requirements(data)
    from .narrative_catalog import validate as validate_narrative

    validate_narrative(data)
    from .sprite_catalog import catalog as sprite_catalog
    from .sprite_catalog import validate as validate_sprites

    validate_sprites(sprite_catalog(data))
    for section in ("classes", "skills"):
        if section in data and not isinstance(data[section], list):
            raise ValueError("Catalogue de classes/compétences invalide.")
    if "templates" in data:
        from jeuxRPG._class.res.character.class_models import (
            validate as validate_templates,
        )

        validate_templates(data["templates"])
    from .gameplay_catalog import DEFAULTS as gameplay_defaults
    from .gameplay_catalog import validate as validate_gameplay

    result = deepcopy(data)
    from .interface_catalog import settings as interface_settings

    result["interface"] = interface_settings(result)
    result["gameplay"] = validate_gameplay(result.get("gameplay", gameplay_defaults))
    known_classes = {
        item["id"]
        for item in result.get("templates", {}).get("classes", [])
        if item.get("playable")
    }
    known_classes.update(item["id"] for item in result.get("classes", []))
    for recipe in result["gameplay"]["recipes"].values():
        if set(recipe.get("classes", [])) - known_classes:
            raise ValueError("Recette : classe autorisee inconnue ou non jouable.")
    return result


def content_path():
    from jeuxRPG.catalog_paths import catalog_path

    return catalog_path("content.json")


def load_content(path=None):
    path = Path(path) if path else content_path()
    if not path.exists():
        return validate_content(DEFAULTS)
    from jeuxRPG.catalog_paths import catalog_limit

    if path.stat().st_size > catalog_limit("content.json"):
        raise ValueError("Catalogue de contenu trop volumineux.")
    data = json.loads(path.read_text(encoding="utf-8"))
    result = data.get("content", data)
    result.setdefault("endgame", deepcopy(DEFAULTS["endgame"]))
    for quest in result.get("quests", []):
        previous_role = quest.pop("role", None)
        if (
            previous_role == "tutorial_hunt"
            or quest.get("id") == "mira_hunt"
            or "mira_hunt" in quest.get("previous_ids", [])
        ):
            quest.setdefault("category", "tutorial")
    result.setdefault("economy", deepcopy(DEFAULTS["economy"]))
    result.setdefault("world", {})
    for key, value in DEFAULTS["world"].items():
        result["world"].setdefault(key, value)
    from jeuxRPG._class.res.character.class_models import load as load_templates

    result["templates"] = load_templates(
        None if os.environ.get("RPG_CLASSES_FILE") else path.parent
    )
    return validate_content(result)


DATA = load_content()
WORLD = DATA["world"]
HUNT = next((q for q in DATA["quests"] if is_hunt(q)), None)


def gameplay(data=None):
    from .gameplay_catalog import DEFAULTS as gameplay_defaults

    return (DATA if data is None else data).get("gameplay", gameplay_defaults)


def quest_states(party):
    states = party.setdefault("custom_quests", {})
    for quest in DATA["quests"]:
        for alias in quest.get("previous_ids", []):
            if alias not in states or alias == quest["id"]:
                continue
            previous = states.pop(alias)
            current = states.get(quest["id"])
            if current is None:
                states[quest["id"]] = previous
            else:
                current["progress"] = max(
                    current.get("progress", 0), previous.get("progress", 0)
                )
                if previous.get("status") == "completed":
                    current["status"] = "completed"
    for quest in DATA["quests"]:
        if not is_hunt(quest):
            continue
        if quest["id"] not in states and party.get("quest") in ("active", "completed"):
            states[quest["id"]] = {
                "status": party["quest"],
                "progress": min(quest["count"], party.get("kills", 0)),
            }
    return states


def quest_event(party, kind, target, zone=None, level=None, player=None):
    from . import narrative

    if narrative.enabled():
        narrative.event(party, kind, target, zone, level, player)
        return
    states = quest_states(party)
    for quest in DATA["quests"]:
        state = states.get(quest["id"])
        if (
            state
            and state["status"] == "active"
            and not missing_quest_requirements(party, quest)
            and quest["kind"] == kind
            and quest["target"] == target
            and (
                kind != "upgrade"
                or level is not None
                and level >= quest.get("upgrade_level", 1)
            )
            and (
                not quest.get("zone")
                or quest["zone"]
                in (zone, party.get("field_map"), party.get("position"))
            )
            and (
                not quest.get("map")
                or quest["map"] == (party.get("field_map") or party.get("position"))
            )
        ):
            state["progress"] = min(quest["count"], state["progress"] + 1)


def missing_quest_requirements(party, quest):
    states = quest_states(party)
    definitions = {item["id"]: item for item in DATA["quests"]}
    return [
        "quête à terminer : " + definitions[identifier]["name"]
        for identifier in quest.get("requirements", {}).get("quests", [])
        if states.get(identifier, {}).get("status") != "completed"
    ]


def missing_requirements(party, quest):
    from . import achievements

    requirements = quest.get("requirements", {})
    missing = []
    level = requirements.get("level", 1)
    below = [
        character["name"]
        for character in party["characters"].values()
        if character["level"] < level
    ]
    if below:
        missing.append(f"niveau {level} requis pour : {', '.join(below)}")
    definitions = {item["id"]: item for item in DATA["achievements"]}
    for identifier in requirements.get("achievements", []):
        definition = definitions[identifier]
        if not achievements.unlocked(party, definition):
            missing.append("succès requis : " + definition["name"])
    missing.extend(missing_quest_requirements(party, quest))
    return missing


def equipment_quest_progress(party, quest):
    if quest["kind"] not in ("craft", "upgrade"):
        return 0
    matches = sum(
        piece.get("recipe") == quest["target"]
        and (
            quest["kind"] == "craft"
            or piece.get("level", 0) >= quest.get("upgrade_level", 1)
        )
        for equipment in party.get("equipment", {}).values()
        if isinstance(equipment, dict)
        for piece in equipment.values()
        if isinstance(piece, dict)
    )
    return min(quest["count"], matches)


def quest_dialogue(party, npc):
    from . import economy
    from .tutorial import pack, unpack

    messages = []
    states = quest_states(party)
    definitions = {quest["id"]: quest for quest in DATA["quests"]}
    depths = {}

    def depth(identifier):
        if identifier not in depths:
            depths[identifier] = 1 + max(
                (
                    depth(parent)
                    for parent in definitions[identifier]
                    .get("requirements", {})
                    .get("quests", [])
                ),
                default=-1,
            )
        return depths[identifier]

    offered = sorted(
        (quest for quest in DATA["quests"] if quest["npc"] == npc),
        key=lambda quest: depth(quest["id"]),
    )
    for quest in offered:
        state = states.get(quest["id"])
        if state and state["status"] == "completed":
            continue
        missing = (
            missing_requirements(party, quest)
            if state is None
            else missing_quest_requirements(party, quest)
        )
        if missing:
            messages.append(f"{quest['name']} inaccessible : {' ; '.join(missing)}.")
            continue
        if state:
            state["progress"] = max(
                state["progress"], equipment_quest_progress(party, quest)
            )
        if state is None:
            progress = equipment_quest_progress(party, quest)
            states[quest["id"]] = {"status": "active", "progress": progress}
            messages.append(
                f"Quête acceptée : {quest['name']} · {quest['description']}"
            )
        elif state["status"] == "active" and state["progress"] >= quest["count"]:
            state["status"] = "completed"
            from . import achievements

            achievements.event(party, "quests", quest["id"])
            for key, data in party["characters"].items():
                actor = unpack(data)
                if quest["reward_xp"]:
                    actor.gain_exp(quest["reward_xp"])
                party["characters"][key] = pack(actor)
                economy.reward(party, key, quest)
            messages.append(
                f"Quête terminée : {quest['name']} · {quest['reward_xp']} XP{economy.reward_text(quest)} par joueur."
            )
        elif state["status"] == "active":
            messages.append(f"{quest['name']} : {state['progress']}/{quest['count']}.")
    return messages


def quest_journal(party, player=None):
    from . import narrative

    if player is not None and narrative.enabled():
        return narrative.journal(party, player)
    quest_states(party)
    return [
        {
            **deepcopy(quest),
            **party.get("custom_quests", {}).get(
                quest["id"], {"status": "available", "progress": 0}
            ),
            **(
                {
                    "status": "locked",
                    "missing_requirements": missing_quest_requirements(party, quest),
                }
                if party["custom_quests"][quest["id"]]["status"] != "completed"
                and missing_quest_requirements(party, quest)
                else {}
            ),
        }
        for quest in DATA["quests"]
        if quest["id"] in party.get("custom_quests", {})
    ]


def endgame_states(party):
    states = party.setdefault("endgame", {})
    for contract in DATA.get("endgame", []):
        if contract["id"] not in states:
            old = next(
                (
                    states.pop(key)
                    for key in contract.get("previous_ids", [])
                    if key in states
                ),
                None,
            )
            states[contract["id"]] = old or {
                "progress": 0,
                "completions": 0,
                "claimed": False,
            }
    return states


def endgame_event(party, kind, target, zone=None):
    if party.get("step") != "complete":
        return
    states = endgame_states(party)
    minimum = min(
        (
            character.get("level", 1)
            for character in party.get("characters", {}).values()
        ),
        default=1,
    )
    for contract in DATA.get("endgame", []):
        state = states[contract["id"]]
        if (
            state.get("claimed")
            and not contract["repeatable"]
            or minimum < contract["min_level"]
        ):
            continue
        if (
            contract["kind"] == kind
            and contract["target"] == target
            and (
                not contract["zone"]
                or contract["zone"]
                in (zone, party.get("field_map"), party.get("position"))
            )
        ):
            state["progress"] = min(contract["count"], state.get("progress", 0) + 1)


def endgame_view(party):
    states = endgame_states(party)
    minimum = min(
        (
            character.get("level", 1)
            for character in party.get("characters", {}).values()
        ),
        default=1,
    )
    return [
        {
            **deepcopy(contract),
            **deepcopy(states[contract["id"]]),
            "status": "locked"
            if party.get("step") != "complete" or minimum < contract["min_level"]
            else "completed"
            if states[contract["id"]].get("claimed") and not contract["repeatable"]
            else "claimable"
            if states[contract["id"]].get("progress", 0) >= contract["count"]
            else "active",
        }
        for contract in DATA.get("endgame", [])
    ]


def claim_endgame(party, identifier, error):
    from . import economy

    contract = next(
        (item for item in DATA.get("endgame", []) if item["id"] == identifier), None
    )
    if contract is None:
        raise error("unknown_endgame", "Contrat endgame inconnu.", 404)
    if party.get("step") != "complete":
        raise error(
            "endgame_locked", "Terminez le tutoriel avant les contrats endgame.", 409
        )
    if party.get("battle") or party.get("transit"):
        raise error(
            "endgame_busy",
            "Terminez le combat ou le trajet avant de recevoir une récompense.",
            409,
        )
    state = endgame_states(party)[identifier]
    minimum = min(
        (
            character.get("level", 1)
            for character in party.get("characters", {}).values()
        ),
        default=1,
    )
    if minimum < contract["min_level"]:
        raise error("endgame_level", f"Niveau {contract['min_level']} requis.", 409)
    if state.get("claimed") and not contract["repeatable"]:
        raise error("endgame_claimed", "Ce contrat a déjà été validé.", 409)
    if state.get("progress", 0) < contract["count"]:
        raise error("endgame_incomplete", "Objectif endgame incomplet.", 409)
    from .tutorial import pack, unpack

    for key, data in party["characters"].items():
        actor = unpack(data)
        if contract["reward_xp"]:
            actor.gain_exp(contract["reward_xp"])
        party["characters"][key] = pack(actor)
        economy.reward(party, key, contract)
    state["completions"] = state.get("completions", 0) + 1
    if contract["repeatable"]:
        state["progress"] = 0
    else:
        state["claimed"] = True
    return f"Contrat terminé : {contract['name']} · {contract['reward_xp']} XP{economy.reward_text(contract)} par joueur."


def validate_references(data, mobs, maps):
    from .faction_relations import validate_references as validate_factions
    from .locality_economy import validate_references as validate_local_economy
    from .narrative_catalog import validate as validate_narrative
    from .npc_wealth import validate_sponsorship_references
    from .religion import validate_references as validate_religion

    validate_narrative(data, maps)
    validate_factions(maps)
    validate_local_economy(data.get("economy", []), maps)
    validate_sponsorship_references(data, maps)
    validate_religion(data.get("gameplay", {}), maps)
    from .gameplay_catalog import DEFAULTS as gameplay_defaults

    RECIPES = data.get("gameplay", gameplay_defaults)["recipes"]
    from .map_building import zone_of

    zones = {zone_of(maps, identifier) for identifier in maps}
    for contract in data["endgame"]:
        if contract["kind"] == "kill" and contract["target"] not in mobs:
            raise ValueError(contract["name"] + " : espèce endgame inconnue.")
        if contract["kind"] == "craft" and contract["target"] not in RECIPES:
            raise ValueError(contract["name"] + " : recette endgame inconnue.")
        if contract.get("zone") and contract["zone"] not in maps.keys() | zones:
            raise ValueError(contract["name"] + " : zone endgame inconnue.")
    for definition in [*data["quests"], *data["achievements"]]:
        if definition.get("zone") and definition["zone"] not in (
            maps.keys() | zones if "kind" in definition else zones
        ):
            raise ValueError(
                definition["name"] + " : zone de rattachement introuvable."
            )
        if definition.get("map") and definition["map"] not in maps:
            raise ValueError(definition["name"] + " : carte introuvable.")
        if (
            definition.get("zone")
            and definition.get("map")
            and zone_of(maps, definition["map"]) != definition["zone"]
            and definition["map"] != definition["zone"]
        ):
            raise ValueError(
                definition["name"]
                + " : la carte ne fait pas partie de la zone choisie."
            )
    npcs = {site["id"] for value in maps.values() for site in value.get("sites", [])}
    for quest in data["quests"]:
        if quest["npc"] not in npcs or quest["target"] not in (
            mobs
            if quest["kind"] == "kill"
            else data.get("narrative", {}).get("facts", {})
            if quest["kind"] == "story"
            else RECIPES
        ):
            raise ValueError(quest["name"] + " : PNJ ou objectif de quête introuvable.")
        if (
            quest["kind"] == "upgrade"
            and quest.get("upgrade_level", 1)
            > data.get("gameplay", gameplay_defaults)["rules"]["forge"]["max_level"]
        ):
            raise ValueError(
                quest["name"] + " : palier supérieur au maximum de la forge."
            )
    quests = {item["id"] for item in data["quests"]}
    for definition in data["achievements"]:
        target = definition.get("target")
        condition = definition["condition"]
        known = (
            RECIPES
            if condition == "craft"
            else quests
            if condition == "quests"
            else mobs
        )
        if target and target not in known:
            raise ValueError(definition["name"] + " : cible de succès introuvable.")
        if condition == "discover" and definition.get("zone") and definition.get("map"):
            raise ValueError(
                definition["name"]
                + " : choisissez une zone ou une carte pour la découverte."
            )
        if (
            condition == "quests"
            and target
            or condition == "discover"
            and (definition.get("map") or definition.get("zone"))
        ) and definition["threshold"] > 1:
            raise ValueError(
                definition["name"]
                + " : cet objectif unique ne peut avoir un seuil supérieur à 1."
            )
    return True
