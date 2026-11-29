"""Personal funds are shared across branches; stored objects stay local."""

import heapq
import math
import uuid
from copy import deepcopy

from . import carrying, content, economy, forge, money

DEFAULT_RULES = {
    "transfer_base_bronze": 2,
    "transfer_step_bronze": 1,
    "danger_divisor": 10,
    "large_purchase_bronze": 200,
    "permission_seconds": 30,
}


def rules():
    return content.gameplay()["rules"].get("banks", DEFAULT_RULES)


def branches():
    from . import fields

    return {
        site["id"]: {"id": site["id"], "map": key, "name": site["name"]}
        for key, definition in fields.MAPS.items()
        for site in definition.get("sites", [])
        if site.get("bank")
    }


def account(party, player, create=False):
    if create:
        return party.setdefault("bank_accounts", {}).setdefault(
            player, {"funds": 0, "branches": {}}
        )
    return party.get("bank_accounts", {}).get(player, {"funds": 0, "branches": {}})


def stock(party, player, branch, create=False):
    values = account(party, player, create)["branches"]
    return (
        values.setdefault(branch, {"materials": {}, "equipment": {}})
        if create
        else values.get(branch, {"materials": {}, "equipment": {}})
    )


def nearby(party, player):
    from . import fields

    if economy.lock_reason(party, player):
        return []
    if party.get("field_map"):
        return [
            site["id"]
            for site in fields.interactions(party, player)
            if site.get("bank")
        ]
    return [key for key in branches() if key == party["position"]]


def material_totals(party, player):
    totals = {}
    for branch in account(party, player)["branches"].values():
        for key, quantity in branch["materials"].items():
            totals[key] = totals.get(key, 0) + quantity
    return totals


def equipment_locations(party, player, recipe):
    return [
        key
        for key, branch in account(party, player)["branches"].items()
        if recipe in branch["equipment"]
    ]


def transfer_rate(source, destination):
    from . import fields
    from .map_building import map_level

    sites = branches()
    if source not in sites or destination not in sites or source == destination:
        return None
    start, end = sites[source]["map"], sites[destination]["map"]
    frontier, best = [(0, start)], {start: 0}
    while frontier:
        cost, key = heapq.heappop(frontier)
        if key == end:
            return max(1, math.ceil(cost * rules()["transfer_step_bronze"]))
        if cost > best[key]:
            continue
        definition = fields.MAPS[key]
        for passage in definition.get("exits", []):
            target = passage.get("destination")
            if target not in fields.MAPS:
                continue
            next_cost = (
                cost + 1 + map_level(fields.MAPS, target) / rules()["danger_divisor"]
            )
            if next_cost < best.get(target, math.inf):
                best[target] = next_cost
                heapq.heappush(frontier, (next_cost, target))
    return None


def view(party, player):
    current = nearby(party, player)
    values = account(party, player)
    return {
        "funds": values["funds"],
        "nearby": current,
        "branches": [
            {
                **branch,
                **deepcopy(stock(party, player, key)),
                "transfer_unit_bronze": transfer_rate(key, current[0])
                if current and key != current[0]
                else None,
            }
            for key, branch in branches().items()
        ],
        "transfer_base_bronze": rules()["transfer_base_bronze"],
        "large_purchase_bronze": rules()["large_purchase_bronze"],
    }


def permission(party, player, now):
    value = party.get("bank_permissions", {}).get(player)
    return deepcopy(value) if value and now < value["expires_at"] else None


def _merchant(party, player, identifier, error):
    from . import fields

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
    site = next(
        (site for site in sites if site["id"] == identifier and site.get("merchant")),
        None,
    )
    if not site or economy.lock_reason(party, player):
        raise error(
            "wrong_location", "Adressez-vous au marchand pour autoriser cet achat.", 409
        )
    return site


def authorize(party, player, npc, item, quantity, unit_price, now, error):
    _merchant(party, player, npc, error)
    _quantity(quantity, error)
    if item == "bag_upgrade":
        quote = (
            (carrying.view(party, player) or {}).get("upgrade_price")
            if quantity == 1
            else None
        )
    else:
        quote = (
            economy.prices().get(item[4:], {}).get("buy")
            if isinstance(item, str) and item.startswith("buy:")
            else None
        )
    if type(unit_price) is not int or quote is None or unit_price != quote:
        raise error("price_changed", "Le devis de cet achat a changé.", 409)
    total = unit_price * quantity
    if (
        total < rules()["large_purchase_bronze"]
        or account(party, player)["funds"] < total
    ):
        raise error(
            "bank_funds",
            "Ce paiement exige un achat important et des fonds suffisants en banque.",
            409,
        )
    party.setdefault("bank_permissions", {})[player] = {
        "token": uuid.uuid4().hex,
        "npc": npc,
        "item": item,
        "quantity": quantity,
        "unit_price": unit_price,
        "total": total,
        "expires_at": now + rules()["permission_seconds"],
    }
    return [
        f"Autorisation unique accordée pour {money.label(total)}, limitée à cet achat."
    ]


def pay(party, player, npc, item, quantity, unit_price, token, now, error):
    permit = permission(party, player, now)
    expected = {
        "npc": npc,
        "item": item,
        "quantity": quantity,
        "unit_price": unit_price,
    }
    if (
        not permit
        or permit["token"] != token
        or any(permit[key] != value for key, value in expected.items())
    ):
        raise error(
            "bank_permission",
            "L’autorisation a expiré, a été utilisée ou ne concerne pas cet achat.",
            409,
        )
    if account(party, player)["funds"] < permit["total"]:
        raise error("bank_funds", "Vos fonds bancaires sont insuffisants.", 409)
    account(party, player, True)["funds"] -= permit["total"]
    del party["bank_permissions"][player]


