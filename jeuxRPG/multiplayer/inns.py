"""Seven-day rooms and one persistent respawn point per character."""

from copy import deepcopy

from . import content, money, progression

PRICE = 15
DAYS = 7


def catalogue():
    from .fields import MAPS

    result = {}
    for key, definition in MAPS.items():
        for site in definition.get("sites", []):
            if site.get("inn"):
                result.setdefault(
                    site["id"],
                    {
                        "id": site["id"],
                        "name": site["name"],
                        "map": key,
                        "position": site["position"][:],
                    },
                )
    return result


def migrate(party):
    start = content.gameplay()["rules"]["start"]
    state = party.setdefault("inns", {})
    for player in party.get("characters", {}):
        saved = state.setdefault(player, {})
        saved.setdefault(
            "respawn",
            {
                "kind": "spawn",
                "map": start["map"],
                "position": [start["x"], start["y"]],
            },
        )
        saved.setdefault("rooms", {})
        saved.setdefault("inn_reached", saved["respawn"]["kind"] == "inn")
    return state


def payment(balance, coin="auto"):
    wallet = money.coins(balance)
    if coin == "auto":
        coin = (
            "bronze"
            if balance < PRICE or wallet["bronze"] >= PRICE
            else "silver"
            if wallet["silver"]
            else "gold"
        )
    if coin not in wallet:
        raise ValueError("Monnaie de paiement inconnue.")
    if coin == "bronze":
        paid, change = min(PRICE, balance), 0
        if wallet["bronze"] < paid:
            raise ValueError("Pas assez de pièces de bronze.")
    else:
        if not wallet[coin]:
            raise ValueError("Cette pièce n’est pas disponible.")
        paid, change = (
            (money.SILVER, 5) if coin == "silver" else (money.GOLD, money.SILVER)
        )
    return {
        "price_bronze": PRICE,
        "payment": coin,
        "paid_bronze": paid,
        "change_bronze": change,
        "cost_bronze": paid - change,
        "reduced": balance < PRICE,
    }


def payments(balance):
    wallet = money.coins(balance)
    return [
        payment(balance, coin)
        for coin, count in wallet.items()
        if (coin == "bronze" and (balance < PRICE or count >= PRICE))
        or (coin != "bronze" and count > 0)
    ]


def lock_reason(party, player, inn):
    from . import fields, mob_rules, tactics, tutorial

    unit = (party.get("battle") or {}).get("players", {}).get(player)
    if (
        not unit
        or party.get("field_map") != inn["map"]
        or tactics.distance(unit["position"], inn["position"]) > 1.5
        or not tactics.sight(fields.MAPS[inn["map"]], unit["position"], inn["position"])
    ):
        return "Approchez-vous de l’aubergiste."
    actor = tutorial.unpack(party["characters"][player])
    if (
        not actor.is_alive()
        or actor.is_stunned()
        or unit.get("casting")
        or party.get("transit")
    ):
        return "Vous devez être vivant, disponible et sans incantation."
    if any(
        mob_rules.is_hostile(mob)
        and tactics.sees(tactics.PRESETS[party["battle"]["preset"]], mob, unit, party)
        for mob in party.get("mobs", [])
    ):
        return "Les ennemis vous menacent : impossible d’utiliser l’auberge."
    return ""


def _bind(party, player, inn):
    state = migrate(party)[player]
    state["respawn"] = {
        "kind": "inn",
        "inn": inn["id"],
        "map": inn["map"],
        "position": inn["position"][:],
    }
    state["inn_reached"] = True


def require_inn(party, player, inn_id, error):
    inn = catalogue().get(inn_id)
    if not inn:
        raise error("invalid_inn", "Auberge inconnue.")
    reason = lock_reason(party, player, inn)
    if reason:
        raise error("inn_unavailable", reason, 409)
    return inn


def visit(party, player, inn_id, error):
    inn = require_inn(party, player, inn_id, error)
    if not migrate(party)[player]["inn_reached"]:
        _bind(party, player, inn)
        party["autosave_checkpoint"] = party.get("autosave_checkpoint", 0) + 1
    return inn


def _room_payment(party, player, inn_id, coin, expected_cost, error):
    from . import npc_wealth

    if coin == "sponsored":
        if expected_cost != 0:
            raise error("price_changed", "Confirmez le financement de la chambre.", 409)
        npc_wealth.pay_sponsored_service(
            party, player, inn_id, "inn:" + inn_id, PRICE, error
        )
        return f"Financement par un tiers : {money.label(PRICE)}."
    try:
        quote = payment(party["gold"][player], coin)
    except ValueError as failure:
        raise error("invalid_payment", str(failure), 409) from None
    if quote["cost_bronze"] != expected_cost:
        raise error(
            "price_changed",
            "Le paiement a changé. Consultez le nouveau montant avant de confirmer.",
            409,
        )
    party["gold"][player] -= quote["cost_bronze"]
    npc_wealth.credit_service(party, inn_id, quote["cost_bronze"])
    paid = money.label(quote["paid_bronze"])
    change = money.label(quote["change_bronze"])
    return f"Paiement : {paid} ; monnaie rendue : {change}."


