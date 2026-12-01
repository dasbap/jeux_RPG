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
