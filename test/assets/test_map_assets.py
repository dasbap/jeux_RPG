import json
from copy import deepcopy
from pathlib import Path

import pytest

from jeuxRPG.multiplayer import fields, map_assets, tactics, tutorial
from jeuxRPG.multiplayer.service import GameError


def maps():
    return deepcopy(fields.MAPS)


def test_explicit_map_file_does_not_read_installed_catalog(tmp_path, monkeypatch):
    path = tmp_path / "world.json"
    data = maps()
    map_assets.save(path, data)
    monkeypatch.setenv("RPG_MAPS_FILE", str(path))

    def unavailable_catalog(*args, **kwargs):
        raise AssertionError("Installed catalog must not be read")

    monkeypatch.setattr(map_assets, "read_catalog", unavailable_catalog)
    assert map_assets.configured()["clearing"]["width"] == data["clearing"]["width"]


def test_map_file_roundtrip_and_atomic_save(tmp_path):
    path = tmp_path / "maps.json"
    data = maps()
    data["rosee"]["sites"].append(
        {
            "id": "guide",
            "name": "Guide",
            "position": [33, 20],
            "dialogue": "Suivez-moi",
            "owner": "leader",
        }
    )
    map_assets.save(path, data)
    assert map_assets.load(path) == data
    assert not path.with_suffix(".json.tmp").exists()


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["clearing"]["spawns"].append([200, 1]),
        lambda d: d["clearing"]["spawns"].append(d["clearing"]["cover"][0]),
        lambda d: d["clearing"]["exits"][0].update(destination="unknown"),
        lambda d: d["clearing"]["exits"][0].update(world_exit="true"),
        lambda d: d["clearing"]["exits"][0].update(destination="rosee", entry=[200, 1]),
        lambda d: d["clearing"]["exits"].append(deepcopy(d["clearing"]["exits"][0])),
        lambda d: d["rosee"]["sites"].append(deepcopy(d["rosee"]["sites"][0])),
        lambda d: d.pop("clearing"),
        lambda d: d["clearing"].update(width=10000),
        lambda d: d["clearing"].update(exits=[]),
    ],
)
def test_invalid_map_is_rejected_without_overwriting_file(tmp_path, change):
    path = tmp_path / "maps.json"
    map_assets.save(path, maps())
    before = path.read_bytes()
    data = maps()
    change(data)
    with pytest.raises(ValueError):
        map_assets.save(path, data)
    assert path.read_bytes() == before


def test_water_separating_exit_is_rejected():
    data = maps()
    definition = data["clearing"]
    definition["blocked"] += [[28, y] for y in range(definition["height"])]
    with pytest.raises(ValueError, match="inaccessible"):
        map_assets.validate(data)


def test_dungeon_metadata_and_unique_rooms_are_validated():
    data = maps()
    data["cave_1"]["dungeon"] = {
        "id": "grotte_test",
        "room": 1,
        "final": False,
        "lock_until_clear": True,
    }
    data["cave_2"]["dungeon"] = {
        "id": "grotte_test",
        "room": 2,
        "final": False,
        "lock_until_clear": True,
    }
    data["cave_3"]["dungeon"] = {
        "id": "grotte_test",
        "room": 3,
        "final": True,
        "lock_until_clear": True,
    }
    assert map_assets.validate(data)["cave_3"]["dungeon"]["final"]
    data["cave_2"]["dungeon"]["room"] = 1
    with pytest.raises(ValueError, match="dupliquée"):
        map_assets.validate(data)


def test_invalid_dungeon_metadata_is_rejected():
    data = maps()
    data["cave_1"]["dungeon"] = {
        "id": "BAD ID",
        "room": 0,
        "final": "oui",
        "lock_until_clear": True,
    }
    with pytest.raises(ValueError, match="donjon"):
        map_assets.validate(data)


def test_custom_map_and_teleport_are_validated():
    data = maps()
    data["custom"] = fields.terrain(
        "custom", "Jardin", 10, 10, [], [fields.gate(0, 5, "rosee", [1, 20], "Rosée")]
    )
    data["rosee"]["exits"].append(fields.gate(1, 20, "custom", [1, 5], "Jardin"))
    assert "custom" in map_assets.validate(data)


def test_configured_maps_require_valid_json(tmp_path, monkeypatch):
    path = tmp_path / "maps.json"
    path.write_text(json.dumps(maps()))
    monkeypatch.setenv("RPG_MAPS_FILE", str(path))
    configured = map_assets.configured({})
    assert all(definition.pop("terrain_version") for definition in configured.values())
    expected = maps()
    for definition in expected.values():
        definition.pop("terrain_version", None)
    assert configured == expected
    path.write_text("{}")
    with pytest.raises(ValueError):
        map_assets.configured(maps())


