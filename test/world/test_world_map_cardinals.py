from jeuxRPG.multiplayer import world


def test_gate_direction_uses_cardinal_edges():
    definition = {"width": 10, "height": 8}
    assert world.gate_direction(definition, {"position": [4, 0]}) == "Nord"
    assert world.gate_direction(definition, {"position": [9, 3]}) == "Est"
    assert world.gate_direction(definition, {"position": [4, 7]}) == "Sud"
    assert world.gate_direction(definition, {"position": [0, 3]}) == "Ouest"


def test_global_routes_keep_the_cardinal_direction_of_the_declared_exit():
    routes = world._visible_routes(set(world.PLACES), "clearing", False, False)
    passage = next(route for route in routes if route["id"] == "passage_clearing_1")
    assert passage["direction"] == "Nord"
    assert passage["from_point"] == "clearing"
    assert passage["to_point"] == "cave_1"


def test_invalid_gate_geometry_has_no_cardinal_direction():
    assert world.gate_direction({"width": 0, "height": 8}, {"position": [0, 0]}) is None
    assert world.gate_direction({"width": 10, "height": 8}, {"position": [0]}) is None
