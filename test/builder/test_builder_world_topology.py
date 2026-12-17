import json
import os
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from jeuxRPG.multiplayer.map_world_editor import world_metadata
from jeuxRPG.multiplayer.world_topology import compile_world


def sector(name, zone):
    return {"name": name, "zone_id": zone, "sites": [], "exits": [], "biome": "forest"}


def test_deleted_world_metadata_never_inherits_runtime_defaults():
    maps = {"clearing": sector("Île", "clearing")}
    streets, routes = world_metadata(maps, {"rosee": {}}, [{"id": "old_route"}])
    assert streets == {} and routes == []
    places, streets, routes, _, _, _, edges = compile_world(maps)
    assert set(places) == {"clearing"}
    assert streets == {} and routes == []
    assert edges == {"clearing": {}}


def test_shared_zone_is_a_group_not_a_passage():
    maps = {"clearing": sector("Île A", "islands"), "other": sector("Île B", "islands")}
    maps["clearing"]["logical_zones"] = {"islands": {"name": "Archipel"}}
    places, _, _, _, _, entries, edges = compile_world(maps)
    assert set(places) == {"islands"}
    assert entries == {"islands": "clearing"}
    assert "other" not in edges["clearing"]
    assert edges["other"] == {}
    assert "other" not in edges["islands"]


def test_builder_gates_own_direction_duration_and_arrival():
    maps = {key: sector(key, key) for key in ("clearing", "other")}
    maps["clearing"]["exits"] = [
        {
            "destination": "other",
            "entry": [4, 6],
            "travel_minutes": 0.5,
        }
    ]
    *_, edges = compile_world(maps)
    assert edges["clearing"]["other"] == {"seconds": 30, "entry": [4, 6]}
    assert "clearing" not in edges["other"]
    maps["clearing"]["exits"] = []
    assert compile_world(maps)[-1]["clearing"] == {}


def test_repeated_direction_only_follows_authored_outgoing_passages():
    maps = {
        key: sector(key, key)
        for key in ("north_a", "north_b", "north_c", "north_d")
    }
    for source, target in (
        ("north_a", "north_b"),
        ("north_b", "north_c"),
        ("north_c", "north_d"),
    ):
        maps[source]["exits"] = [
            {"position": [1, 1], "destination": target, "entry": [2, 2]}
        ]

    edges = compile_world(maps)[-1]
    assert edges["north_a"]["north_b"]["entry"] == [2, 2]
    assert edges["north_b"]["north_c"]["entry"] == [2, 2]
    assert edges["north_c"]["north_d"]["entry"] == [2, 2]
    assert "north_a" not in edges["north_b"]
    assert "north_b" not in edges["north_c"]
    assert "north_c" not in edges["north_d"]


def test_return_passage_exists_only_when_explicitly_authored():
    maps = {key: sector(key, key) for key in ("north_a", "north_b")}
    maps["north_a"]["exits"] = [
        {"position": [1, 1], "destination": "north_b", "entry": [2, 2]}
    ]
    edges = compile_world(maps)[-1]
    assert "north_b" in edges["north_a"]
    assert "north_a" not in edges["north_b"]

    maps["north_b"]["exits"] = [
        {"position": [1, 1], "destination": "north_a", "entry": [2, 2]}
    ]
    edges = compile_world(maps)[-1]
    assert "north_a" in edges["north_b"]


def test_removed_route_and_streets_disappear_without_fallback():
    maps = {key: sector(key, key) for key in ("clearing", "port")}
    maps["clearing"]["travel_routes"] = [
        {
            "id": "ferry",
            "name": "Bateau",
            "from": "clearing",
            "to": "port",
            "distance_km": 0.5,
            "bidirectional": False,
        }
    ]
    maps["port"]["village_streets"] = {
        "square": "dock",
        "streets": [{"id": "alley", "name": "Quai", "buildings": ["shop"]}],
    }
    *_, edges = compile_world(maps)
    assert "ferry" in edges["clearing"] and "port" in edges["ferry"]
    assert "ferry" not in edges["port"]
    assert "shop" in edges["alley"]
    del maps["clearing"]["travel_routes"]
    del maps["port"]["village_streets"]
    *_, edges = compile_world(maps)
    assert not {"ferry", "dock", "alley", "shop"} & edges.keys()