def test_linked_npc_follows_and_crosses_maps(monkeypatch):
    data = tutorial.new_party([{"id": "p", "name": "Test", "class_name": "Knight"}])
    fields.start(data, 0)
    definition = deepcopy(fields.MAPS["clearing"])
    definition["sites"].append(
        {
            "id": "guide",
            "name": "Guide",
            "position": [1, 8],
            "owner": "leader",
            "dialogue": "Bonjour",
        }
    )
    monkeypatch.setitem(fields.MAPS, "clearing", definition)
    monkeypatch.setitem(tactics.PRESETS, definition["id"], definition)
    data["mobs"] = []
    data["battle"]["players"]["p"]["position"] = [6, 10]
    characters = {
        key: tutorial.unpack(actor) for key, actor in data["characters"].items()
    }
    tactics.advance_companions(data, characters, definition, 0)
    npc = data["battle"]["companions"]["guide"]
    assert npc["owner"] == "p"
    assert tactics.distance(npc["position"], [6, 10]) < tactics.distance(
        [1, 8], [6, 10]
    )
    before = npc["position"][:]
    tactics.advance_companions(data, characters, definition, 0.1)
    assert npc["position"] == before
    fields.enter(data, "rosee", [1, 20], 2)
    npc = data["battle"]["companions"]["guide"]
    assert (
        tactics.distance(npc["position"], data["battle"]["players"]["p"]["position"])
        <= 2
    )
    data["mobs"] = []
    assert fields.execute(
        data, "p", "talk", {"npc": "guide"}, 2, GameError, lambda: 0.5
    )[0] == ["Guide : Bonjour"]
    data["battle"]["players"]["p"]["position"] = [10, 20]
    with pytest.raises(GameError):
        fields.execute(data, "p", "talk", {"npc": "guide"}, 2, GameError, lambda: 0.5)
    assert any(
        site["id"] == "guide" for site in tactics.view(data, 2, "p")["map"]["sites"]
    )


def test_graphical_editor_painting_undo_and_object_properties():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    class Variable:
        def __init__(self, value):
            self.value = value

        def get(self):
            return self.value

        def set(self, value):
            self.value = value

    class Canvas:
        def canvasx(self, value):
            return value

        def canvasy(self, value):
            return value

    editor = MapEditor.__new__(MapEditor)
    editor.maps = maps()
    editor.history = []
    editor.size = 24
    editor.selected = Variable("clearing")
    editor.tool = Variable("Eau")
    editor.canvas = Canvas()
    editor.choice = SimpleNamespace(configure=lambda **values: None)
    editor.draw = lambda: None
    event = SimpleNamespace(x=48, y=240)
    editor.click(event)
    assert [2, 10] in editor.maps["clearing"]["blocked"]
    assert not tactics.walkable(editor.maps["clearing"], [2, 10])
    editor.tool.set("Pont")
    editor.click(event)
    assert tactics.walkable(editor.maps["clearing"], [2, 10])
    assert [2, 10] in editor.maps["clearing"]["bridges"]
    editor.undo()
    assert [2, 10] in editor.maps["clearing"]["blocked"]
    editor.tool.set("Sol")
    editor.click(event)
    editor.tool.set("Téléportation")
    editor.form = lambda title, values: {
        "name": "Rosée",
        "destination": "rosee",
        "entry": "1,20",
    }
    editor.click(event)
    assert editor.maps["clearing"]["exits"][-1]["entry"] == [1, 20]
    editor.tool.set("PNJ")
    editor.form = lambda title, values: {
        "id": "guide",
        "name": "Guide",
        "dialogue": "Bienvenue",
        "owner": "leader",
    }
    editor.click(SimpleNamespace(x=72, y=240))
    assert editor.maps["clearing"]["sites"][-1]["owner"] == "leader"
    map_assets.validate(editor.maps)


def test_graphical_editor_draws_grid_decorations_and_entities():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    editor = MapEditor.__new__(MapEditor)
    editor.maps = maps()
    editor.selected = SimpleNamespace(get=lambda: "rosee")
    editor.size = 24
    rectangles, labels = [], []
    editor.canvas = SimpleNamespace(
        delete=lambda *args: None,
        configure=lambda **values: None,
        create_rectangle=lambda *args, **values: rectangles.append(values),
        create_text=lambda *args, **values: labels.append(values),
    )
    editor.draw()
    definition = editor.maps["rosee"]
    assert len(rectangles) == definition["width"] * definition["height"]
    assert any(rectangle["fill"] == "#348aba" for rectangle in rectangles)
    assert any(label["text"] == "↗" for label in labels)
    assert any(label["text"] == "N" for label in labels)


