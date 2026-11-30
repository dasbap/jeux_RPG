from copy import deepcopy

from jeuxRPG.multiplayer.controller_project import Project
from scripts.author_bestiary_notes import author


def test_progressive_bestiary_and_guild_counters_preserve_world_routes_and_custom_rules():
    project = Project("projects/authored")
    terrain = {
        key: {
            field: deepcopy(value.get(field))
            for field in ("blocked", "cover", "water", "exits", "paths")
        }
        for key, value in project.maps.items()
    }
    author(project)
    settings = project.content["gameplay"]["rules"]["bestiary"]
    assert settings["enabled"] and [
        settings[key] for key in ("first_kills", "familiar_kills", "expert_kills")
    ] == [1, 5, 15]
    assert all(
        any(site.get("lore_seller") for site in project.maps[key]["sites"])
        for key in ("rosee", "brume")
    )
    settings["guild_info_bronze"] = 70
    state = project.state()
    assert author(project) == []
    assert project.state() == state
    assert {
        key: {field: value.get(field) for field in terrain[key]}
        for key, value in project.maps.items()
    } == terrain
