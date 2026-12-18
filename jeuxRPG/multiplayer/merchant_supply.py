from .simulation_copy import clone_simulation_tree


def local_merchants(town_id):
    from . import fields

    for map_id, definition in sorted(fields.MAPS.items()):
        if definition.get("settlement", map_id) != town_id:
            continue
        for site in sorted(definition.get("sites", []), key=lambda item: item["id"]):
            if site.get("merchant") and site.get("merchant_economy") is not None:
                yield site


def restock_account(account, town, targets, goods):
    for item, target in sorted(targets.items()):
        if item not in goods or item not in town["goods"]:
            continue
        price = max(1, goods[item]["sell"])
        quantity = min(
            max(0, target - account["stock"].get(item, 0)),
            town["goods"][item],
            account["gold"] // price,
        )
        if quantity <= 0:
            continue
        account["stock"][item] = account["stock"].get(item, 0) + quantity
        account["gold"] -= quantity * price
        town["goods"][item] -= quantity
        town["gold"] += quantity * price


def restock_local_merchants(state, town_id, goods):
    town = state["towns"][town_id]
    if town["raid"]:
        return
    ledger = state.get("fixed_merchants", {})
    for site in local_merchants(town_id):
        identity = site["id"]
        configuration = site["merchant_economy"]
        if identity not in ledger:
            continue
        account = clone_simulation_tree(ledger[identity])
        restock_account(account, town, configuration["stock"], goods)
        ledger[identity] = account
