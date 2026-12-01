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
