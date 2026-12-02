import hashlib
import json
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


def merchant_availability(merchant, ledger):
    configuration = merchant.get("merchant_economy")
    if configuration is None:
        return None
    account = ledger.get(merchant["id"], configuration)
    return {
        "stock": deepcopy(account["stock"]),
        "equipment": equipment_offers(account),
        "sell_capacity": {
            key: account["gold"] // item["sell"] if item["sell"] else None
            for key, item in prices().items()
        },
    }


def equipment_offer_id(piece):
    encoded = json.dumps(
        piece, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return "used:" + hashlib.sha256(encoded.encode()).hexdigest()


def equipment_offers(account):
    from . import forge

    offers = {}
    for piece in account.get("equipment", []):
        if piece["recipe"] not in forge.RECIPES:
            continue
        identity = equipment_offer_id(piece)
        if identity not in offers:
            offers[identity] = {
                "id": identity,
                "recipe": piece["recipe"],
                "name": piece["name"],
                "level": piece["level"],
                "price": forge.sale_price(piece),
                "quantity": 0,
            }
        offers[identity]["quantity"] += 1
    return list(offers.values())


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


def _sell_equipment(
    party, player, merchant, item, quantity, unit_price, error, account
):
    from . import forge

    if account is None:
        return forge.sell(party, player, item, quantity, unit_price, error)
    piece = forge.owned_piece(party, player, item)
    if piece is None:
        return forge.sell(party, player, item, quantity, unit_price, error)
    price = forge.sale_price(piece)
    if account["gold"] < price:
        raise error("merchant_funds", "Budget marchand insuffisant.", 409)
    purchased = deepcopy(piece)
    messages = forge.sell(party, player, item, quantity, unit_price, error)
    account["gold"] -= price
    account.setdefault("equipment", []).append(purchased)
    party["_merchant_ledger"][merchant["id"]] = account
    return messages


def _buy_material(
    party,
    player,
    merchant,
    item,
    definition,
    quantity,
    error,
    account,
    now,
    bank_permission,
):
    ledger = party.get("_merchant_ledger")
    total = definition["buy"] * quantity
    if account is not None and account["stock"].get(item, 0) < quantity:
        raise error("merchant_stock", "Stock marchand insuffisant.", 409)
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
    if account is not None:
        account["stock"][item] -= quantity
        account["gold"] += total
        ledger[merchant["id"]] = account
    return [f"Achat : {quantity} {definition['name']} pour {money.label(total)}."]


def _sell_material(party, player, merchant, item, definition, quantity, error, account):
    ledger = party.get("_merchant_ledger")
    inventory = party["inventory"][player]
    if inventory.get(item, 0) < quantity:
        raise error("missing_materials", "Matériaux insuffisants.", 409)
    total = definition["sell"] * quantity
    if account is not None and account["gold"] < total:
        raise error("merchant_funds", "Budget marchand insuffisant.", 409)
    if account is not None:
        account["gold"] -= total
        account["stock"][item] = account["stock"].get(item, 0) + quantity
        ledger[merchant["id"]] = account
    inventory[item] -= quantity
    party["gold"][player] += total
    return [f"Vente : {quantity} {definition['name']} pour {money.label(total)}."]


def _buy_equipment(party, player, merchant, item, quantity, unit_price, error, account):
    from . import forge

    if quantity != 1:
        raise error("invalid_quantity", "Achetez une pièce à la fois.", 409)
    if account is None:
        raise error("merchant_stock", "Cette offre n’est plus disponible.", 409)
    pieces = account.get("equipment", [])
    index = next(
        (i for i, piece in enumerate(pieces) if equipment_offer_id(piece) == item),
        None,
    )
    if index is None or pieces[index]["recipe"] not in forge.RECIPES:
        raise error("merchant_stock", "Cette offre n’est plus disponible.", 409)
    piece = pieces[index]
    price = forge.sale_price(piece)
    if type(unit_price) is not int or unit_price != price:
        raise error("price_changed", "Confirmez le prix actuel de la pièce.", 409)
    recipe = piece["recipe"]
    if forge.owned_piece(party, player, recipe):
        raise error("duplicate_equipment", "Vous possédez déjà cette pièce.", 409)
    if party["gold"][player] < price:
        raise error("missing_gold", "Monnaie insuffisante.", 409)
    stored = dict(party.get("stored_equipment", {}).get(player, {}))
    stored[recipe] = deepcopy(piece)
    carrying.ensure_fits(party, player, {}, error, stored=stored)
    party.setdefault("stored_equipment", {})[player] = stored
    known = party.setdefault("known_equipment", {})
    known[player] = sorted(set(known.get(player, [])) | {recipe})
    party["gold"][player] -= price
    account["gold"] += price
    pieces.pop(index)
    party["_merchant_ledger"][merchant["id"]] = account
    return [f"Achat : {piece['name']} +{piece['level']} pour {money.label(price)}."]


def _validate_trade(party, player, merchant, quantity, error):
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


def _merchant_account(party, merchant):
    ledger = party.get("_merchant_ledger")
    configuration = merchant.get("merchant_economy")
    if ledger is None or configuration is None:
        return None
    return deepcopy(ledger.get(merchant["id"], configuration))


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
    _validate_trade(party, player, merchant, quantity, error)
    from . import forge

    account = _merchant_account(party, merchant)
    if action == "sell" and item in forge.RECIPES:
        return _sell_equipment(
            party, player, merchant, item, quantity, unit_price, error, account
        )
    if action == "buy" and isinstance(item, str) and item.startswith("used:"):
        if bank_permission:
            raise error("invalid_command", "Payez cette pièce sur vous.", 409)
        return _buy_equipment(
            party, player, merchant, item, quantity, unit_price, error, account
        )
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
    if action == "buy":
        return _buy_material(
            party,
            player,
            merchant,
            item,
            definition,
            quantity,
            error,
            account,
            now,
            bank_permission,
        )
    return _sell_material(
        party, player, merchant, item, definition, quantity, error, account
    )
