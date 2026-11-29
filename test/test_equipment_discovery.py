from copy import deepcopy

from jeuxRPG.multiplayer import forge, tutorial


def test_equipment_is_learned_by_visiting_its_location_and_remains_known(monkeypatch):
    recipes = {
        key: {**value, "discovery_maps": ["rosee"]}
        for key, value in forge.RECIPES.items()
    }
    monkeypatch.setattr(forge, "RECIPES", recipes)
    party = tutorial.new_party([{"id": "p", "name": "Aelys", "class_name": "Knight"}])
    assert forge.catalogue(party, "p") == []
    forge.discover(party, "brume")
    assert forge.catalogue(party, "p") == []
    forge.discover(party, "rosee")
    known = forge.catalogue(deepcopy(party), "p")
    assert {item["recipe"] for item in known} == set(recipes)
    assert all(item["owned"] is None for item in known)


def test_owned_gear_remains_visible_even_without_a_discovery_record(monkeypatch):
    monkeypatch.setattr(
        forge,
        "RECIPES",
        {
            key: {**value, "discovery_maps": ["rosee"]}
            for key, value in forge.RECIPES.items()
        },
    )
    party = tutorial.new_party([{"id": "p", "name": "Aelys", "class_name": "Knight"}])
    party.setdefault("stored_equipment", {}).setdefault("p", {})["veste"] = forge.piece(
        "veste", 0
    )
    assert [item["recipe"] for item in forge.catalogue(party, "p")] == ["veste"]
