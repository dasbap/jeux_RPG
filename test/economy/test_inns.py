import json
import random
from copy import deepcopy

import pytest
import test_day_night

from jeuxRPG.multiplayer import (
    content,
    fatigue,
    fields,
    forge,
    inns,
    progression,
    tutorial,
)
from jeuxRPG.multiplayer.service import GameError

scene = test_day_night.scene


@pytest.fixture
def stay(scene, monkeypatch):
    data, preset = scene
    data.update(field_map="inn_test", position="inn_test", mobs=[])
    preset["sites"] = [
        {"id": "inn_test", "name": "Auberge test", "position": [5, 10], "inn": True}
    ]
    monkeypatch.setitem(fields.MAPS, "inn_test", preset)
    second = deepcopy(preset)
    second["sites"][0].update(id="inn_other", name="Autre auberge")
    monkeypatch.setitem(fields.MAPS, "inn_other", second)
    data["gold"]["p"] = 100
    return data, preset


@pytest.mark.parametrize(
    "balance,payment,change,cost",
    [
        (0, "bronze", 0, 0),
        (3, "bronze", 0, 3),
        (15, "bronze", 0, 15),
        (20, "silver", 5, 15),
        (2000, "gold", 20, 1980),
    ],
)
def test_room_payment_matches_bronze_silver_and_gold_change(
    balance, payment, change, cost
):
    quote = inns.payment(balance)
    assert quote["payment"] == payment
    assert quote["change_bronze"] == change
    assert quote["cost_bronze"] == cost


def test_inn_rejects_barter_without_consuming_goods_or_granting_a_room(stay):
    data, _ = stay
    data["gold"]["p"] = 0
    data["inventory"]["p"] = {"peau": 3}
    before = deepcopy(data)
    with pytest.raises(GameError) as error:
        inns.execute(data, "p", "inn_test", "rent", "barter", 0, 0, GameError)
    assert error.value.code == "invalid_inn"
    assert data == before


def test_rent_lasts_seven_game_days_and_records_one_active_respawn(stay):
    data, _ = stay
    state = inns.migrate(data)["p"]
    assert state["respawn"]["kind"] == "spawn"
    inns.execute(data, "p", "inn_test", "rent", "silver", 15, 10, GameError)
    state = data["inns"]["p"]
    assert data["gold"]["p"] == 85
    assert state["respawn"]["inn"] == "inn_test"
    assert (
        state["rooms"]["inn_test"]["until"]
        == 10
        + 7 * content.WORLD.get("day_cycle_real_seconds", 1200) * progression.RATIO
    )
    restored = json.loads(json.dumps(data))
    assert inns.migrate(restored)["p"]["respawn"] == state["respawn"]


def test_a_new_inn_replaces_the_old_point_and_spawn_cannot_be_selected(stay):
    data, _ = stay
    inns.execute(data, "p", "inn_test", "bind", "auto", 0, 0, GameError)
    data["field_map"] = "inn_other"
    inns.execute(data, "p", "inn_other", "bind", "auto", 0, 1, GameError)
    assert data["inns"]["p"]["respawn"]["inn"] == "inn_other"
    with pytest.raises(GameError):
        inns.execute(data, "p", "spawn", "bind", "auto", 0, 2, GameError)
    assert data["inns"]["p"]["respawn"]["inn"] == "inn_other"


def test_a_distant_or_dead_player_cannot_pay_for_a_room(stay):
    data, _ = stay
    data["battle"]["players"]["p"]["position"] = [15, 10]
    with pytest.raises(GameError):
        inns.execute(data, "p", "inn_test", "rent", "silver", 15, 0, GameError)
    assert data["gold"]["p"] == 100
    data["battle"]["players"]["p"]["position"] = [5, 10]
    data["characters"]["p"]["stats"]["hp"]["current"] = 0
    with pytest.raises(GameError):
        inns.execute(data, "p", "inn_test", "rent", "silver", 15, 0, GameError)
    assert data["gold"]["p"] == 100


def test_an_obstructed_inn_cannot_charge_for_a_room(stay):
    data, preset = stay
    data["battle"]["players"]["p"]["position"] = [5, 9]
    preset["cover"] = [[5, 10]]
    with pytest.raises(GameError):
        inns.execute(data, "p", "inn_test", "rent", "silver", 15, 0, GameError)
    assert data["gold"]["p"] == 100


def test_expired_room_cannot_heal_and_quote_change_requires_a_new_confirmation(stay):
    data, _ = stay
    inns.execute(data, "p", "inn_test", "rent", "silver", 15, 0, GameError)
    expiry = data["inns"]["p"]["rooms"]["inn_test"]["until"]
    data["characters"]["p"]["stats"]["hp"]["current"] = 1
    with pytest.raises(GameError, match="expir"):
        inns.execute(data, "p", "inn_test", "rest", "auto", 0, expiry, GameError)
    assert data["characters"]["p"]["stats"]["hp"]["current"] == 1
    data["gold"]["p"] = 2000
    with pytest.raises(GameError):
        inns.execute(data, "p", "inn_test", "rent", "gold", 15, expiry, GameError)
    assert data["gold"]["p"] == 2000


