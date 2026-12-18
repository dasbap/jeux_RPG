from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import banks, fields, forge, tutorial
from jeuxRPG.multiplayer.service import GameError


@pytest.fixture
def customer(monkeypatch):
    monkeypatch.setattr(
        fields,
        "MAPS",
        {
            "village": {
                "level": 1,
                "sites": [{"id": "bank_a", "name": "Banque A", "bank": True}],
                "exits": [{"destination": "city"}],
            },
            "city": {
                "level": 10,
                "sites": [{"id": "bank_b", "name": "Banque B", "bank": True}],
                "exits": [{"destination": "village"}],
            },
        },
    )
    party = tutorial.new_party([{"id": "p", "name": "Aelys", "class_name": "Knight"}])
    party.update(position="bank_a", battle=None, transit=None)
    party["inventory"]["p"] = {"peau": 3}
    party["gold"]["p"] = 100
    return party


def act(party, operation, quantity=1, item="", branch="", unit_price=0):
    return banks.execute(
        party,
        "p",
        {
            "npc": party["position"],
            "operation": operation,
            "quantity": quantity,
            "item": item,
            "branch": branch,
            "unit_price": unit_price,
        },
        GameError,
    )


def test_funds_can_be_withdrawn_from_another_branch_but_objects_cannot(customer):
    act(customer, "deposit_money", 40)
    act(customer, "deposit", 2, "peau")
    customer["position"] = "bank_b"
    act(customer, "withdraw_money", 20)
    assert customer["gold"]["p"] == 80
    assert banks.view(customer, "p")["funds"] == 20
    before = deepcopy(customer)
    with pytest.raises(GameError):
        act(customer, "withdraw", 1, "peau")
    assert customer == before
    rate = banks.transfer_rate("bank_a", "bank_b")
    price = banks.rules()["transfer_base_bronze"] + 2 * rate
    act(customer, "transport", 2, "peau", "bank_a", price)
    act(customer, "withdraw", 2, "peau")
    assert customer["inventory"]["p"]["peau"] == 3
    assert customer["gold"]["p"] == 80 - price


def test_consultation_is_free_and_out_of_range_commands_are_rejected(customer):
    act(customer, "deposit_money", 40)
    before = deepcopy(customer)
    assert banks.view(customer, "p")["funds"] == 40
    assert customer == before
    customer["position"] = "unknown"
    before = deepcopy(customer)
    with pytest.raises(GameError) as error:
        act(customer, "withdraw_money", 1)
    assert error.value.code == "wrong_location" and customer == before


def test_bank_transport_requires_money_and_never_uses_goods_or_bank_funds(customer):
    act(customer, "deposit_money", 100)
    act(customer, "deposit", 2, "peau")
    customer["position"] = "bank_b"
    rate = banks.transfer_rate("bank_a", "bank_b")
    price = banks.rules()["transfer_base_bronze"] + rate
    before = deepcopy(customer)
    with pytest.raises(GameError) as error:
        act(customer, "transport", 1, "peau", "bank_a", price)
    assert error.value.code == "missing_gold"
    assert customer == before

    act(customer, "withdraw_money", price)
    act(customer, "transport", 1, "peau", "bank_a", price)
    assert customer["gold"]["p"] == 0
    assert banks.stock(customer, "p", "bank_a")["materials"]["peau"] == 1
    assert banks.stock(customer, "p", "bank_b")["materials"]["peau"] == 1


def test_depositing_and_withdrawing_gear_preserves_piece_and_does_not_heal(customer):
    piece = forge.piece("veste", 2)
    customer.setdefault("stored_equipment", {})["p"] = {"veste": piece}
    before = deepcopy(customer["characters"]["p"])
    act(customer, "deposit", item="gear:veste")
    assert not customer["stored_equipment"]["p"]
    assert banks.equipment_locations(customer, "p", "veste") == ["bank_a"]
    act(customer, "withdraw", item="gear:veste")
    assert customer["stored_equipment"]["p"]["veste"] == piece
    assert customer["characters"]["p"] == before


def test_stale_transport_quote_does_not_move_items_or_money(customer):
    act(customer, "deposit", 2, "peau")
    customer["position"] = "bank_b"
    before = deepcopy(customer)
    with pytest.raises(GameError) as error:
        act(customer, "transport", 2, "peau", "bank_a", 999)
    assert error.value.code == "price_changed" and customer == before


def test_full_bag_refuses_bank_withdrawal_without_losing_stock(customer, monkeypatch):
    from jeuxRPG.multiplayer import carrying

    monkeypatch.setattr(carrying, "capacity", lambda *args: 40)
    act(customer, "deposit", 2, "peau")
    customer["inventory"]["p"] = {"croc": 200}
    before = deepcopy(customer)
    with pytest.raises(GameError) as error:
        act(customer, "withdraw", 2, "peau")
    assert error.value.code == "inventory_full" and customer == before


