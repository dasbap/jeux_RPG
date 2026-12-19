import json

from jeuxRPG._class.place.map_hierarchy import load_town_graph


def test_town_graph_preserves_authored_pois_and_entry_points(tmp_path):
    towns_path = tmp_path / "towns.json"
    pois = [
        {"id": "inn", "name": "Auberge", "type": "inn", "position": [4, 7]},
        {"id": "forge", "name": "Forge", "type": "forge", "position": [8, 3]},
    ]
    entries = [
        {"id": "north_gate", "position": [0, 5]},
        {"id": "south_gate", "position": [12, 5]},
    ]
    towns_path.write_text(
        json.dumps(
            {
                "towns": [
                    {
                        "name": "Rosée",
                        "size": [13, 11],
                        "buildings": pois,
                        "entry_points": entries,
                    }
                ],
                "paths": [],
            }
        ),
        encoding="utf-8",
    )

    town = load_town_graph(str(towns_path))["Rosée"]

    assert town.size == (13, 11)
    assert town.pois == pois
    assert town.entry_points == entries
    assert town.entry_district.name == "Centre"


def test_town_graph_keeps_poi_metadata_independent_between_towns(tmp_path):
    towns_path = tmp_path / "towns.json"
    towns_path.write_text(
        json.dumps(
            {
                "towns": [
                    {"name": "A", "buildings": [{"id": "inn", "position": [2, 3]}]},
                    {"name": "B", "buildings": [{"id": "shop", "position": [5, 6]}]},
                ],
                "paths": [],
            }
        ),
        encoding="utf-8",
    )

    towns = load_town_graph(str(towns_path))

    assert towns["A"].pois == [{"id": "inn", "position": [2, 3]}]
    assert towns["B"].pois == [{"id": "shop", "position": [5, 6]}]
    assert towns["A"].pois is not towns["B"].pois


def test_town_graph_ignores_removed_coordinate_fields(tmp_path):
    towns_path = tmp_path / "towns.json"
    towns_path.write_text(
        json.dumps(
            {
                "towns": [
                    {"name": "A", "x": 120, "y": 240, "buildings": []},
                    {"name": "B", "x": 900, "y": 700, "buildings": []},
                ],
                "paths": [{"from": "A", "to": "B", "bidirectional": False}],
            }
        ),
        encoding="utf-8",
    )

    towns = load_town_graph(str(towns_path))

    assert not hasattr(towns["A"], "x")
    assert not hasattr(towns["A"], "y")
    assert towns["A"].can_travel_to("B")
    assert not towns["B"].can_travel_to("A")
