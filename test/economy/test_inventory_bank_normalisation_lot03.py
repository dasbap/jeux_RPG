from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import banks, carrying, economy, forge, money, tutorial
from jeuxRPG.multiplayer.service import GameError


def customer():
    party = tutorial.new_party([{"id": "p", "name": "Aelys", "class_name": "Knight"}])
    party.update(battle=None, transit=None, position="bank_a")
    return party


def test_carried_coin_mass_uses_real_denominations_and_excludes_deposited_funds(
    monkeypatch,
):
    settings = {"bag_weight_grams": 1000, "coin_weight_grams": 5}
    monkeypatch.setattr(carrying, "rules", lambda: settings)
    party = customer()
    party["gold"]["p"] = 2023
    expected_coins = sum(money.coins(2023).values())
    before = carrying.weight(party, "p")
    banks._coins(party, "p", "bank_a", "deposit_money", 2023, GameError)
    assert banks.account(party, "p")["funds"] == 2023
    assert party["gold"]["p"] == 0
    assert carrying.weight(party, "p") == before - 5 * expected_coins
    banks._coins(party, "p", "bank_a", "withdraw_money", 2023, GameError)
    assert carrying.weight(party, "p") == before


def test_banked_materials_cannot_be_sold_as_carried_stock(monkeypatch):
    party = customer()
    party["inventory"]["p"] = {"peau": 0}
    banks.stock(party, "p", "bank_a", True)["materials"]["peau"] = 3
    monkeypatch.setattr(economy, "lock_reason", lambda *args: "")
    monkeypatch.setattr(
        economy, "prices", lambda: {"peau": {"name": "Peau", "buy": 100, "sell": 30}}
    )
    before = deepcopy(party)
    with pytest.raises(GameError) as error:
        economy.execute(party, "p", {"merchant": True}, "sell", "peau", 1, GameError)
    assert error.value.code == "missing_materials"
    assert party == before


def test_full_bag_does_not_spend_bank_funds_or_consume_permission(monkeypatch):
    party = customer()
    merchant = {"id": "shop", "merchant": True}
    monkeypatch.setattr(banks, "_merchant", lambda *args: merchant)
    monkeypatch.setattr(economy, "lock_reason", lambda *args: "")
    monkeypatch.setattr(
        economy, "prices", lambda: {"peau": {"name": "Peau", "buy": 200, "sell": 30}}
    )
    monkeypatch.setattr(carrying, "capacity", lambda *args: 40)
    monkeypatch.setattr(
        carrying, "used_slots", lambda *args: 40 if len(args) == 2 else 41
    )
    banks.account(party, "p", True)["funds"] = 1000
    banks.authorize(party, "p", "shop", "buy:peau", 1, 200, 10, GameError)
    token = banks.permission(party, "p", 10)["token"]
    before = deepcopy(party)
    with pytest.raises(GameError) as error:
        economy.execute(
            party,
            "p",
            merchant,
            "buy",
            "peau",
            1,
            GameError,
            unit_price=200,
            now=11,
            bank_permission=token,
        )
    assert error.value.code == "inventory_full"
    assert party == before


def test_sold_discovery_equipment_remains_known_but_not_owned(monkeypatch):
    party = customer()
    recipe = "casque"
    definitions = deepcopy(forge.RECIPES)
    definitions[recipe]["discovery_maps"] = ["undiscovered_test_map"]
    monkeypatch.setattr(forge, "RECIPES", definitions)
    party.setdefault("known_equipment", {})["p"] = []
    forge.migrate(party)
    piece = forge.piece(recipe, 2)
    party["stored_equipment"]["p"][recipe] = piece
    price = forge.sale_price(piece)
    before = party["gold"]["p"]
    forge.sell(party, "p", recipe, 1, price, GameError)
    assert party["gold"]["p"] == before + price
    assert forge.owned_piece(party, "p", recipe) is None
    assert recipe in party["known_equipment"]["p"]
    entry = next(
        item for item in forge.catalogue(party, "p") if item["recipe"] == recipe
    )
    assert entry["owned"] is None
    assert entry["equipped"] is None
    with pytest.raises(GameError) as failure:
        forge.change_equipment(party, "p", "equip", recipe, GameError)
    assert failure.value.code == "missing_equipment"