def test_forge_shows_bank_materials_separately_without_consuming_them(
    customer, monkeypatch
):
    from jeuxRPG.multiplayer import carrying

    monkeypatch.setattr(carrying, "rules", lambda: None)
    recipe = forge.RECIPES["veste"]
    customer["inventory"]["p"] = dict(recipe["cost"])
    for item, quantity in recipe["cost"].items():
        act(customer, "deposit", quantity, item)
    row = next(
        row for row in forge.catalogue(customer, "p") if row["recipe"] == "veste"
    )
    assert not row["affordable"]
    assert row["bank_materials"] == recipe["cost"]


def test_bank_account_view_is_private_to_its_owner(customer):
    act(customer, "deposit_money", 40)
    assert banks.account(customer, "other")["funds"] == 0
    assert banks.material_totals(customer, "other") == {}


def test_party_view_never_exposes_other_players_bank_stocks():
    party = tutorial.new_party(
        [{"id": key, "name": key, "class_name": "Knight"} for key in ("p", "q")]
    )
    party["bank_accounts"] = {
        "p": {"funds": 3, "branches": {}},
        "q": {
            "funds": 9999,
            "branches": {"bank_rosee": {"materials": {"peau": 99}, "equipment": {}}},
        },
    }
    view = tutorial.view(party, "p", 0)
    assert "bank_accounts" not in view and view["bank"]["funds"] == 3
    assert next(actor for actor in view["players"] if actor["id"] == "q")["forge"] == []


def test_purchase_permission_is_bound_to_one_offer_and_consumed_once(
    customer, monkeypatch
):
    from jeuxRPG.multiplayer import carrying

    monkeypatch.setitem(fields.MAPS["village"]["sites"][0], "merchant", True)
    customer["gold"]["p"] = 1000
    act(customer, "deposit_money", 600)
    price = carrying.view(customer, "p")["upgrade_price"]
    banks.authorize(customer, "p", "bank_a", "bag_upgrade", 1, price, 10, GameError)
    permit = banks.permission(customer, "p", 10)
    before = deepcopy(customer)
    with pytest.raises(GameError):
        banks.pay(
            customer,
            "p",
            "other_merchant",
            "bag_upgrade",
            1,
            price,
            permit["token"],
            11,
            GameError,
        )
    assert customer == before
    carrying.purchase_upgrade(
        customer,
        "p",
        {"id": "bank_a", "merchant": True},
        price,
        GameError,
        now=11,
        bank_permission=permit["token"],
    )
    assert banks.account(customer, "p")["funds"] == 600 - price
    assert customer["gold"]["p"] == 400
    assert banks.permission(customer, "p", 11) is None
    before = deepcopy(customer)
    with pytest.raises(GameError):
        banks.pay(
            customer,
            "p",
            "bank_a",
            "bag_upgrade",
            1,
            price,
            permit["token"],
            12,
            GameError,
        )
    assert customer == before


def test_expired_purchase_permission_cannot_debit_funds(customer, monkeypatch):
    monkeypatch.setitem(fields.MAPS["village"]["sites"][0], "merchant", True)
    customer["gold"]["p"] = 1000
    act(customer, "deposit_money", 600)
    banks.authorize(customer, "p", "bank_a", "bag_upgrade", 1, 200, 10, GameError)
    token = banks.permission(customer, "p", 10)["token"]
    before = deepcopy(customer)
    with pytest.raises(GameError):
        banks.pay(
            customer,
            "p",
            "bank_a",
            "bag_upgrade",
            1,
            200,
            token,
            10 + banks.rules()["permission_seconds"],
            GameError,
        )
    assert customer == before


def test_transport_uses_inherited_region_level(customer, monkeypatch):
    monkeypatch.setitem(fields.MAPS["city"], "level", None)
    monkeypatch.setitem(fields.MAPS["city"], "zone_level", 10)
    assert banks.transfer_rate("bank_a", "bank_b") == 2


def test_banked_equipment_is_reported_before_recraft_and_does_not_block_it(
    customer, monkeypatch
):
    monkeypatch.setattr(forge, "rosee_unlocked", lambda *args: True)
    customer.update(position="forge")
    customer["inventory"]["p"] = dict(forge.RECIPES["veste"]["cost"])
    forge.execute(customer, "p", "craft", "veste", GameError)
    customer["position"] = "bank_a"
    act(customer, "deposit", item="gear:veste")
    row = next(
        row for row in forge.catalogue(customer, "p") if row["recipe"] == "veste"
    )
    assert row["owned"] is None and row["bank_equipment"] == ["bank_a"]
    customer["position"] = "forge"
    customer["inventory"]["p"] = dict(forge.RECIPES["veste"]["cost"])
    forge.execute(customer, "p", "craft", "veste", GameError)
    assert customer["equipment"]["p"]["torso"]["recipe"] == "veste"
    assert (
        banks.stock(customer, "p", "bank_a")["equipment"]["veste"]["recipe"] == "veste"
    )