def _quantity(quantity, error):
    if type(quantity) is not int or not 1 <= quantity <= 1000000000:
        raise error(
            "invalid_quantity", "Choisissez une quantité entière positive.", 409
        )


def _coins(party, player, branch, operation, quantity, error):
    values = account(party, player)
    source = party["gold"][player] if operation == "deposit_money" else values["funds"]
    if source < quantity:
        raise error("missing_gold", "Fonds insuffisants pour ce mouvement.", 409)
    values = account(party, player, True)
    direction = 1 if operation == "deposit_money" else -1
    values["funds"] += direction * quantity
    party["gold"][player] -= direction * quantity
    return [f"{'Dépôt' if direction == 1 else 'Retrait'} : {money.label(quantity)}."]


def _deposit(party, player, branch, identifier, quantity, error):
    if identifier.startswith("gear:"):
        recipe = identifier[5:]
        if quantity != 1 or not forge.owned_piece(party, player, recipe):
            raise error(
                "missing_equipment", "Vous ne possédez pas cette pièce sur vous.", 409
            )
        if recipe in stock(party, player, branch)["equipment"]:
            raise error("duplicate_equipment", "Cette pièce est déjà déposée ici.", 409)
        piece = forge.take_piece(party, player, recipe, error)
        stock(party, player, branch, True)["equipment"][recipe] = piece
    else:
        if party["inventory"][player].get(identifier, 0) < quantity:
            raise error(
                "missing_materials", "Vous ne possédez pas cette quantité.", 409
            )
        party["inventory"][player][identifier] -= quantity
        inventory = stock(party, player, branch, True)["materials"]
        inventory[identifier] = inventory.get(identifier, 0) + quantity
    return ["Vos objets sont conservés dans cet établissement."]


def _withdraw(party, player, branch, identifier, quantity, error):
    values = stock(party, player, branch)
    if identifier.startswith("gear:"):
        recipe = identifier[5:]
        if quantity != 1 or recipe not in values["equipment"]:
            raise error("missing_equipment", "Cette pièce n’est pas déposée ici.", 409)
        if forge.owned_piece(party, player, recipe):
            raise error(
                "duplicate_equipment", "Vous possédez déjà cette pièce sur vous.", 409
            )
        projected = dict(party.get("stored_equipment", {}).get(player, {}))
        projected[recipe] = values["equipment"][recipe]
        carrying.ensure_fits(party, player, {}, error, stored=projected)
        party.setdefault("stored_equipment", {})[player] = projected
        del values["equipment"][recipe]
    else:
        if values["materials"].get(identifier, 0) < quantity:
            raise error(
                "missing_materials", "Cette quantité n’est pas déposée ici.", 409
            )
        carrying.add(party, player, {identifier: quantity}, error)
        values["materials"][identifier] -= quantity
    return ["Vos objets ont été retirés dans votre sac."]


def _transport(party, player, source, destination, identifier, quantity, quoted, error):
    rate = transfer_rate(source, destination)
    if rate is None:
        raise error(
            "no_bank_route", "Aucun transport ne relie ces établissements.", 409
        )
    price = rules()["transfer_base_bronze"] + rate * quantity
    if type(quoted) is not int or quoted != price:
        raise error("price_changed", "Le devis de transport a changé.", 409)
    if party["gold"][player] < price:
        raise error("missing_gold", "Vous devez régler le transport en monnaie.", 409)
    origin = stock(party, player, source)
    gear = identifier.startswith("gear:")
    key = identifier[5:] if gear else identifier
    category = "equipment" if gear else "materials"
    if key not in origin[category] or (
        quantity != 1 if gear else origin[category][key] < quantity
    ):
        raise error(
            "missing_materials",
            "Les objets demandés ne sont pas déposés à cette banque.",
            409,
        )
    if gear and key in stock(party, player, destination)["equipment"]:
        raise error(
            "duplicate_equipment", "Cette pièce est déjà déposée à destination.", 409
        )
    target = stock(party, player, destination, True)
    if gear:
        target[category][key] = origin[category].pop(key)
    else:
        origin[category][key] -= quantity
        target[category][key] = target[category].get(key, 0) + quantity
    party["gold"][player] -= price
    return [
        f"Transport réglé : {money.label(price)}. Les objets sont disponibles à cette banque."
    ]


def execute(party, player, params, error, now=0):
    branch, operation, quantity = params["npc"], params["operation"], params["quantity"]
    if operation == "authorize":
        return authorize(
            party,
            player,
            branch,
            params["item"],
            quantity,
            params["unit_price"],
            now,
            error,
        )
    if branch not in nearby(party, player):
        raise error("wrong_location", "Approchez-vous du guichet de la banque.", 409)
    _quantity(quantity, error)
    if operation in ("deposit_money", "withdraw_money"):
        return _coins(party, player, branch, operation, quantity, error)
    if not isinstance(params["item"], str):
        raise error("unknown_item", "Objet invalide.", 409)
    if operation == "deposit":
        return _deposit(party, player, branch, params["item"], quantity, error)
    if operation == "withdraw":
        return _withdraw(party, player, branch, params["item"], quantity, error)
    if operation == "transport":
        return _transport(
            party,
            player,
            params["branch"],
            branch,
            params["item"],
            quantity,
            params["unit_price"],
            error,
        )
    raise error("invalid_command", "Opération bancaire inconnue.", 409)


def command(party, player, params, now, error):
    from . import tutorial
    from .free_movement import report_attack_position

    if party.get("battle"):
        report_attack_position(
            party,
            player,
            params,
            tutorial.unpack(party["characters"][player]),
            now,
            error,
        )
    return execute(party, player, params, error, now), False
