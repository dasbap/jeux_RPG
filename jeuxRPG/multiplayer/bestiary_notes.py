"""Observed abilities and purchased notes are separate from hunting knowledge."""

from copy import deepcopy

from . import content

DEFAULT_RULES = {
    "first_kills": 1,
    "familiar_kills": 5,
    "expert_kills": 15,
    "guild_info_bronze": 40,
}


def rules():
    values = content.gameplay()["rules"].get("bestiary")
    return values if values and values.get("enabled", True) else None


def notes(party, player):
    return party.get("bestiary_notes", {}).get(player, {})


def _total(value):
    if isinstance(value, dict):
        return sum(_total(item) for item in value.values())
    return max(0, value) if type(value) is int else 0


def knowledge(party, player, species):
    settings = rules() or DEFAULT_RULES
    personal = party.get("narrative_state", {}).get(player, {})
    history = personal.get(
        "history", party.get("achievements", {}).get("counters", {}).get("kills", {})
    )
    kills = _total(history.get(species, {}))
    thresholds = [
        settings[key] for key in ("first_kills", "familiar_kills", "expert_kills")
    ]
    level = sum(kills >= threshold for threshold in thresholds)
    return {
        "kills": kills,
        "level": level,
        "next_kills": thresholds[level] if level < len(thresholds) else None,
        "purchased": bool(notes(party, player).get(species, {}).get("purchased")),
    }


def remember_ability(party, player, species, ability):
    saved = (
        party.setdefault("bestiary_notes", {})
        .setdefault(player, {})
        .setdefault(species, {"abilities": []})
    )
    saved["abilities"] = sorted(set(saved.get("abilities", [])) | {ability})


def observe(party, mob, ability):
    if not rules() or not mob.get("mob_id"):
        return
    from . import tactics

    for player, actor in party["characters"].items():
        if actor["stats"]["hp"]["current"] > 0 and tactics.visible(party, player, mob):
            remember_ability(
                party,
                player,
                mob["mob_id"],
                ability.get("native") or ability.get("skill_id", ability["name"]),
            )


def filter_entry(party, player, entry):
    result = deepcopy(entry)
    if not rules():
        return result
    known = knowledge(party, player, entry["id"])
    result["knowledge"] = known
    if known["purchased"]:
        from .fields import MAPS
        from .map_building import spawners

        habitats = [
            {"id": key, "name": definition["name"], "source": "guild"}
            for key, definition in MAPS.items()
            if any(spawn["mob_id"] == entry["id"] for spawn in spawners(definition))
        ]
        if habitats:
            result["spawn_maps"] = habitats
        return result
    if known["level"] < 1:
        result.update(
            rank=None,
            hp=dict.fromkeys(entry["hp"]),
            xp=dict.fromkeys(entry["xp"]),
            loot=[],
            attack_name=None,
            attack_range=None,
            behavior=None,
        )
    if known["level"] < 2:
        result.update(
            stats=dict.fromkeys(entry["stats"]), weaknesses=[], resistances=[]
        )
    if known["level"] < 3:
        result["rare_loot"] = []
        result["loot"] = [
            {**item, "chance": None, "attempts": None} for item in result["loot"]
        ]
    observed = notes(party, player).get(entry["id"], {}).get("abilities", [])
    result["abilities"] = [
        deepcopy(ability)
        for ability in entry.get("abilities", [])
        if (ability.get("native") or ability.get("skill_id", ability["name"]))
        in observed
    ]
    return result


def guilds_nearby(party, player):
    from . import economy, fields

    if not rules() or economy.lock_reason(party, player):
        return []
    sites = (
        fields.interactions(party, player)
        if party.get("field_map")
        else [
            site
            for definition in fields.MAPS.values()
            for site in definition.get("sites", [])
            if site["id"] == party["position"]
        ]
    )
    return [site for site in sites if site.get("lore_seller")]


def lore_price(species):
    from .map_building import MOBS
    from .mob_rules import RANKS, resolve

    rank = resolve(MOBS, species)["rank"]
    return (rules() or DEFAULT_RULES)["guild_info_bronze"] * 2 ** list(
        reversed(RANKS)
    ).index(rank)


def guild_view(party, player):
    sites = guilds_nearby(party, player)
    if not sites:
        return None
    from .map_building import MOBS

    return {
        "npc": sites[0]["id"],
        "name": sites[0]["name"],
        "offers": [
            {
                "id": key,
                "name": definition["name"],
                "price": lore_price(key),
                "purchased": bool(notes(party, player).get(key, {}).get("purchased")),
            }
            for key, definition in MOBS.items()
        ],
    }


def command(party, player, params, now, error):
    from . import money, tutorial
    from .free_movement import report_attack_position
    from .map_building import MOBS

    if party.get("battle"):
        report_attack_position(
            party,
            player,
            params,
            tutorial.unpack(party["characters"][player]),
            now,
            error,
        )
    if params["npc"] not in {site["id"] for site in guilds_nearby(party, player)}:
        raise error(
            "wrong_location", "Consultez les relevés au comptoir de la guilde.", 409
        )
    species = params["species"]
    if not isinstance(species, str) or species not in MOBS:
        raise error(
            "unknown_species",
            "Ces relevés ne concernent aucune créature connue de la guilde.",
            409,
        )
    price = lore_price(species)
    if type(params["unit_price"]) is not int or params["unit_price"] != price:
        raise error("price_changed", "Le prix de ces relevés a changé.", 409)
    if notes(party, player).get(species, {}).get("purchased"):
        raise error("already_known", "Vous possédez déjà ces relevés.", 409)
    if party["gold"][player] < price:
        raise error(
            "missing_gold", "Vous ne disposez pas de la monnaie nécessaire.", 409
        )
    party["gold"][player] -= price
    saved = (
        party.setdefault("bestiary_notes", {})
        .setdefault(player, {})
        .setdefault(species, {"abilities": []})
    )
    saved["purchased"] = True
    return [
        f"Les relevés de la guilde ont été copiés dans votre carnet · {money.label(price)}."
    ], False
