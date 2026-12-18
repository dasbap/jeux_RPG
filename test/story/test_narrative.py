import json
from copy import copy, deepcopy

import pytest

from jeuxRPG.multiplayer import (
    content,
    fields,
    forge,
    map_building,
    narrative,
    tactics,
    tutorial,
    world,
)
from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.service import GameError


@pytest.fixture
def story(monkeypatch, story_base, story_world):
    project = copy(story_base)
    project.restore(story_base.snapshot)
    monkeypatch.setattr(content, "DATA", deepcopy(project.content))
    monkeypatch.setattr(fields, "MAPS", deepcopy(project.maps))
    monkeypatch.setattr(map_building, "MOBS", project.mobs)
    monkeypatch.setattr(forge, "GAMEPLAY", content.DATA["gameplay"])
    monkeypatch.setattr(forge, "RECIPES", content.DATA["gameplay"]["recipes"])
    monkeypatch.setattr(forge, "RULES", content.DATA["gameplay"]["rules"]["forge"])
    monkeypatch.setattr(world, "WORLD_MAP_DATA", fields.MAPS)
    for definition in fields.MAPS.values():
        monkeypatch.setitem(tactics.PRESETS, definition["id"], definition)
    for name, value in zip(
        (
            "PLACES",
            "VILLAGE_STREETS",
            "ROUTES",
            "LEVELS",
            "POINT_MAPS",
            "ZONE_ENTRIES",
            "EDGES",
        ),
        story_world,
        strict=True,
    ):
        monkeypatch.setattr(world, name, value)
    return project
undefined