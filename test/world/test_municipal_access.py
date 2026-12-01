from copy import deepcopy

import pytest
from test_living_world_service import Clock, party_of, prepare

from jeuxRPG.multiplayer import fields, tactics
from jeuxRPG.multiplayer.local_state import PresenceRegistry
from jeuxRPG.multiplayer.service import GameService


@pytest.fixture
def game(tmp_path):
    service = GameService(
        tmp_path / "municipal.sqlite3",
        clock=Clock(),
        presence_registry=PresenceRegistry(),
        living_world=True,
        log_directory="-",
    )
    yield service
    service.close()


@pytest.fixture
def counters(game, monkeypatch):
    player, session, town = prepare(game)
    maps = deepcopy(fields.MAPS)
    definition = maps[town]
    positions = []
    for y in range(2, definition["height"] - 2):
        for x in range(2, definition["width"] - 2):
            point = [x, y]
            if tactics.walkable(definition, point) and all(
                tactics.distance(point, p) > 4 for p in positions
            ):
                positions.append(point)
                if len(positions) == 2:
                    break
        if len(positions) == 2:
            break
    definition["sites"].extend(
        {
            "id": kind + "_test",
            "name": kind,
            "position": position,
            "municipal_service": kind,
        }
        for kind, position in zip(
            ("administration", "warehouse"), positions, strict=True
        )
    )
    monkeypatch.setattr(fields, "MAPS", maps)
    return player, session, town, positions


def view_at(game, counters, position=None):
    player, session, town, _ = counters
    party = party_of(game, session)
    if position is not None:
        fields.enter(party, town, position, 0)
    return game._living_view(player["player"], party, 0)


def test_no_municipal_or_reserve_data_is_sent_from_the_street(game, counters):
    view = view_at(game, counters)
    assert view["towns"] == []
    assert view.get("administration") is None
    assert view.get("warehouse") is None
    assert view["events"] == []


def test_administration_can_only_consult_the_local_town_without_reserves(
    game, counters
):
    view = view_at(game, counters, counters[3][0])
    assert view["administration"]["id"] == counters[2]
    assert not {"food", "wood", "stone", "gold", "goods"}.intersection(
        view["administration"]
    )
    assert view.get("warehouse") is None
    assert view["towns"] == []


def test_only_the_nearby_warehouse_reports_local_reserves(game, counters):
    view = view_at(game, counters, counters[3][1])
    assert view["warehouse"]["id"] == counters[2]
    assert {"food", "wood", "stone"} <= view["warehouse"].keys()
    assert view.get("administration") is None
    assert view["towns"] == []


def test_municipal_counters_reuse_accessible_buildings_and_are_repeatable():
    from jeuxRPG.multiplayer.controller_project import Project
    from scripts.author_municipal_services import place

    project = Project("projects/authored")
    terrain = {
        key: {
            field: deepcopy(data.get(field))
            for field in ("blocked", "cover", "water", "paths", "exits", "decorations")
        }
        for key, data in project.maps.items()
    }
    place(project)
    assert place(project) == []
    project.validate()
    for key, data in project.maps.items():
        assert terrain[key] == {field: data.get(field) for field in terrain[key]}
        if (
            data.get("biome") in ("village", "town", "city")
            and data.get("settlement", key) == key
        ):
            services = {site.get("municipal_service") for site in data["sites"]}
            assert {"administration", "warehouse"} <= services
