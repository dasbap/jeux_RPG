import json

import pytest

from jeuxRPG.multiplayer import decoration_catalog


def test_catalog_discovers_future_models(tmp_path):
    path = tmp_path / "models.js"
    data = {"aliases": {"env:bank": "a", "env:new_mill": "b", "entity:test": "c"}}
    path.write_text("globalThis.RPGModelData=" + json.dumps(data) + ";")
    assert decoration_catalog.catalog(path) == {
        "bank": "Banque",
        "new_mill": "New mill",
    }


def test_asset_parameters(monkeypatch):
    monkeypatch.setattr(decoration_catalog, "catalog", lambda: {"new_mill": "Moulin"})
    item = {"kind": "asset:new_mill", "scale": 0.5, "rotation": 90, "solid": True}
    assert decoration_catalog.validate_asset(item)
    assert not decoration_catalog.validate_asset({"kind": "house"})
    with pytest.raises(ValueError):
        decoration_catalog.validate_asset(dict(item, scale=0))
    with pytest.raises(ValueError):
        decoration_catalog.validate_asset(dict(item, kind="asset:missing"))


def test_footprint_collision_and_removal():
    data = {"width": 10, "height": 10, "cover": [], "decorations": []}
    item = {
        "kind": "asset:bank",
        "position": [3, 3],
        "footprint": [[0, 0], [1, 0], [0, 1], [1, 1]],
        "solid": True,
    }
    decoration_catalog.add_asset(data, item)
    assert data["cover"] == [[3, 3], [4, 3], [3, 4], [4, 4]]
    with pytest.raises(ValueError):
        decoration_catalog.add_asset(data, dict(item, position=[4, 4]))
    decoration_catalog.remove_asset(data, item)
    assert not data["cover"]
    assert not data["decorations"]


def test_erase_click_removes_whole_model_without_brush_or_neighbors():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    model = {
        "kind": "asset:bank",
        "position": [3, 3],
        "footprint": [[0, 0], [1, 0], [0, 1], [1, 1]],
        "solid": True,
    }
    neighbor = {"kind": "tree", "position": [5, 4]}
    data = {
        "width": 10,
        "height": 10,
        "cover": [[5, 4]],
        "decorations": [neighbor],
    }
    decoration_catalog.add_asset(data, model)
    editor = MapEditor.__new__(MapEditor)
    editor.maps = {"test": data}
    editor.selected = SimpleNamespace(get=lambda: "test")
    editor.tool = SimpleNamespace(get=lambda: "Effacer")
    editor.brush = SimpleNamespace(get=lambda: "3")
    editor.coordinates = lambda event: event.point
    editor.remember = lambda: None
    editor.draw = lambda: None
    editor.status = SimpleNamespace(set=lambda value: None)
    editor.click(SimpleNamespace(point=[4, 4]))
    editor.click(SimpleNamespace(point=[5, 4]), record=False)
    assert data["decorations"] == [neighbor]
    assert data["cover"] == [[5, 4]]


def test_rotate_model_updates_collision_without_mutating_original(monkeypatch):
    monkeypatch.setattr(decoration_catalog, "catalog", lambda: {"bank": "Banque"})
    monkeypatch.setattr(
        decoration_catalog, "asset_offsets", lambda item: [[0, 0], [0, -1]]
    )
    data = {"width": 10, "height": 10, "cover": [], "decorations": []}
    item = {
        "kind": "asset:bank",
        "position": [3, 3],
        "footprint": [[0, 0], [1, 0]],
        "solid": True,
    }
    decoration_catalog.add_asset(data, item)
    rotated = decoration_catalog.rotate_asset(data, [4, 3])
    assert rotated["decorations"][0]["rotation"] == 90
    assert rotated["cover"] == [[3, 3], [3, 2]]
    assert data["cover"] == [[3, 3], [4, 3]]
    data["cover"].append([3, 2])
    with pytest.raises(ValueError):
        decoration_catalog.rotate_asset(data, [3, 3])
    assert data["cover"] == [[3, 3], [4, 3], [3, 2]]