def test_modified_terrain_relocates_existing_companion(monkeypatch):
    data = tutorial.new_party([{"id": "p", "name": "Test", "class_name": "Knight"}])
    fields.start(data, 0)
    data["battle"]["companions"] = {
        "guide": {"id": "guide", "position": [2, 10], "owner": "p", "name": "Guide"}
    }
    definition = deepcopy(fields.MAPS["clearing"])
    definition["blocked"].append([2, 10])
    definition["terrain_version"] = "edited"
    monkeypatch.setitem(tactics.PRESETS, definition["id"], definition)
    fields.migrate_terrain(data)
    assert data["battle"]["terrain_version"] == "edited"
    assert tactics.walkable(
        definition, data["battle"]["companions"]["guide"]["position"]
    )


def test_editor_renames_display_name_and_keeps_map_identifier():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    editor = MapEditor.__new__(MapEditor)
    editor.maps = maps()
    editor.selected = SimpleNamespace(get=lambda: "rosee")
    editor.choice = SimpleNamespace(configure=lambda **values: None)
    editor.history = []
    editor.draw = lambda: None
    editor.form = lambda title, values: {
        "name": "Rosée renommée",
        "width": "64",
        "height": "40",
        "biome": "village",
    }
    editor.properties()
    assert editor.maps["rosee"]["name"] == "Rosée renommée"
    assert editor.map_labels["Rosée renommée [rosee] · niv. 1"] == "rosee"
    assert editor.maps["rosee"]["id"] == "field_rosee"


def test_editor_creates_practicable_bidirectional_gate():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    editor = MapEditor.__new__(MapEditor)
    editor.maps = maps()
    editor.selected = SimpleNamespace(get=lambda: "clearing")
    editor.set_gate(
        [2, 10],
        {
            "name": "Rosée",
            "destination": "rosee",
            "entry": "2,20",
            "bidirectional": True,
        },
    )
    reverse = editor.maps["rosee"]["exits"][-1]
    assert reverse["destination"] == "clearing"
    assert reverse["position"] != [2, 20]
    assert reverse["entry"] != [2, 10]
    map_assets.validate(editor.maps)


def test_builder_world_exit_preserves_route_duration_and_survives_save(tmp_path):
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    editor = MapEditor.__new__(MapEditor)
    editor.maps = maps()
    editor.selected = SimpleNamespace(get=lambda: "clearing")
    editor.set_gate(
        [2, 10],
        {
            "name": "Carte globale",
            "destination": "rosee",
            "entry": "2,20",
            "bidirectional": True,
            "world_exit": True,
            "travel_minutes": 0.5,
        },
    )
    gate = editor.maps["clearing"]["exits"][-1]
    assert gate["world_exit"] is True and gate["destination"] == "rosee"
    assert gate["travel_minutes"] == 0.5
    assert editor.maps["rosee"]["exits"][-1]["world_exit"] is True
    path = tmp_path / "world.json"
    map_assets.save(path, editor.maps)
    assert map_assets.load(path) == editor.maps


def test_editor_complete_exit_ignores_unused_arrival_and_preserves_origin():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    editor = MapEditor.__new__(MapEditor)
    editor.maps = maps()
    editor.selected = SimpleNamespace(get=lambda: "clearing")
    editor.set_gate(
        [2, 10],
        {"name": "Sortie", "destination": "", "entry": "", "fast_destination": "rosee"},
    )
    assert editor.maps["clearing"]["exits"][-1]["entry"] is None
    assert editor.maps["clearing"]["exits"][-1]["fast_destination"] == "rosee"
    before = deepcopy(editor.maps)
    with pytest.raises(ValueError):
        editor.set_gate(
            [3, 10], {"name": "Erreur", "destination": "rosee", "entry": "0,20"}
        )
    assert editor.maps == before


def test_json_directory_combines_field_files_and_excludes_encounters(tmp_path):
    data = maps()
    forest = {key: value for key, value in data.items() if key.startswith("clearing")}
    rest = {key: value for key, value in data.items() if key not in forest}
    (tmp_path / "forest.json").write_text(json.dumps(forest))
    (tmp_path / "villages.json").write_text(json.dumps(rest))
    (tmp_path / "encounters.json").write_text(
        json.dumps({"kind": "encounters", "maps": {"test": {}}})
    )
    assert map_assets.load(tmp_path) == data
    (tmp_path / "duplicate.json").write_text(json.dumps(forest))
    with pytest.raises(ValueError, match="dupliquée"):
        map_assets.load(tmp_path)


