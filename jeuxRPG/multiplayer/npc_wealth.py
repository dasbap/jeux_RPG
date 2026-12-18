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


def validate_sponsorships(site):
    if "reward_sponsorships" not in site:
        return
    agreements = site["reward_sponsorships"]
    if (
        site.get("owner")
        or site.get("interaction", "talk") != "talk"
        or not ("npc_wealth" in site or "merchant_economy" in site)
        or not isinstance(agreements, dict)
        or any(
            not isinstance(key, str) or type(amount) is not int or amount <= 0
            for key, amount in agreements.items()
        )
    ):
        raise ValueError("Accords de financement PNJ invalides.")


def validate_sponsorship_references(data, maps):
    from .inns import PRICE

    sites = [
        site for definition in maps.values() for site in definition.get("sites", [])
    ]
    targets = {
        quest["id"]: (quest["npc"], quest.get("reward_bronze", 0))
        for quest in data["quests"]
    }
    targets.update(
        ("coach:" + key, (route["from"], route["fare_bronze"]))
        for key, route in data.get("gameplay", {}).get("coach_routes", {}).items()
    )
    targets.update(
        ("inn:" + site["id"], (site["id"], PRICE)) for site in sites if site.get("inn")
    )
    for site in sites:
        for reference, amount in site.get("reward_sponsorships", {}).items():
            provider, price = targets.get(reference, (None, None))
            if provider is None or provider == site["id"] or amount != price:
                raise ValueError(
                    f"{site['id']} : financement invalide pour {reference}."
                )


def service_sponsor(ledger, provider, key, amount, player):
    candidates = sponsors(provider, key, amount)
    if len(candidates) != 1:
        return None
    payer = candidates[0]
    initial = configuration(payer)
    if initial is None:
        return None
    account = ledger.get(payer, initial)
    if account["gold"] < amount:
        return None
    if player in account.get("sponsorship_claims", {}).get(key, []):
        return None
    return payer


def credit_service(party, provider, amount):
    ledger = party.get("_merchant_ledger")
    if ledger is None or not amount:
        return
    initial = configuration(provider)
    if initial is None:
        return
    account = deepcopy(ledger.get(provider, initial))
    account["gold"] += amount
    ledger[provider] = account


def pay_sponsored_service(party, player, provider, key, amount, error):
    ledger = party.get("_merchant_ledger")
    if ledger is None or service_sponsor(ledger, provider, key, amount, player) is None:
        raise error("price_changed", "Le financement n’est plus disponible.", 409)
    _fund_sponsored_reward(ledger, provider, player, key, amount, error)
    credit_service(party, provider, amount)


def pay_coach(party, player, station, route, fare, expected_cost, error):
    if type(expected_cost) is not int or expected_cost not in (0, fare):
        raise error("price_changed", "Confirmez le tarif de la diligence.", 409)
    if expected_cost == fare:
        if party["gold"][player] < fare:
            raise error(
                "insufficient_funds", "Vous n’avez pas assez de monnaie sur vous.", 409
            )
        party["gold"][player] -= fare
        credit_service(party, station, fare)
        return False
    pay_sponsored_service(party, player, station, "coach:" + route, fare, error)
    return True


def sponsors(npc, quest, amount):
    from . import fields

    return [
        site["id"]
        for definition in fields.MAPS.values()
        for site in definition.get("sites", [])
        if site["id"] != npc
        and site.get("reward_sponsorships", {}).get(quest) == amount
    ]


def _fund_sponsored_reward(ledger, npc, player, quest, amount, error):
    candidates = sponsors(npc, quest, amount)
    if len(candidates) != 1:
        raise error("npc_funds", "Aucun financement unique disponible.", 409)
    payer = candidates[0]
    initial = configuration(payer)
    if initial is None:
        raise error("npc_funds", "Le financeur ne dispose pas de compte.", 409)
    account = deepcopy(ledger.get(payer, initial))
    claims = account.setdefault("sponsorship_claims", {})
    beneficiaries = claims.setdefault(quest, [])
    if player in beneficiaries or account["gold"] < amount:
        raise error("npc_funds", "Le financement est épuisé ou déjà utilisé.", 409)
    account["gold"] -= amount
    beneficiaries.append(player)
    ledger[payer] = account


def fund_reward(party, npc, amount, error, player=None, quest=None):
    ledger = party.get("_merchant_ledger")
    if ledger is None or not amount:
        return
    initial = configuration(npc)
    if initial is None:
        return
    account = deepcopy(ledger.get(npc, initial))
    if account["gold"] < amount:
        if player is not None and quest is not None:
            _fund_sponsored_reward(ledger, npc, player, quest, amount, error)
            return
        raise error(
            "npc_funds", "Ce PNJ ne dispose pas encore de la récompense promise.", 409
        )
    account["gold"] -= amount
    ledger[npc] = account
