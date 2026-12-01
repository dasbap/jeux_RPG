"""Shared bag capacity and carried mass; currency remains stored in bronze."""

import math

from . import content, money


def rules():
    return content.gameplay()["rules"].get("inventory")


def level(party, player):
    value = party.get("bags", {}).get(player, 0)
    return min(rules()["upgrade_levels"], max(0, value if type(value) is int else 0))


def capacity(party, player):
    settings = rules()
    return (
        settings["bag_slots"] + level(party, player) * settings["upgrade_slots"]
        if settings
        else None
    )


def item(identifier):
    definition = content.gameplay()["materials"].get(identifier, {})
    return {
        "id": identifier,
        "name": definition.get("name", identifier),
        "stack_limit": definition.get("stack_limit", 5),
        "weight_grams": definition.get("weight_grams", 100),
        "category": definition.get("category", "loot"),
    }


def used_slots(party, player, inventory=None, stored=None):
    inventory = party["inventory"][player] if inventory is None else inventory
    stored = (
        party.get("stored_equipment", {}).get(player, {}) if stored is None else stored
    )
    return len(stored) + sum(
        math.ceil(quantity / item(key)["stack_limit"])
        for key, quantity in inventory.items()
        if quantity > 0 and item(key)["category"] != "quest"
    )


def ensure_fits(party, player, additions, error, removals=None, stored=None):
    maximum = capacity(party, player)
    if maximum is None:
        return
    projected = dict(party["inventory"][player])
    for key, quantity in (removals or {}).items():
        projected[key] = projected.get(key, 0) - quantity
    for key, quantity in additions.items():
        projected[key] = projected.get(key, 0) + quantity
    before, after = (
        used_slots(party, player),
        used_slots(party, player, projected, stored),
    )
    if after > maximum and after > before:
        raise error(
            "inventory_full",
            "Le sac est plein. Libérez un emplacement avant de récupérer ces objets.",
            409,
        )


def add(party, player, additions, error):
    ensure_fits(party, player, additions, error)
    inventory = party["inventory"][player]
    for key, quantity in additions.items():
        inventory[key] = inventory.get(key, 0) + quantity


def weight(party, player):
    settings = rules()
    if not settings:
        return 0
    total = settings["bag_weight_grams"]
    total += sum(
        quantity * item(key)["weight_grams"]
        for key, quantity in party["inventory"][player].items()
        if quantity > 0
    )
    recipes = content.gameplay()["recipes"]
    for pieces in (
        party.get("equipment", {}).get(player, {}),
        party.get("stored_equipment", {}).get(player, {}),
    ):
        total += sum(
            recipes.get(piece["recipe"], {}).get("weight_grams", 0)
            for piece in pieces.values()
        )
    total += (
        sum(money.coins(party.get("gold", {}).get(player, 0)).values())
        * settings["coin_weight_grams"]
    )
    return total


def speed_factor(party, player):
    settings = rules()
    if not settings:
        return 1
    soft, grams = settings["soft_load_grams"], weight(party, player)
    hard = soft * settings["stop_load_factor"]
    return max(0, min(1, (hard - grams) / (hard - soft)))


def view(party, player):
    settings = rules()
    if not settings:
        return None
    maximum, used = capacity(party, player), used_slots(party, player)
    items = [
        {**item(key), "quantity": quantity}
        for key, quantity in party["inventory"][player].items()
        if quantity > 0
    ]
    stacks = []
    for definition in items:
        size = (
            definition["stack_limit"]
            if used <= maximum and definition["category"] != "quest"
            else definition["quantity"]
        )
        stacks.extend(
            {**definition, "quantity": min(size, definition["quantity"] - start)}
            for start in range(0, definition["quantity"], size)
        )
    tier = level(party, player)
    return {
        "capacity": maximum,
        "used_slots": used,
        "weight_grams": weight(party, player),
        "soft_load_grams": settings["soft_load_grams"],
        "stop_load_grams": round(
            settings["soft_load_grams"] * settings["stop_load_factor"]
        ),
        "speed_factor": speed_factor(party, player),
        "stacks": stacks,
        "items": items,
        "upgrade_level": tier,
        "upgrade_price": settings["upgrade_bronze"]
        * settings["upgrade_cost_factor"] ** tier
        if tier < settings["upgrade_levels"]
        else None,
    }


def discard(party, player, identifier, quantity, error):
    inventory = party["inventory"][player]
    if item(identifier)["category"] == "quest":
        raise error("quest_item", "Conservez cet objet lié à un engagement.", 409)
    if (
        type(quantity) is not int
        or quantity <= 0
        or inventory.get(identifier, 0) < quantity
    ):
        raise error("missing_materials", "Vous ne possédez pas cette quantité.", 409)
    inventory[identifier] -= quantity
    if not inventory[identifier]:
        del inventory[identifier]
    return [f"{quantity} {item(identifier)['name']} retiré(s) du sac."]


def upgrade(party, player, merchant, error, now=0, bank_permission=None):
    from .economy import lock_reason

    bag = view(party, player)
    if not merchant or not merchant.get("merchant"):
        raise error(
            "not_merchant", "Adressez-vous à un marchand pour remplacer votre sac.", 409
        )
    reason = lock_reason(party, player)
    if reason:
        raise error("trade_busy", reason, 409)
    if not bag or bag["upgrade_price"] is None:
        raise error("max_bag", "Votre sac ne peut pas être amélioré davantage.", 409)
    if not bank_permission and party["gold"][player] < bag["upgrade_price"]:
        raise error("missing_gold", "Monnaie insuffisante.", 409)
    if bank_permission:
        from . import banks

        banks.pay(
            party,
            player,
            merchant["id"],
            "bag_upgrade",
            1,
            bag["upgrade_price"],
            bank_permission,
            now,
            error,
        )
    else:
        party["gold"][player] -= bag["upgrade_price"]
    party.setdefault("bags", {})[player] = bag["upgrade_level"] + 1
    return [f"Sac remplacé : {capacity(party, player)} emplacements."]


def purchase_upgrade(
    party, player, merchant, unit_price, error, now=0, bank_permission=None
):
    if type(unit_price) is not int or unit_price != (view(party, player) or {}).get(
        "upgrade_price"
    ):
        raise error(
            "price_changed",
            "Le prix du sac a changé ; demandez une nouvelle offre.",
            409,
        )
    return upgrade(
        party, player, merchant, error, now=now, bank_permission=bank_permission
    )


def share_loot(party, loot, error):
    for player in party["characters"]:
        ensure_fits(party, player, loot, error)
    for player in party["characters"]:
        add(party, player, loot, error)


def sync(party, now):
    for player, unit in (party.get("battle") or {}).get("players", {}).items():
        if player not in party["characters"]:
            continue
        factor = speed_factor(party, player)
        if factor != unit.get("carry_speed_factor", 1):
            unit.update(position_budget=0, position_budget_at=now)
            if factor == 0:
                unit.update(route=[], motion_axis=[0, 0], motion_until=now)
            unit["carry_speed_factor"] = factor
