from copy import deepcopy

from . import carrying, content, money


def catalogue():
    return deepcopy(content.DATA.get("economy", []))


def prices():
    return {item["id"]: item for item in content.DATA.get("economy", [])}


def migrate(party):
    gold = party.setdefault("gold", {})
    for player in party.get("characters", {}):
        gold.setdefault(player, content.WORLD.get("starting_gold", 0))


def reward(party, player, definition):
    amount = definition.get("reward_bronze", 0)
    if amount:
        migrate(party)
        party["gold"][player] += amount


def reward_text(definition):
    amount = definition.get("reward_bronze", 0)
    return " · " + money.label(amount) if amount else ""


def lock_reason(party, player):
    from . import mob_rules, tactics, tutorial

    actor = tutorial.unpack(party["characters"][player])
    if not actor.is_alive() or actor.is_stunned():
        return "Vous devez être vivant et disponible pour commercer."
    if party.get("transit") or party.get("journey"):
        return "Terminez votre trajet avant de commercer."
    battle = party.get("battle")
    if battle:
        unit = battle.get("players", {}).get(player)
        if not party.get("field_map") or not unit or unit.get("casting"):
            return "Terminez le combat ou l’incantation avant de commercer."
        if any(
            mob_rules.is_hostile(mob)
            and tactics.sees(tactics.PRESETS[battle["preset"]], mob, unit, party)
            for mob in party.get("mobs", [])
        ):
            return "Les ennemis vous menacent : impossible de commercer."
    return ""


def execute(
    party,
    player,
    merchant,
    action,
    item,
    quantity,
    error,
    unit_price=None,
    now=0,
    bank_permission=None,
):
    migrate(party)
    if not merchant or not merchant.get("merchant"):
        raise error("not_merchant", "Ce PNJ ne propose pas de commerce.", 409)
    reason = lock_reason(party, player)
    if reason:
        raise error("trade_busy", reason, 409)
    if type(quantity) is not int or not 1 <= quantity <= content.WORLD.get(
        "trade_max_quantity", 999
    ):
        raise error("invalid_quantity", "Quantité d’échange invalide.")
    from . import forge

    if action == "sell" and item in forge.RECIPES:
        return forge.sell(party, player, item, quantity, unit_price, error)
    definition = prices().get(item)
    if definition is None:
        raise error("unknown_item", "Ce matériau n’est pas coté.")
    if action not in ("buy", "sell"):
        raise error("invalid_command", "Action économique inconnue.")
    if unit_price is not None and (
        type(unit_price) is not int or unit_price != definition[action]
    ):
        raise error(
            "price_changed",
            "Le prix a changé. Vérifiez le nouveau montant avant de confirmer.",
            409,
        )
    inventory = party["inventory"][player]
    if action == "buy":
        total = definition["buy"] * quantity
        if not bank_permission and party["gold"][player] < total:
            raise error("missing_gold", "Monnaie insuffisante.", 409)
        carrying.ensure_fits(party, player, {item: quantity}, error)
        if bank_permission:
            from . import banks

            banks.pay(
                party,
                player,
                merchant["id"],
                "buy:" + item,
                quantity,
                definition["buy"],
                bank_permission,
                now,
                error,
            )
        else:
            party["gold"][player] -= total
        carrying.add(party, player, {item: quantity}, error)
        return [f"Achat : {quantity} {definition['name']} pour {money.label(total)}."]
    if action == "sell":
        if inventory.get(item, 0) < quantity:
            raise error("missing_materials", "Matériaux insuffisants.", 409)
        total = definition["sell"] * quantity
        inventory[item] -= quantity
        party["gold"][player] += total
        return [f"Vente : {quantity} {definition['name']} pour {money.label(total)}."]
    raise error("invalid_command", "Action économique inconnue.")
