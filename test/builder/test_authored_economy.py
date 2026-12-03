import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTENT = json.loads(
    (ROOT / "projects/authored/content.json").read_text(encoding="utf-8")
)["content"]


def test_every_authored_material_has_a_positive_bronze_price_without_resale_profit():
    prices = {item["id"]: item for item in CONTENT["economy"]}
    assert set(CONTENT["gameplay"]["materials"]) <= prices.keys()
    for price in prices.values():
        assert type(price["sell"]) is type(price["buy"]) is int
        assert 0 < price["sell"] < price["buy"]


def test_all_authored_quests_have_an_explicit_bronze_reward():
    assert all(
        type(q.get("reward_bronze")) is int and q["reward_bronze"] > 0
        for q in CONTENT["quests"]
    )


def test_starting_money_and_inn_anchor_are_preserved():
    assert CONTENT["world"]["starting_gold"] == 100


def test_both_city_markets_are_accessible_and_buy_resources():
    from jeuxRPG.multiplayer import tactics

    maps = json.loads(
        (ROOT / "projects/authored/world.json").read_text(encoding="utf-8")
    )
    for key, identifier in (
        ("rosee_marche", "marchand_rosee"),
        ("brume", "marchand_brume"),
    ):
        data = maps[key]
        site = next(s for s in data["sites"] if s["id"] == identifier)
        assert site["merchant"]
        assert tactics.walkable(data, site["position"])
        assert (
            tactics.path(data, data["exits"][0]["position"], site["position"])
            is not None
        )


def test_sponsorship_references_match_the_payee_and_price():
    from jeuxRPG.multiplayer.inns import PRICE
    from jeuxRPG.multiplayer.npc_wealth import validate_sponsorship_references

    data = {
        "quests": [{"id": "quest", "npc": "giver", "reward_bronze": 12}],
        "gameplay": {"coach_routes": {"route": {"from": "stop", "fare_bronze": 7}}},
    }
    sponsor = {
        "id": "payer",
        "reward_sponsorships": {"quest": 12, "inn:room": PRICE, "coach:route": 7},
    }
    maps = {"town": {"sites": [sponsor, {"id": "room", "inn": True}]}}
    validate_sponsorship_references(data, maps)
    for identifier, amount in [
        ("missing", 12),
        ("quest", 13),
        ("inn:missing", PRICE),
        ("coach:missing", 7),
    ]:
        sponsor["reward_sponsorships"] = {identifier: amount}
        with pytest.raises(ValueError, match=identifier):
            validate_sponsorship_references(data, maps)
    sponsor.update(id="giver", reward_sponsorships={"quest": 12})
    with pytest.raises(ValueError, match="giver"):
        validate_sponsorship_references(data, maps)


def test_local_production_rejects_goods_outside_the_live_market():
    from jeuxRPG.multiplayer.content import validate_references
    from jeuxRPG.multiplayer.controller_project import Project

    project = Project(ROOT / "projects/authored")
    from jeuxRPG.multiplayer.living_world_catalog import trade_goods

    accepted = trade_goods(project.content["economy"])
    untracked = next(
        item["id"] for item in project.content["economy"] if item["id"] not in accepted
    )
    policy = {
        "production": {"food": 1, "wood": 0, "stone": 0, "gold": 0},
        "goods": [next(iter(accepted))],
    }
    project.maps["rosee"]["local_economy"] = policy
    validate_references(project.content, project.mobs, project.maps)
    for identifier in ("marchandise_inconnue", untracked):
        policy["goods"] = [identifier]
        with pytest.raises(ValueError, match=identifier):
            validate_references(project.content, project.mobs, project.maps)
