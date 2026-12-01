import json
from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import cartography, content, tutorial, world


@pytest.fixture
def adventure(monkeypatch):
    data = deepcopy(content.DATA)
    data["gameplay"]["rules"]["cartography"] = {"enabled": True}
    monkeypatch.setattr(content, "DATA", data)
    return tutorial.new_party(
        [{"id": key, "name": key, "class_name": "Knight"} for key in ("p", "q")]
    )


def test_unexplored_unreported_zones_are_absent_instead_of_question_marks(adventure):
    view = world.view(adventure, "p")
    assert world.zone_of("brume") not in {place["id"] for place in view["places"]}
    assert "Brume" not in json.dumps(view, ensure_ascii=False)
    assert all(place["name"] != "???" for place in view["places"])
    assert all(world.zone_of(node) != world.zone_of("brume") for node in view["graph"])


def test_npc_report_reveals_its_route_without_marking_it_explored(adventure):
    cartography.learn(adventure, "p", ["rosee", "brume"], "mira:brume")
    view = world.view(adventure, "p")
    places = {place["id"]: place for place in view["places"]}
    assert places[world.zone_of("brume")]["knowledge"] == "reported"
    assert not places[world.zone_of("brume")]["visited"]
    assert not places[world.zone_of("rosee")]["visited"]
    assert world.zone_of("brume") not in {
        place["id"] for place in world.view(adventure, "q")["places"]
    }
    restored = json.loads(json.dumps(adventure))
    assert world.view(restored, "p")["places"] == view["places"]


def test_exploration_is_saved_separately_from_temporary_map_snapshots(adventure):
    cartography.explore(adventure, "rosee")
    adventure["fields"] = {}
    restored = json.loads(json.dumps(adventure))
    place = next(
        place
        for place in world.view(restored, "p")["places"]
        if place["id"] == world.zone_of("rosee")
    )
    assert place["visited"] and place["knowledge"] == "explored"
    assert cartography.explored_maps(restored, "p") >= {"rosee"}


def test_private_chart_progress_is_not_returned_as_raw_party_data(adventure):
    cartography.learn(adventure, "p", ["brume"], "report")
    assert "cartography" not in tutorial.view(adventure, "p", 0)


def test_local_exit_does_not_name_an_unknown_zone(adventure):
    battle = {
        "map": {
            "exits": [
                {
                    "name": "Port de Brume",
                    "destination": "brume",
                    "destination_zone_name": "Brume",
                    "changes_zone": True,
                }
            ]
        }
    }
    cartography.project_exits(adventure, "p", battle)
    assert battle["map"]["exits"][0]["name"] == "Passage à explorer"
    assert battle["map"]["exits"][0]["destination_zone_name"] == ""