def test_free_rest_is_available_only_during_a_paid_or_discounted_stay(
    stay, monkeypatch
):
    rules = dict(fatigue.DEFAULT_RULES, enabled=True)
    monkeypatch.setattr(fatigue, "settings", lambda: rules)
    data, _ = stay
    data["gold"]["p"] = 3
    inns.execute(data, "p", "inn_test", "rent", "bronze", 3, 0, GameError)
    assert data["gold"]["p"] == 0
    data["characters"]["p"]["stats"]["hp"]["current"] = 1
    inns.execute(data, "p", "inn_test", "rest", "auto", 0, 1, GameError)
    assert data["characters"]["p"]["stats"]["hp"]["current"] == 1
    assert data["fatigue"]["p"]["mode"] == "inn"
    assert data["battle"]["players"]["p"]["in_inn"]
    record = data["fatigue"]["p"]
    record["current"] = 0
    now = 1 + 60 * progression.RATIO
    fatigue.tick(data, now, progression.RATIO, progression.RULES["time"], force=True)
    assert record["current"] == pytest.approx(record["max"] / 2)
    assert data["characters"]["p"]["stats"]["hp"]["current"] > 1
    inns.execute(data, "p", "inn_test", "leave", "auto", 0, now, GameError)
    assert data["fatigue"]["p"]["mode"] == "idle"
    assert not data["battle"]["players"]["p"].get("in_inn")


def test_inn_recovery_rates_are_five_times_normal():
    rules = fatigue.DEFAULT_RULES
    assert fatigue.rates("inn", rules) == (75, 50, 10)



def test_equipment_can_be_changed_during_an_inn_stay(stay):
    data, _ = stay
    data.setdefault("stored_equipment", {})["p"] = {"veste": forge.piece("veste")}
    tutorial.execute(
        data, "p", "equip", {"recipe": "veste"}, 0, GameError, random.Random(0)
    )
    assert any(item["recipe"] == "veste" for item in data["equipment"]["p"].values())
    data.setdefault("fatigue", {}).setdefault("p", {})["mode"] = "inn"
    tutorial.execute(
        data, "p", "unequip", {"recipe": "veste"}, 1, GameError, random.Random(0)
    )
    assert not any(
        item["recipe"] == "veste" for item in data["equipment"]["p"].values()
    )
    assert data["stored_equipment"]["p"]["veste"]["recipe"] == "veste"
    tutorial.execute(
        data, "p", "equip", {"recipe": "veste"}, 2, GameError, random.Random(0)
    )
    assert any(item["recipe"] == "veste" for item in data["equipment"]["p"].values())


@pytest.mark.parametrize("authorized,budget", [(True, 15), (False, 15), (True, 14)])
def test_sponsored_room_requires_authorized_funded_account(
    stay, monkeypatch, authorized, budget
):
    from jeuxRPG.multiplayer import npc_wealth

    data, _ = stay
    data["gold"]["p"] = 3
    data["_merchant_ledger"] = {}
    monkeypatch.setattr(
        npc_wealth, "configuration", lambda npc: {"gold": budget, "stock": {}}
    )
    monkeypatch.setattr(
        npc_wealth,
        "sponsors",
        lambda npc, key, amount: ["sponsor"] if authorized else [],
    )
    if not authorized or budget < inns.PRICE:
        with pytest.raises(GameError) as failure:
            inns.execute(data, "p", "inn_test", "rent", "sponsored", 0, 0, GameError)
        assert failure.value.code == "price_changed"
        assert data["gold"]["p"] == 3
        assert data["_merchant_ledger"] == {}
        assert not inns.migrate(data)["p"]["rooms"]
        return
    inns.execute(data, "p", "inn_test", "rent", "sponsored", 0, 0, GameError)
    assert data["gold"]["p"] == 3
    assert data["_merchant_ledger"]["sponsor"]["gold"] == 0
    assert data["inns"]["p"]["rooms"]["inn_test"]["until"] > 0
    before = deepcopy(data)
    with pytest.raises(GameError):
        inns.execute(data, "p", "inn_test", "rent", "sponsored", 0, 1, GameError)
    assert data == before


def test_inn_revenue_credits_only_actual_payment(stay):
    data, preset = stay
    preset["sites"][0]["npc_wealth"] = {"gold": 7, "stock": {"peau": 2}}
    data["_merchant_ledger"] = {}
    data["gold"]["p"] = 3
    inns.execute(data, "p", "inn_test", "rent", "bronze", 3, 0, GameError)
    assert data["gold"]["p"] == 0
    assert data["_merchant_ledger"]["inn_test"] == {
        "gold": 10,
        "stock": {"peau": 2},
    }
    inns.execute(data, "p", "inn_test", "rent", "bronze", 0, 1, GameError)
    assert data["_merchant_ledger"]["inn_test"]["gold"] == 10
