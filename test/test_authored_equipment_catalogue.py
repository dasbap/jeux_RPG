from copy import deepcopy

from jeuxRPG.multiplayer.controller_project import Project
from scripts.author_equipment_catalogue import author


def test_catalogue_author_preserves_bonuses_and_custom_sale_prices():
    project = Project("projects/authored")
    mechanics = {
        key: {
            field: deepcopy(value)
            for field, value in item.items()
            if field not in {"sell_bronze", "discovery_maps"}
        }
        for key, item in project.content["gameplay"]["recipes"].items()
    }
    author(project)
    recipes = project.content["gameplay"]["recipes"]
    assert all(item["discovery_maps"] == ["rosee"] for item in recipes.values())
    assert all(item["sell_bronze"] >= 1 for item in recipes.values())
    assert {
        key: {
            field: value
            for field, value in item.items()
            if field not in {"sell_bronze", "discovery_maps"}
        }
        for key, item in recipes.items()
    } == mechanics
    recipes["veste"]["sell_bronze"] = 7
    before = deepcopy(project.content)
    author(project)
    assert project.content == before
