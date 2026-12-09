from copy import deepcopy

from jeuxRPG.multiplayer import tactics, world
from jeuxRPG.multiplayer.living_world_catalog import build_catalog, fingerprint


def test_world_map_catalogue_is_reproducible_for_a_fixed_seed():
    first = build_catalog(seed="town-seed-regression")
    second = build_catalog(seed="town-seed-regression")

    assert first == second
    assert fingerprint(first) == fingerprint(second)


def test_world_map_catalogue_projects_only_authored_towns():
    catalog = build_catalog(seed="town-seed-regression")

    expected = {
        key
        for key, definition in catalog["maps"].items()
        if definition["town"]
    }

    assert set(catalog["towns"]) == expected
    for key, town in catalog["towns"].items():
        definition = catalog["maps"][key]
        assert town == {
            "id": key,
            "name": definition["name"],
            "zone": definition["zone"],
        }


def test_world_map_routes_are_walkable_and_do_not_start_on_exit_tiles():
    catalog = build_catalog(seed="town-seed-regression")

    for key, definition in catalog["maps"].items():
        source = world.WORLD_MAP_DATA[key]
        route = definition["route"]
        assert route
        assert all(tactics.walkable(source, point) for point in route)
        exits = [gate["position"] for gate in source.get("exits", [])]
        assert route[0] not in exits


def test_world_map_seed_identity_is_persisted_without_mutating_authored_data():
    authored = deepcopy(world.WORLD_MAP_DATA)

    first = build_catalog(seed="world-alpha")
    second = build_catalog(seed="world-beta")

    assert first["seed"] == "world-alpha"
    assert second["seed"] == "world-beta"
    assert first["maps"] == second["maps"]
    assert authored == world.WORLD_MAP_DATA
