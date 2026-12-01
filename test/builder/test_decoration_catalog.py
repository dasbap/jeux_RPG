import json

import pytest

from jeuxRPG.multiplayer import decoration_catalog


def test_catalog_discovers_future_models(tmp_path):
    path = tmp_path / "models.js"
    data = {"aliases": {"env:bank": "a", "env:new_mill": "b", "entity:test": "c"}}
    path.write_text("globalThis.RPGModelData=" + json.dumps(data) + ";")
    assert decoration_catalog.catalog(path) == {"bank": "Banque", "new_mill": "New mill"}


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
