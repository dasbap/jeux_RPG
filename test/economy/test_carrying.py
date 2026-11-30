from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import content, economy, tutorial
from jeuxRPG.multiplayer.service import GameError


@pytest.fixture
def loadout(monkeypatch):
    data = deepcopy(content.DATA)
    data["gameplay"]["rules"]["inventory"] = {
        "bag_slots": 40,
        "bag_weight_grams": 1000,
        "soft_load_grams": 21772,
        "stop_load_factor": 1.5,
        "coin_weight_grams": 5,
        "upgrade_slots": 10,
        "upgrade_levels": 4,
        "upgrade_bronze": 200,
        "upgrade_cost_factor": 3,
    }
    data["gameplay"]["materials"].update(
        {
            "bois": {
                "name": "Bûche",
                "rare_chance": 0,
                "stack_limit": 2,
                "weight_grams": 1685,
                "category": "material",
            },
            "plante": {
                "name": "Plante",
                "rare_chance": 0,
                "stack_limit": 15,
                "weight_grams": 30,
                "category": "material",
            },
            "croc": {
                "name": "Croc",
                "rare_chance": 0,
                "stack_limit": 5,
                "weight_grams": 50,
                "category": "loot",
            },
            "souvenir": {
                "name": "Souvenir",
                "rare_chance": 0,
                "stack_limit": 1,
                "weight_grams": 0,
                "category": "quest",
            },
        }
    )
    data["economy"].append({"id": "bois", "name": "Bûche", "buy": 12, "sell": 4})
    monkeypatch.setattr(content, "DATA", data)
    party = tutorial.new_party([{"id": "p", "name": "Aelys", "class_name": "Knight"}])
    party.setdefault("stored_equipment", {"p": {}})
    return party


def test_stacks_have_per_item_limits_and_share_capacity_with_stored_equipment(loadout):
    from jeuxRPG.multiplayer import carrying

    loadout["inventory"]["p"] = {"bois": 3, "plante": 16, "croc": 6, "souvenir": 20}
    loadout["stored_equipment"]["p"] = {"veste": {"recipe": "veste", "name": "Veste"}}
    view = carrying.view(loadout, "p")
    assert view["capacity"] == 40
    assert view["used_slots"] == 7
    assert sorted(s["quantity"] for s in view["stacks"] if s["id"] == "bois") == [1, 2]
    assert sorted(s["quantity"] for s in view["stacks"] if s["id"] == "plante") == [
        1,
        15,
    ]


def test_buying_into_a_full_bag_is_atomic_but_completing_a_stack_is_allowed(loadout):
    loadout["inventory"]["p"] = {"bois": 79}
    loadout["gold"]["p"] = 1000
    merchant = {"id": "vendor", "name": "Marchand", "merchant": True}
    economy.execute(loadout, "p", merchant, "buy", "bois", 1, GameError)
    before = deepcopy(loadout)
    with pytest.raises(GameError) as error:
        economy.execute(loadout, "p", merchant, "buy", "bois", 1, GameError)
    assert error.value.code == "inventory_full"
    assert loadout == before


def test_weight_reduces_speed_then_stops_it_and_discarding_restores_movement(loadout):
    from jeuxRPG.multiplayer import carrying

    loadout["inventory"]["p"] = {"bois": 12}
    assert carrying.view(loadout, "p")["speed_factor"] == 1
    loadout["inventory"]["p"]["bois"] = 15
    assert 0 < carrying.view(loadout, "p")["speed_factor"] < 1
    loadout["inventory"]["p"]["bois"] = 20
    assert carrying.view(loadout, "p")["speed_factor"] == 0
    carrying.discard(loadout, "p", "bois", 10, GameError)
    assert carrying.view(loadout, "p")["speed_factor"] == 1


def test_upgrade_uses_canonical_price_and_survives_state_roundtrip(loadout):
    from jeuxRPG.multiplayer import carrying

    loadout["gold"]["p"] = 500
    carrying.upgrade(loadout, "p", {"merchant": True}, GameError)
    assert loadout["gold"]["p"] == 300
    assert carrying.view(deepcopy(loadout), "p")["capacity"] == 50


def test_full_bag_cannot_unequip_and_refusal_preserves_stats(loadout, monkeypatch):
    from jeuxRPG.multiplayer import forge

    monkeypatch.setattr(forge, "rosee_unlocked", lambda *args: True)
    loadout.update(position="forge", battle=None, transit=None)
    loadout["inventory"]["p"] = dict(forge.RECIPES["veste"]["cost"])
    forge.execute(loadout, "p", "craft", "veste", GameError)
    loadout["inventory"]["p"] = {"croc": 200}
    before = deepcopy(loadout)
    with pytest.raises(GameError) as error:
        forge.change_equipment(loadout, "p", "unequip", "veste", GameError)
    assert error.value.code == "inventory_full"
    assert loadout == before


def test_load_change_cancels_route_and_previous_position_credit(loadout):
    from jeuxRPG.multiplayer import carrying

    unit = {
        "route": [[2, 1]],
        "motion_axis": [1, 0],
        "motion_until": 100,
        "position_budget": 20,
    }
    loadout["battle"] = {"players": {"p": unit}}
    loadout["inventory"]["p"] = {"bois": 20}
    carrying.sync(loadout, 10)
    assert unit["carry_speed_factor"] == 0
    assert unit["route"] == [] and unit["motion_axis"] == [0, 0]
    assert unit["position_budget"] == 0 and unit["position_budget_at"] == 10
    carrying.discard(loadout, "p", "bois", 10, GameError)
    carrying.sync(loadout, 11)
    assert unit["carry_speed_factor"] == 1


def test_legacy_catalog_without_bag_rules_keeps_its_unlimited_inventory(
    loadout, monkeypatch
):
    from jeuxRPG.multiplayer import carrying

    monkeypatch.delitem(content.DATA["gameplay"]["rules"], "inventory")
    loadout["inventory"]["p"] = {"bois": 10000}
    carrying.ensure_fits(loadout, "p", {"croc": 1}, GameError)
    assert carrying.view(loadout, "p") is None
    assert carrying.speed_factor(loadout, "p") == 1


@pytest.mark.parametrize("quote", [True, 199, 200.0, None])
def test_bag_upgrade_rejects_changed_or_non_integer_quote_without_payment(
    loadout, quote
):
    from jeuxRPG.multiplayer import carrying

    loadout["gold"]["p"] = 500
    before = deepcopy(loadout)
    with pytest.raises(GameError) as error:
        carrying.purchase_upgrade(loadout, "p", {"merchant": True}, quote, GameError)
    assert error.value.code == "price_changed"
    assert loadout == before


def test_shared_loot_is_not_consumed_if_one_bag_has_no_space(loadout):
    from jeuxRPG.multiplayer import carrying

    loadout["characters"]["q"] = deepcopy(loadout["characters"]["p"])
    loadout["inventory"]["q"] = {"bois": 80}
    before = deepcopy(loadout)
    with pytest.raises(GameError):
        carrying.share_loot(loadout, {"croc": 1}, GameError)
    assert loadout == before
