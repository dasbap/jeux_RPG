from copy import deepcopy


def validate_account(account):
    if not isinstance(account, dict) or set(account) != {"gold", "stock"}:
        raise ValueError("Compte PNJ invalide.")
    if type(account["gold"]) is not int or account["gold"] < 0:
        raise ValueError("Monnaie PNJ invalide.")
    stock = account["stock"]
    if not isinstance(stock, dict) or any(
        not isinstance(item, str) or type(count) is not int or count < 0
        for item, count in stock.items()
    ):
        raise ValueError("Possessions PNJ invalides.")


def configuration(npc):
    from . import fields

    for definition in fields.MAPS.values():
        for site in definition.get("sites", []):
            if site["id"] == npc:
                return site.get("merchant_economy", site.get("npc_wealth"))
    return None


def fund_reward(party, npc, amount, error):
    ledger = party.get("_merchant_ledger")
    if ledger is None or not amount:
        return
    initial = configuration(npc)
    if initial is None:
        return
    account = deepcopy(ledger.get(npc, initial))
    if account["gold"] < amount:
        raise error(
            "npc_funds", "Ce PNJ ne dispose pas encore de la récompense promise.", 409
        )
    account["gold"] -= amount
    ledger[npc] = account
