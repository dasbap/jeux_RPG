import json
from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import (
    content,
    day_night,
    progression,
    tactics,
    tutorial,
)
from jeuxRPG.multiplayer.service import GameError


@pytest.fixture
def scene(monkeypatch):
    monkeypatch.setitem(content.DATA["world"], "day_cycle_real_seconds", 1200)
    monkeypatch.setitem(content.DATA["world"], "night_vision_factor", 0.42)
    data = tutorial.new_party([{"id": "p", "name": "Veilleur", "class_name": "Knight"}])
    tutorial.migrate(data, 0)
    draws = iter([0, 1, 0.5])
    tutorial.spawn(data, 0, lambda: next(draws), [], origin="explore")
    preset = deepcopy(tactics.PRESETS[data["battle"]["preset"]])
    preset.update(width=30, height=24, cover=[], biome="forest")
    monkeypatch.setitem(tactics.PRESETS, data["battle"]["preset"], preset)
    data["battle"]["players"]["p"]["position"] = [5, 10]
    data["mobs"][0]["position"] = [13, 10]
    return data, preset


def test_cycle_is_smooth_periodic_and_survives_serialization(scene):
    data, _ = scene
    day_night.sync(data, 0)
    assert data["environment"]["phase"] == "day"
    assert data["environment"]["hour"] == 12
    day_night.sync(data, 600 * progression.RATIO)
    assert data["environment"]["phase"] == "night"
    assert day_night.radius(data, 12) == 5
    restored = json.loads(json.dumps(data))
    day_night.sync(restored, 1200 * progression.RATIO)
    assert restored["environment"]["hour"] == 12
    day_night.sync(data, 350 * progression.RATIO)
    assert 0 < data["environment"]["daylight"] < 1


def test_unseen_enemy_cannot_be_targeted_even_with_long_attack_range(scene):
    data, _ = scene
    enemy = data["mobs"][0]
    day_night.sync(data, 0)
    assert tactics.visible(data, "p", enemy)
    assert tactics.allowed(data, "p", enemy["combat_id"], 20)
    day_night.sync(data, 600 * progression.RATIO)
    assert not tactics.visible(data, "p", enemy)
    assert not tactics.allowed(data, "p", enemy["combat_id"], 20)
    enemy["position"] = [9, 10]
    assert tactics.visible(data, "p", enemy)


@pytest.mark.parametrize(
    "action,params", [("strike", {}), ("skill", {"skill_name": "Sword Slash"})]
)
def test_forged_hidden_target_does_not_spend_energy_or_start_cooldown(
    scene, monkeypatch, action, params
):
    data, _ = scene
    monkeypatch.setattr(progression, "attack_range", lambda *args: 20)
    before = deepcopy(data["characters"]["p"])
    ready = deepcopy(data["skill_ready"])
    with pytest.raises(GameError) as failure:
        tutorial.execute(
            data,
            "p",
            action,
            {**params, "target": data["mobs"][0]["combat_id"]},
            600 * progression.RATIO,
            GameError,
            lambda: 0.5,
        )
    assert failure.value.code == "out_of_range"
    assert data["characters"]["p"]["energies"] == before["energies"]
    assert data["skill_ready"] == ready


def test_walls_and_group_vision_remain_consistent_at_night(scene):
    data, preset = scene
    enemy = data["mobs"][0]
    enemy["position"] = [9, 10]
    day_night.sync(data, 600 * progression.RATIO)
    preset["cover"] = [[7, 10]]
    assert not tactics.visible(data, "p", enemy)
    data["characters"]["q"] = deepcopy(data["characters"]["p"])
    data["battle"]["players"]["q"] = {"position": [12, 10]}
    assert tactics.visible(data, "p", enemy)


def test_public_view_hides_targets_at_night_and_keeps_caves_dark(scene):
    data, preset = scene
    day = tutorial.view(data, "p", 0)
    night = tutorial.view(data, "p", 600 * progression.RATIO)
    assert len(day["mobs"]) == 1 and not night["mobs"]
    assert night["battle"]["environment"]["vision_radius"] == 5
    assert len(night["battle"]["visible_cells"]) < len(day["battle"]["visible_cells"])
    preset["biome"] = "cave"
    assert day_night.radius(data, 12, preset) == 6


@pytest.mark.parametrize(
    "key,value",
    [
        ("day_cycle_real_seconds", -1),
        ("day_cycle_real_seconds", 10),
        ("day_cycle_real_seconds", True),
        ("night_vision_factor", 0),
        ("night_vision_factor", 2),
    ],
)
def test_invalid_builder_settings_are_rejected(key, value):
    data = deepcopy(content.DATA)
    data["world"][key] = value
    with pytest.raises(ValueError):
        content.validate_content(data)


def test_legacy_catalogues_keep_their_original_visibility(monkeypatch):
    for key in ("day_cycle_real_seconds", "night_vision_factor"):
        monkeypatch.delitem(content.DATA["world"], key, raising=False)
    data = {}
    day_night.sync(data, 600 * progression.RATIO)
    assert not data["environment"]["enabled"]
    assert day_night.radius(data, 12) == 12
