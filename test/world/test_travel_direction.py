"""Travel follows Builder point IDs while world-map labels use logical zone IDs."""

import json

import pytest
from test_narrative import story  # noqa: F401

from jeuxRPG.multiplayer import cartography, fields, tutorial, world
from jeuxRPG.multiplayer.service import GameError
from jeuxRPG.multiplayer.state_bundles import encode
from scripts.author_directions import route as physical_route


def shortest_terrain_path(origin, goal):
    """Plus court chemin de points entre deux zones, recalculé depuis la carte et les
    routes courantes : le test ne change qu'en cas de modification de la carte."""
    path = world.path(origin, goal, set(world.PLACES))
    assert path, f"Aucun chemin de terrain entre {origin} et {goal}."
    return path


def traversed_routes(origin, path):
    nodes = [origin, *path]
    return [
        next(
            route
            for route in world.ROUTES
            if {route["from"], route["to"]} == {source, target}
        )
        for source, target in zip(nodes, nodes[1:], strict=False)
        # Les liaisons internes à une zone n'ont pas de définition de route.
        if any({r["from"], r["to"]} == {source, target} for r in world.ROUTES)
    ]


@pytest.mark.parametrize(
    ("origin", "goal"), [("rosee", "lisiere"), ("lisiere", "rosee")]
)
@pytest.mark.usefixtures("story")
def test_instant_builder_trip_reaches_requested_endpoint_with_preserved_display_mapping(
    origin, goal
):
    party = tutorial.new_party([{"id": "p", "name": "Trajet", "class_name": "Knight"}])
    party.update(
        position=origin,
        step="village",
        battle=None,
        mobs=[],
        mob=None,
        journey=[],
        transit=None,
        field_mode=False,
    )
    path = shortest_terrain_path(origin, goal)
    routes = traversed_routes(origin, path)
    assert routes, "Le chemin doit emprunter au moins une route définie."
    learned = dict.fromkeys(
        [
            *physical_route(world.WORLD_MAP_DATA, origin, goal),
            *(
                map_id
                for point in (origin, *path)
                if (map_id := world.map_for_point(point)) in fields.MAPS
            ),
        ]
    )
    cartography.learn(party, "p", list(learned), "test:directions")
    tutorial.execute(party, "p", "move", {"destination": goal}, 0, GameError, lambda: 1)
    first = tutorial.view(party, "p", 0)
    view_routes = {route["id"]: route for route in first["world"]["routes"]}
    for definition in routes:
        route = view_routes[definition["id"]]
        assert route["from"] == world.zone_of(definition["from"])
        assert route["to"] == world.zone_of(definition["to"])
        assert route["from_point"] == definition["from"]
        assert route["to_point"] == definition["to"]
        assert route["kind"] == "passage" and route["duration_game_seconds"] == 0
    assert not first["moving"] and first["transit"] is None
    assert party["position"] == goal
    assert not party["journey"] and party["transit"] is None


@pytest.mark.parametrize("origin,goal", [("rosee", "lisiere"), ("lisiere", "rosee")])
def test_websocket_deltas_preserve_progress_and_labels_during_a_legacy_timed_trip(
    origin, goal
):
    party = tutorial.new_party([{"id": "p", "name": "Trajet", "class_name": "Knight"}])
    party.update(
        position=origin,
        step="village",
        battle=None,
        mobs=[],
        mob=None,
        journey=[],
        transit=None,
        field_mode=False,
    )
    tutorial.execute(party, "p", "move", {"destination": goal}, 0, GameError, lambda: 1)
    initial_view = tutorial.view(party, "p", 0)
    assert initial_view["moving"] and initial_view["transit"]["source"] == origin
    initial = encode({"session": {"id": "trip", "tutorial": initial_view}})
    for name in (
        "travel_progress",
        "travel_source_name",
        "travel_destination_name",
        "travel_goal_name",
    ):
        assert initial["bundles"][f"session/tutorial/{name}"] == initial_view[name]
    midpoint = party["transit"]["ready_at"] / 2
    tutorial.advance(party, midpoint, lambda: 1)
    moving_view = tutorial.view(party, "p", midpoint)
    delta = encode(
        {"session": {"id": "trip", "tutorial": moving_view}},
        json.dumps(initial["hashes"]),
    )
    cache = {**initial["bundles"], **delta["bundles"]}
    assert cache["session/tutorial/travel_progress"] > initial_view["travel_progress"]
    assert (
        cache["session/tutorial/travel_remaining_real_seconds"]
        < initial_view["travel_remaining_real_seconds"]
    )
    assert (
        cache["session/tutorial/travel_goal_name"] == initial_view["travel_goal_name"]
    )
    assert moving_view["moving"]