def test_authored_departure_reaches_rosee_without_lisiere_for_every_process_order():
    root = Path(__file__).resolve().parents[2]
    code = """
import json
from jeuxRPG.multiplayer import fields, tutorial, world
from jeuxRPG.multiplayer.service import GameError
known = set(world.PLACES)
assert world.path("clearing", "rosee", known) == ["forest", "rosee"]
assert world.path("forest", "rosee", known) == ["rosee"]
assert world.path("lisiere", "rosee", known) == ["rosee_remparts", "rosee"]
assert world.path("clearing", "clearing_rosee", known) is None
assert "forest" not in world.graph(known).get("zone_lisiere", [])
for source in ("rosee", "forest", "clearing", "lisiere"):
    for gate in fields.MAPS[source]["exits"]:
        assert gate["destination"] in fields.MAPS
        assert not gate["world_exit"] and not gate["travel_minutes"]
        p = tutorial.new_party([{"id":"p", "name":"Passage", "class_name":"Knight"}])
        fields.start(p, 0)
        fields.enter(p, source, gate["position"], 0)
        p.update(mobs=[], mob=None, journey=["rosee"], transit=None)
        fields.transition(p, gate, "p", 0)
        assert p["field_map"] == gate["destination"]
        assert p["battle"] and p["transit"] is None and p["journey"] == []
        assert p["battle"]["players"]["p"]["position"] == gate["entry"]
p = tutorial.new_party([{"id":"p", "name":"No atlas travel", "class_name":"Knight"}])
fields.start(p, 0)
try:
    tutorial.execute(p,"p","travel",{"destination":"rosee"},0,GameError,lambda:1)
except GameError as error:
    assert error.code == "coach_only"
else:
    raise AssertionError("Travel must require a physical exit or coach")
legacy = {"position":"clearing_rosee", "transit":{"source":"clearing", "destination":"clearing_rosee"}, "journey":["rosee"], "visited":["clearing", "deleted_zone"]}
world.migrate_journey(legacy)
assert legacy["position"] == "clearing" and legacy["transit"] is None and legacy["journey"] == []
assert legacy["visited"] == ["clearing"]
print(json.dumps(world.graph(known), sort_keys=True))
"""
    results = []
    for seed in ("0", "1", "2", "3"):
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=root,
            env={
                **os.environ,
                "RPG_MAPS_FILE": str(root / "projects/authored"),
                "PYTHONHASHSEED": seed,
            },
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        results.append(json.loads(result.stdout))
    assert all(graph == results[0] for graph in results)


def test_delivered_world_matches_builder_project():
    root = Path(__file__).resolve().parents[2]
    authored = json.loads(
        (root / "projects/authored/world.json").read_text(encoding="utf-8")
    )
    delivered = json.loads(
        (root / "jeuxRPG/maps/world.json").read_text(encoding="utf-8")
    )
    assert authored == delivered


@pytest.mark.usefixtures("gui_display")
def test_builder_widgets_save_reopen_and_export_current_topology(tmp_path, monkeypatch):
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    from jeuxRPG.catalog_paths import CATALOG_NAMES
    from jeuxRPG.multiplayer import map_building, map_editor
    from jeuxRPG.multiplayer.controller_project import Project
    from jeuxRPG.multiplayer.map_layout_editor import LayoutEditor
    from jeuxRPG.multiplayer.map_world_editor import WorldEditor

    source = Path(__file__).resolve().parents[2] / "projects/authored"
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    for name in CATALOG_NAMES:
        shutil.copyfile(source / name, project_dir / name)
    project = Project(project_dir)
    monkeypatch.setattr(map_building, "MOBS", project.mobs)
    monkeypatch.setattr(map_editor, "MOBS", project.mobs)
    for name, module in (
        ("tk", tk),
        ("ttk", ttk),
        ("filedialog", filedialog),
        ("messagebox", messagebox),
        ("simpledialog", simpledialog),
    ):
        monkeypatch.setattr(map_editor, name, module, raising=False)
    try:
        root = tk.Tk()
    except tk.TclError as error:
        if "init.tcl" in str(error):
            pytest.skip("Runtime Tcl/Tk indisponible sur le runner Windows")
        raise
    root.withdraw()
    try:
        editor = map_editor.MapEditor(root, project_dir / "world.json")

        def fail_dialog(title, message, **kwargs):
            raise AssertionError(f"{title}: {message}")

        monkeypatch.setattr(editor.messages, "showerror", fail_dialog)
        layout = LayoutEditor(editor)
        layout.mode.set("Carte générale")
        layout.draw()
        assert set(layout.nodes) == set(compile_world(editor.maps)[0])
        layout.selected = "zone_rosee"
        monkeypatch.setattr(editor, "form", lambda *args: {"name": "Rosée vérifiée"})
        layout.rename()
        assert layout.nodes["zone_rosee"][2] == "Rosée vérifiée"
        layout.panel.destroy()

        roads = WorldEditor(editor)
        index = next(
            i for i, route in enumerate(roads.routes) if route["id"] == "rosee_lisiere"
        )
        roads.roads.selection_set(index)
        roads.delete_road()
        roads.apply()
        assert roads.panel.closed
        project.maps = deepcopy(editor.maps)
        project.save()

        reopened = Project(project_dir)
        topology = compile_world(reopened.maps)
        assert topology[0]["zone_rosee"]["name"] == "Rosée vérifiée"
        assert "rosee_lisiere" not in {route["id"] for route in topology[2]}
        assert topology[-1]["forest"]["rosee"]["seconds"] == 0
        exported = Project(tmp_path / "exported")
        exported.restore(reopened.state())
        exported.save()
        assert Project(exported.directory).maps == reopened.maps
    finally:
        root.destroy()
