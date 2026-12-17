from jeuxRPG.multiplayer import world


def test_gate_direction_uses_cardinal_edges():
    definition = {"width": 10, "height": 8}
    assert world.gate_direction(definition, {"position": [4, 0]}) == "Nord"
    assert world.gate_direction(definition, {"position": [9, 3]}) == "Est"
    assert world.gate_direction(definition, {"position": [4, 7]}) == "Sud"
    assert world.gate_direction(definition, {"position": [0, 3]}) == "Ouest"


def test_global_routes_keep_the_cardinal_direction_of_the_declared_exit(monkeypatch):
    maps = {
        "clearing": {
            "logical_zones": {
                "zone_source": {"name": "Source"},
                "zone_target": {"name": "Target"},
            },
            "travel_routes": [],
        },
        "source": {
            "name": "Source",
            "zone_id": "zone_source",
            "width": 10,
            "height": 8,
            "exits": [
                {
                    "position": [9, 3],
                    "destination": "target",
                    "entry": [0, 3],
                    "name": "Passage vers Target",
                }
            ],
        },
        "target": {
            "name": "Target",
            "zone_id": "zone_target",
            "width": 10,
            "height": 8,
            "exits": [],
        },
    }
    monkeypatch.setattr(world, "WORLD_MAP_DATA", maps)
    monkeypatch.setattr(world, "PLACES", {"zone_source": {}, "zone_target": {}})
    monkeypatch.setattr(world, "ROUTES", [])

    routes = world._visible_routes(
        {"zone_source", "zone_target"}, "clearing", False, False
    )
    passage = next(
        route
        for route in routes
        if route["from_point"] == "source" and route["to_point"] == "target"
    )
    assert passage["direction"] == "Est"


def test_invalid_gate_geometry_has_no_cardinal_direction():
    definition = {"width": 10, "height": 8}
    assert world.gate_direction({"width": 0, "height": 8}, {"position": [0, 0]}) is None
    assert world.gate_direction(definition, {"position": [0]}) is None
    assert world.gate_direction(definition, {"position": [4, 3]}) is None
    assert world.gate_direction(definition, {"position": [0, 0]}) is None
