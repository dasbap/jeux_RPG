from copy import deepcopy

from jeuxRPG.multiplayer.controller_project import Project
from scripts.author_banks import author


def test_bank_counters_preserve_terrain_routes_and_are_idempotent():
    project = Project("projects/authored")
    before = {
        key: {
            field: deepcopy(value.get(field))
            for field in ("blocked", "cover", "water", "paths", "exits")
        }
        for key, value in project.maps.items()
    }
    author(project)
    assert all(
        any(site.get("bank") for site in project.maps[key]["sites"])
        for key in ("rosee", "brume")
    )
    assert {
        key: {field: value.get(field) for field in before[key]}
        for key, value in project.maps.items()
    } == before
    state = project.state()
    assert author(project) == []
    assert project.state() == state
