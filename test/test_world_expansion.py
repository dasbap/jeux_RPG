"""Regression checks for the distributed world expansion, using the real Builder."""

import shutil
from copy import deepcopy
from pathlib import Path

import pytest

from jeuxRPG.multiplayer import tactics
from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.map_playability import _reachable_cells, issues
from jeuxRPG.multiplayer.world_topology import compile_world
from scripts.audit_map_links import reachable
from scripts.author_brume_coast import MAIN
from scripts.author_world_expansion import REGIONS, author


@pytest.fixture(scope="module")
def expanded(tmp_path_factory, without_port_quests):
    target = tmp_path_factory.mktemp("world") / "project"
    shutil.copytree(Path(__file__).resolve().parents[1] / "projects/authored", target)
    project = Project(target)
    without_port_quests(project)
    added = {
        key
        for key, data in project.maps.items()
        if data.get("zone_id", "").startswith("expedition_")
    }
    for key in added:
        del project.maps[key]
    for data in project.maps.values():
        data["exits"] = [g for g in data["exits"] if g["destination"] not in added]
    root = project.maps["clearing"]
    root.pop("world_expansion_revision", None)
    for zone in list(root["logical_zones"]):
        if zone.startswith("expedition_"):
            del root["logical_zones"][zone]
    before = deepcopy(project.maps)
    assert author(project)
    return project, before


def test_twenty_four_maps_and_eight_visible_regions(expanded):
    project, before = expanded
    added = set(project.maps) - set(before)
    assert len(added) == 24
    assert len(REGIONS) == 8
    places, *_ = compile_world(project.maps)
    for region in REGIONS:
        assert region["id"] in places
        assert (
            len([k for k in added if project.maps[k]["zone_id"] == region["id"]]) == 3
        )
    assert (
        len({(project.maps[k]["width"], project.maps[k]["height"]) for k in added}) >= 8
    )
    assert len({project.maps[k]["biome"] for k in added}) >= 5


def test_exploration_returns_and_does_not_skip_the_brume_road(expanded):
    project, _ = expanded
    graph = {k: [g["destination"] for g in d["exits"]] for k, d in project.maps.items()}
    assert reachable(graph, "clearing") == set(project.maps)
    for region in REGIONS:
        for key in region["maps"]:
            assert "clearing" in reachable(graph, key)
    for required in MAIN:
        without_step = {
            key: [target for target in targets if target != required]
            for key, targets in graph.items()
            if key != required
        }
        assert "brume" not in reachable(without_step, "rosee_habitations")
    assert not issues(project.maps)


def test_existing_people_equipment_and_progression_are_preserved(expanded):
    project, before = expanded
    for key, old in before.items():
        assert project.maps[key]["sites"] == old["sites"]
        assert project.maps[key].get("spawners") == old.get("spawners")
        assert all(g in project.maps[key]["exits"] for g in old["exits"])
    for region in REGIONS:
        for key in region["maps"]:
            data = project.maps[key]
            assert all(g["world_exit"] is False for g in data["exits"])
            wet = set(map(tuple, data["water"])) - set(map(tuple, data["bridges"]))
            assert wet <= set(map(tuple, data["blocked"]))
            assert all(s["mob_id"] in project.mobs for s in data["spawners"])


def test_author_preserves_builder_edits_and_round_trips(expanded):
    project, _ = expanded
    before = deepcopy(project.state())
    assert not author(project)
    assert project.state() == before
    assert project.validate()
    project.save()
    assert Project(project.directory).maps == project.maps


def test_three_islets_can_all_be_explored_and_pine_island_has_trees(expanded):
    project, _ = expanded
    data = project.maps["expedition_recifs"]
    start = (data["width"] // 2, data["height"] // 2)
    reached = _reachable_cells(start, lambda p: tactics.walkable(data, p))
    for x, y in ((0.79, 0.25), (0.82, 0.81)):
        assert (round(data["width"] * x), round(data["height"] * y)) in reached
    assert any(
        d["kind"] == "tree" for d in project.maps["expedition_ile_pins"]["decorations"]
    )
