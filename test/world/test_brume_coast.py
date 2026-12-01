import shutil
from collections import deque
from copy import deepcopy
from pathlib import Path

import pytest

from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.map_playability import issues
from jeuxRPG.multiplayer.world_topology import compile_world
from scripts.author_brume_coast import MAIN, SIDE, author


@pytest.fixture
def expanded(tmp_path, without_port_quests):
    source = Path(__file__).resolve().parents[2] / "projects/authored"
    target = tmp_path / "project"
    shutil.copytree(source, target)
    project = Project(target)
    without_port_quests(project)
    # Exercise generation even after the delivered project contains the expansion.
    # Isolate this older author from later expeditions anchored on its road maps.
    expeditions = {
        key
        for key, data in project.maps.items()
        if data.get("zone_id", "").startswith("expedition_")
    }
    for key in expeditions:
        del project.maps[key]
    for data in project.maps.values():
        data["exits"] = [
            g for g in data["exits"] if g["destination"] not in expeditions
        ]
    root = project.maps["clearing"]
    root.pop("world_expansion_revision", None)
    for zone in list(root["logical_zones"]):
        if zone.startswith("expedition_"):
            del root["logical_zones"][zone]
    for key in (*MAIN, *SIDE):
        project.maps.pop(key, None)
    project.maps["clearing"].pop("brume_coast_revision", None)
    for data in project.maps.values():
        data["exits"] = [
            g for g in data["exits"] if g["destination"] not in (*MAIN, *SIDE)
        ]
    assert author(project)
    return project


def shortest(graph, start, goal):
    pending = deque([(start, [start])])
    seen = {start}
    while pending:
        node, path = pending.popleft()
        if node == goal:
            return path
        for target in graph.get(node, []):
            if target not in seen:
                seen.add(target)
                pending.append((target, [*path, target]))
    return []


def test_rosee_brume_walk_passes_ten_varied_maps_without_a_graph_shortcut(expanded):
    graph = {
        key: [g["destination"] for g in data["exits"]]
        for key, data in expanded.maps.items()
    }
    path = shortest(graph, "rosee_habitations", "brume")
    assert path[1:-1] == list(MAIN)
    assert len(MAIN) >= 10
    assert (
        len({(expanded.maps[k]["width"], expanded.maps[k]["height"]) for k in MAIN})
        >= 5
    )
    *_, edges = compile_world(expanded.maps)
    assert shortest(edges, "rosee", "brume")
    assert all(key in shortest(edges, "rosee", "brume") for key in MAIN)


def test_ravine_can_be_descended_explored_and_left_without_skipping_the_main_road(
    expanded,
):
    maps = expanded.maps
    graph = {
        key: [g["destination"] for g in data["exits"]] for key, data in maps.items()
    }
    assert "ravin_brume_descente" in graph["route_brume_ravin"]
    assert maps["ravin_brume_grotte"]["biome"] == "cave"
    assert maps["ravin_brume_sources"]["biome"] == "cave"
    for key in SIDE[:3]:
        assert shortest(graph, key, "route_brume_ravin")
        assert "route_brume_ravin" in shortest(graph, key, "brume")
    assert not issues(maps)


def test_port_and_water_maps_preserve_existing_people_and_islands_are_reachable(
    expanded,
):
    maps = expanded.maps
    assert "port" in maps["brume"]["name"].lower()
    assert {s["id"] for s in maps["brume"]["sites"]} >= {
        "elyne",
        "oriel",
        "coach_brume",
    }
    assert maps["brume"]["biome"] == "village"
    assert any(d["kind"] == "boat" for d in maps["brume"]["decorations"])
    for key in [
        "brume_lac",
        "brume_plage",
        "brume_delta",
        "brume_ocean",
        "brume_ile_phare",
        "brume_ile_coquillages",
    ]:
        assert len(maps[key]["water"]) > maps[key]["width"]
    graph = {
        key: [g["destination"] for g in data["exits"]] for key, data in maps.items()
    }
    for key in ["brume_ile_phare", "brume_ile_coquillages"]:
        assert shortest(graph, "brume", key)
        assert shortest(graph, key, "brume")
    assert maps["brume_ocean"]["bridges"]
    for key in (*MAIN, *SIDE, "brume"):
        water = set(map(tuple, maps[key]["water"]))
        bridges = set(map(tuple, maps[key]["bridges"]))
        assert water - bridges <= set(map(tuple, maps[key]["blocked"]))


def test_authoring_is_repeatable_and_round_trips_through_the_builder(expanded):
    before = deepcopy(expanded.state())
    author(expanded)
    assert expanded.state() == before
    assert expanded.validate()
    expanded.save()
    assert Project(expanded.directory).maps == expanded.maps