def test_installed_default_catalog_ignores_leftover_export_copies(
    tmp_path, monkeypatch
):
    from jeuxRPG import catalog_paths

    directory = tmp_path / "installed" / "maps"
    directory.mkdir(parents=True)
    data = maps()
    (directory / "world.json").write_text(json.dumps(data), encoding="utf-8")
    (directory / "world_1.json").write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(catalog_paths, "PACKAGED", directory)
    monkeypatch.setattr(catalog_paths, "project_directory", lambda: directory)
    assert map_assets.read_catalog("fields") == data
    with pytest.raises(ValueError, match="dupliquée"):
        map_assets.read_catalog("fields", directory)


@pytest.mark.parametrize(
    ("map_id", "field", "valid", "invalid"),
    [
        ("clearing", "faction_relations", {"guards": {"guild": "friendly"}}, []),
        (
            "rosee",
            "local_economy",
            {
                "production": {"food": 1, "wood": 0, "stone": 0, "gold": 0},
                "goods": [],
            },
            {"production": {}, "goods": []},
        ),
    ],
)
def test_editor_validates_and_removes_map_policies(map_id, field, valid, invalid):
    import json
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    editor = MapEditor.__new__(MapEditor)
    editor.maps = maps()
    editor.selected = SimpleNamespace(get=lambda: map_id)
    editor.history = []
    editor.refresh_choice = editor.draw = lambda: None
    errors = []
    editor._messages = SimpleNamespace(
        showerror=lambda title, message: errors.append(message)
    )

    def submit(policy):
        def form(title, values):
            assert field in values
            return {**values, field: policy}

        editor.form = form
        editor.properties()

    submit(json.dumps(valid))
    assert editor.maps[map_id][field] == valid
    submit(json.dumps(invalid))
    assert errors and len(editor.history) == 1
    assert editor.maps[map_id][field] == valid
    submit("")
    assert field not in editor.maps[map_id]


def test_editor_preserves_npc_profile_and_rejects_an_invalid_affiliation():
    import json
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    editor = MapEditor.__new__(MapEditor)
    editor.maps = maps()
    editor.selected = SimpleNamespace(get=lambda: "rosee")
    errors = []
    editor._messages = SimpleNamespace(
        showerror=lambda title, message: errors.append(message)
    )
    definition = editor.maps["rosee"]
    site = next(site for site in definition["sites"] if site["id"] == "mira")
    profile = {"role": "responsable des patrouilles", "affiliation": "Garde de Rosée"}
    site["rp_profile"] = profile

    def form(title, values):
        assert json.loads(values["rp_profile"]) == profile
        return {**values, "name": "Mira, responsable des patrouilles"}

    editor.form = form
    assert editor._edit_portal_or_site(site["position"], definition, "PNJ")
    saved = next(item for item in definition["sites"] if item["id"] == "mira")
    assert saved["rp_profile"] == profile
    editor.form = lambda title, values: {**values, "rp_profile": '{"affiliation": 5}'}
    assert not editor._edit_portal_or_site(saved["position"], definition, "PNJ")
    assert errors and "affiliation" in errors[-1]
    assert saved in definition["sites"]


def test_passage_contract_reads_legacy_fields_without_rewriting_maps():
    from jeuxRPG.multiplayer import passage_contract

    data = maps()
    before = deepcopy(data)
    legacy = data["clearing"]["exits"][0]
    contract = passage_contract.contract(data, "clearing", legacy)

    assert contract["id"] == f"clearing:{legacy['position'][0]}:{legacy['position'][1]}"
    assert contract["type"] == "boundary"
    assert contract["position"] == legacy["position"]
    assert contract["destination"] == legacy["destination"]
    assert contract["entry"] == legacy["entry"]
    assert contract["access"] == {"state": "open"}
    assert contract["direction"] in ("one_way", "bidirectional")
    assert data == before
    assert "type" not in legacy and "access" not in legacy


def test_passage_contract_validates_explicit_type_and_event_access():
    data = maps()
    gate = data["clearing"]["exits"][0]
    gate["type"] = "stairs"
    gate["access"] = {"state": "event", "event_id": "bridge_open"}
    validated = map_assets.validate(data)
    assert validated["clearing"]["exits"][0]["type"] == "stairs"
    assert validated["clearing"]["exits"][0]["access"] == {
        "state": "event",
        "event_id": "bridge_open",
    }


