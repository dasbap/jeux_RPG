LOCALITY_BIOMES = ("village", "town", "city")


def validate(definition):
    policy = definition.get("local_economy")
    if policy is None:
        return
    if definition.get("biome") not in LOCALITY_BIOMES:
        raise ValueError("Économie locale : localité requise.")
    if not isinstance(policy, dict) or set(policy) != {"production", "goods"}:
        raise ValueError("Économie locale invalide.")
    production = policy["production"]
    if not isinstance(production, dict) or set(production) != {
        "food",
        "wood",
        "stone",
        "gold",
    }:
        raise ValueError("Production locale invalide.")
    if any(type(value) is not int or value < 0 for value in production.values()):
        raise ValueError("Production locale : entier positif ou nul requis.")
    goods = policy["goods"]
    if not isinstance(goods, list) or any(
        not isinstance(item, str) or not item for item in goods
    ):
        raise ValueError("Marchandises locales invalides.")
    if len(goods) != len(set(goods)):
        raise ValueError("Marchandises locales dupliquées.")


def validate_references(prices, maps):
    from .living_world_catalog import trade_goods

    policies = {
        key: definition
        for key, definition in maps.items()
        if definition.get("local_economy") is not None
    }
    if not policies:
        return
    available = trade_goods(prices).keys()
    for key, definition in policies.items():
        validate(definition)
        if definition.get("settlement", key) != key:
            raise ValueError(
                f"{key} : configurez la production sur la carte de la localité."
            )
        unknown = set(definition["local_economy"]["goods"]) - available
        if unknown:
            raise ValueError(
                f"{key} : marchandises hors du marché local : {', '.join(sorted(unknown))}."
            )


def policy_for(town_id):
    from . import fields

    return fields.MAPS.get(town_id, {}).get("local_economy")


def produce(town, policy):
    production = policy["production"]
    for key in ("food", "wood", "stone", "gold"):
        town[key] += min(production[key], max(0, 500 - town[key]))


def produce_goods(town, allowed):
    for key in town["goods"]:
        if key in allowed and town["food"] and town["goods"][key] < 50:
            town["food"] -= 1
            town["goods"][key] += 1
