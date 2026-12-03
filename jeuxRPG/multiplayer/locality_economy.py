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