@pytest.mark.parametrize(
    "access",
    [
        {"state": "unknown"},
        {"state": "event"},
        {"state": "locked", "event_id": "unexpected"},
        "locked",
    ],
)
def test_invalid_passage_access_conditions_are_rejected(access):
    data = maps()
    data["clearing"]["exits"][0]["access"] = access
    with pytest.raises(ValueError, match="accès|Accès|événement|État"):
        map_assets.validate(data)


def test_builder_saves_passage_type_and_event_condition():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_editor import MapEditor

    editor = MapEditor.__new__(MapEditor)
    editor.maps = maps()
    editor.selected = SimpleNamespace(get=lambda: "clearing")
    editor.set_gate(
        [2, 10],
        {
            "name": "Escalier verrouillé par événement",
            "destination": "rosee",
            "entry": "2,20",
            "passage_type": "stairs",
            "access_state": "event",
            "access_event_id": "bridge_open",
        },
    )
    gate = next(
        item for item in editor.maps["clearing"]["exits"] if item["position"] == [2, 10]
    )
    assert gate["type"] == "stairs"
    assert gate["access"] == {"state": "event", "event_id": "bridge_open"}
    map_assets.validate(editor.maps)


def test_special_travel_route_uses_the_shared_passage_shape():
    from jeuxRPG.multiplayer import passage_contract

    route = maps()["clearing"]["travel_routes"][0]
    contract = passage_contract.route_contract(route)
    assert contract == {
        "id": route["id"],
        "type": "special",
        "position": None,
        "destination": route["to"],
        "entry": None,
        "access": {"state": "open"},
        "direction": "bidirectional" if route.get("bidirectional", True) else "one_way",
    }


def test_boundary_type_and_bidirectionality_require_declared_topology():
    from jeuxRPG.multiplayer import passage_contract

    source_catalog = Path(__file__).resolve().parents[2] / "jeuxRPG" / "maps"
    data = map_assets.load(source_catalog)
    passage = deepcopy(data["clearing"]["exits"][0])
    passage["position"] = [2, 2]
    passage["type"] = "boundary"
    with pytest.raises(ValueError, match="bord"):
        passage_contract.validate_exit(data, "clearing", passage)

    one_way = deepcopy(
        next(
            item for item in data["cave_2"]["exits"] if item["destination"] == "lisiere"
        )
    )
    assert not any(item["destination"] == "cave_2" for item in data["lisiere"]["exits"])
    one_way["direction"] = "bidirectional"
    with pytest.raises(ValueError, match="retour"):
        passage_contract.validate_exit(data, "cave_2", one_way)


def test_catalog_load_uses_matching_species_catalog_and_rejects_unknown_species():
    source_catalog = Path(__file__).resolve().parents[2] / "jeuxRPG" / "maps"
    data = map_assets.load(source_catalog)
    assert len(data["lisiere"]["spawners"]) == len(data["lisiere"]["spawns"])

    invalid = deepcopy(data)
    invalid["lisiere"]["spawners"][0]["mob_id"] = "missing_species"
    mobs = map_assets.read_catalog("mobs", source_catalog)
    with pytest.raises(
        ValueError, match="spawner dupliqué, position ou espèce invalide"
    ):
        map_assets.validate(invalid, mobs)


@pytest.mark.parametrize(
    "passage_type",
    ["physical", "door", "stairs", "tunnel", "boundary"],
)
def test_declared_physical_passage_types_validate(passage_type):
    data = maps()
    data["clearing"]["exits"][0]["type"] = passage_type
    assert map_assets.validate(data)["clearing"]["exits"][0]["type"] == passage_type


def test_special_passage_type_validates_without_physical_arrival():
    data = maps()
    passage = data["clearing"]["exits"][0]
    passage.update(
        type="special",
        destination=None,
        entry=None,
        fast_destination="rosee",
    )
    assert map_assets.validate(data)["clearing"]["exits"][0]["type"] == "special"


def test_passage_type_and_access_survive_catalog_save_reload(tmp_path):
    data = maps()
    passage = data["clearing"]["exits"][0]
    passage["type"] = "door"
    passage["access"] = {"state": "event", "event_id": "gate_open"}
    path = tmp_path / "world.json"
    map_assets.save(path, data)
    loaded = map_assets.load(path)
    restored = loaded["clearing"]["exits"][0]
    assert restored["type"] == "door"
    assert restored["access"] == {"state": "event", "event_id": "gate_open"}
