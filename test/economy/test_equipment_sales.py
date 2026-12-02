from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import economy, forge, tutorial
from jeuxRPG.multiplayer.service import GameError


@pytest.fixture
def owner(monkeypatch):
    monkeypatch.setattr(forge, "rosee_unlocked", lambda *args: True)
    party = tutorial.new_party([{"id": "p", "name": "Aelys", "class_name": "Knight"}])
    party.update(position="forge", battle=None, transit=None)
    party["inventory"]["p"] = dict(forge.RECIPES["veste"]["cost"])
    forge.execute(party, "p", "craft", "veste", GameError)
    return party


def test_selling_worn_gear_removes_its_bonuses_without_healing(owner):
    item = deepcopy(owner["equipment"]["p"]["torso"])
    owner["characters"]["p"]["stats"]["hp"]["current"] = 5
    before = deepcopy(owner["characters"]["p"]["stats"])
    gold = owner["gold"]["p"]
    economy.execute(owner, "p", {"merchant": True}, "sell", "veste", 1, GameError)
    assert "torso" not in owner["equipment"]["p"]
    assert not owner["stored_equipment"]["p"]
    assert owner["gold"]["p"] > gold
    assert owner["characters"]["p"]["stats"]["hp"]["current"] == 5
    assert (
        owner["characters"]["p"]["stats"]["hp"]["max"]
        == before["hp"]["max"] - item["hp"]
    )


def test_selling_stored_gear_does_not_change_stats_and_cannot_be_repeated(owner):
    forge.change_equipment(owner, "p", "unequip", "veste", GameError)
    before = deepcopy(owner["characters"]["p"])
    economy.execute(owner, "p", {"merchant": True}, "sell", "veste", 1, GameError)
    assert owner["characters"]["p"] == before
    sold = deepcopy(owner)
    with pytest.raises(GameError):
        economy.execute(owner, "p", {"merchant": True}, "sell", "veste", 1, GameError)
    assert owner == sold


@pytest.mark.parametrize("quantity,quote", [(2, None), (1, 999999)])
def test_invalid_equipment_sale_does_not_remove_piece_or_pay(owner, quantity, quote):
    before = deepcopy(owner)
    with pytest.raises(GameError):
        economy.execute(
            owner,
            "p",
            {"merchant": True},
            "sell",
            "veste",
            quantity,
            GameError,
            unit_price=quote,
        )
    assert owner == before


@pytest.mark.parametrize("funded", [True, False])
@pytest.mark.parametrize("stored", [True, False])
def test_finite_merchant_equipment_buyback(owner, funded, stored):
    if stored:
        forge.change_equipment(owner, "p", "unequip", "veste", GameError)
    piece = deepcopy(forge.owned_piece(owner, "p", "veste"))
    price = forge.sale_price(piece)
    owner["_merchant_ledger"] = {}
    merchant = {
        "id": "shop",
        "merchant": True,
        "merchant_economy": {"gold": price if funded else price - 1, "stock": {}},
    }
    before = deepcopy(owner)
    if not funded:
        with pytest.raises(GameError) as failure:
            economy.execute(owner, "p", merchant, "sell", "veste", 1, GameError)
        assert failure.value.code == "merchant_funds"
        assert owner == before
        return
    economy.execute(owner, "p", merchant, "sell", "veste", 1, GameError)
    assert owner["_merchant_ledger"]["shop"] == {
        "gold": 0,
        "stock": {},
        "equipment": [piece],
    }
    assert owner["gold"]["p"] == before["gold"]["p"] + price
    assert forge.owned_piece(owner, "p", "veste") is None
    assert "veste" in owner["known_equipment"]["p"]
    after = deepcopy(owner)
    with pytest.raises(GameError):
        economy.execute(owner, "p", merchant, "sell", "veste", 1, GameError)
    assert owner == after


def test_merchant_resells_the_exact_piece(owner):
    piece = deepcopy(forge.owned_piece(owner, "p", "veste"))
    price = forge.sale_price(piece)
    owner["_merchant_ledger"] = {}
    merchant = {
        "id": "shop",
        "merchant": True,
        "merchant_economy": {"gold": price, "stock": {}},
    }
    balance = owner["gold"]["p"]
    economy.execute(owner, "p", merchant, "sell", "veste", 1, GameError)
    ledger = owner["_merchant_ledger"]
    offer = economy.merchant_availability(merchant, ledger)["equipment"][0]
    assert offer["price"] == price
    before = deepcopy(owner)
    with pytest.raises(GameError) as failure:
        economy.execute(
            owner, "p", merchant, "buy", offer["id"], 1, GameError, unit_price=price + 1
        )
    assert failure.value.code == "price_changed"
    assert owner == before
    economy.execute(
        owner, "p", merchant, "buy", offer["id"], 1, GameError, unit_price=price
    )
    assert owner["stored_equipment"]["p"]["veste"] == piece
    assert owner["gold"]["p"] == balance
    assert ledger["shop"]["gold"] == price
    assert ledger["shop"]["equipment"] == []
    after = deepcopy(owner)
    with pytest.raises(GameError) as failure:
        economy.execute(
            owner, "p", merchant, "buy", offer["id"], 1, GameError, unit_price=price
        )
    assert failure.value.code == "merchant_stock"
    assert owner == after