def execute(party, player, inn_id, operation, coin, expected_cost, now, error):
    from . import fatigue

    if (
        not isinstance(inn_id, str)
        or not isinstance(coin, str)
        or coin not in ("auto", "bronze", "silver", "gold", "sponsored")
        or coin == "sponsored"
        and operation != "rent"
        or operation not in ("rent", "rest", "bind", "leave")
        or type(expected_cost) is not int
        or expected_cost < 0
        or operation != "rent"
        and expected_cost != 0
    ):
        raise error("invalid_inn", "Opération d’auberge invalide.")
    record = party.get("fatigue", {}).get(player, {})
    if operation == "leave":
        if record.get("mode") != "inn" or record.get("inn_id") != inn_id:
            raise error(
                "inn_unavailable", "Vous ne séjournez pas dans cette auberge.", 409
            )
        fatigue.interrupt(party, player)
        fatigue.sync_unit(party, player)
        return ["Vous quittez l’auberge."], False
    inn = require_inn(party, player, inn_id, error)
    state = migrate(party)[player]
    if operation == "rent":
        receipt = _room_payment(party, player, inn_id, coin, expected_cost, error)
        duration = (
            DAYS
            * (content.WORLD.get("day_cycle_real_seconds") or 1200)
            * progression.RATIO
        )
        previous = state["rooms"].get(inn_id, {}).get("until", now)
        state["rooms"][inn_id] = {"until": max(now, previous) + duration}
        _bind(party, player, inn)
        message = f"Chambre louée pour {DAYS} jours. {receipt}"
    elif operation == "rest":
        if state["rooms"].get(inn_id, {}).get("until", 0) <= now:
            raise error(
                "room_expired", "Votre chambre a expiré ou n’est pas louée ici.", 409
            )
        rules = fatigue.settings()
        if not rules:
            raise error(
                "inn_unavailable", "La récupération progressive est désactivée.", 409
            )
        from .free_movement import stop

        fatigue.set_mode(party, player, "rest", now, error)
        record = fatigue.state(party, player, now, rules)
        record.update(
            mode="inn", inn_id=inn_id, inn_until=state["rooms"][inn_id]["until"], at=now
        )
        stop(party["battle"]["players"][player], now)
        fatigue.sync_unit(party, player)
        message = "Vous vous reposez dans votre chambre."
    else:
        _bind(party, player, inn)
        message = "Votre seul point de réapparition actif est maintenant cette auberge."
    party["autosave_checkpoint"] = party.get("autosave_checkpoint", 0) + 1
    return [inn["name"] + " : " + message], False


def command(party, player, params, now, error):
    from . import tutorial
    from .free_movement import report_attack_position

    if party.get("battle") and params.get("operation") != "leave":
        report_attack_position(
            party,
            player,
            params,
            tutorial.unpack(party["characters"][player]),
            now,
            error,
        )
    return execute(
        party,
        player,
        params.get("inn"),
        params.get("operation"),
        params.get("payment"),
        params.get("expected_cost"),
        now,
        error,
    )


def view(party, player, now):
    from . import tactics

    state = migrate(party)[player]
    nearby, unit = [], (party.get("battle") or {}).get("players", {}).get(player)
    for inn in catalogue().values():
        if (
            unit
            and party.get("field_map") == inn["map"]
            and tactics.distance(unit["position"], inn["position"]) <= 1.5
        ):
            nearby.append(
                {
                    **deepcopy(inn),
                    "quote": payment(party["gold"][player]),
                    "payments": payments(party["gold"][player]),
                    "remaining_game_seconds": max(
                        0, state["rooms"].get(inn["id"], {}).get("until", 0) - now
                    ),
                    "active_respawn": state["respawn"].get("inn") == inn["id"],
                    "locked_reason": lock_reason(party, player, inn),
                }
            )
    return {
        "nearby": nearby,
        "respawn": deepcopy(state["respawn"]),
        "price_bronze": PRICE,
        "days": DAYS,
        "day_game_seconds": (content.WORLD.get("day_cycle_real_seconds") or 1200)
        * progression.RATIO,
    }


def return_after_defeat(party, now):
    """Shared encounters return the group to its leader's point; points stay personal."""
    from . import fields

    if not catalogue():
        return False
    player = next(iter(party["characters"]))
    point = migrate(party)[player]["respawn"]
    if point["kind"] == "inn":
        inn = catalogue().get(point.get("inn"))
        if inn is None:
            inn = next(iter(catalogue().values()))
            _bind(party, player, inn)
        point = {"map": inn["map"], "position": inn["position"]}
    if point["map"] not in fields.MAPS:
        return False
    fields.enter(party, point["map"], point["position"], now)
    party["autosave_checkpoint"] = party.get("autosave_checkpoint", 0) + 1
    return True
