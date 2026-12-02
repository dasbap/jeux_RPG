import math

import pytest
from test_free_movement import arena, step  # noqa: F401
from test_tactics import act

from jeuxRPG.multiplayer import carrying, fatigue, tactics
from jeuxRPG.multiplayer.service import GameError


def test_server_continuous_motion_obeys_bag_speed(arena, monkeypatch):  # noqa: F811
    data, unit, _ = arena
    monkeypatch.setattr(carrying, "speed_factor", lambda *args: 0.5)
    act(data, "move_axis", x=1, y=0)
    step(data, 0.3)
    assert math.dist([4, 4], unit["position"]) == pytest.approx(
        0.3 / tactics.MOVE_TIME * 0.5
    )
    position = unit["position"][:]
    monkeypatch.setattr(carrying, "speed_factor", lambda *args: 0)
    step(data, 0.5)
    assert unit["position"] == position
    with pytest.raises(GameError) as error:
        act(data, "move_axis", now=0.6, x=1, y=0)
    assert error.value.code == "overloaded"


def test_weight_change_does_not_retain_fast_position_credit(arena, monkeypatch):  # noqa: F811
    data, unit, _ = arena
    act(data, "move_axis", x=1, y=0)
    unit["position_budget"] = 50
    monkeypatch.setattr(carrying, "speed_factor", lambda *args: 0.4)
    carrying.sync(data, 0.2)
    assert unit["position_budget"] == 0
    with pytest.raises(GameError):
        act(data, "stop_move", now=0.21, position=[8, 4], position_seq=1)


@pytest.mark.parametrize("pace", ["walk", "run"])
@pytest.mark.parametrize("load", [0.0, 0.5, 1.0])
def test_click_route_combines_fatigue_and_load_without_extra_effort(
    arena,  # noqa: F811
    monkeypatch,
    pace,
    load,
):
    data, unit, _ = arena
    rules = dict(fatigue.DEFAULT_RULES, enabled=True)
    monkeypatch.setattr(fatigue, "settings", lambda: rules)
    monkeypatch.setattr(carrying, "speed_factor", lambda *args: load)
    record = fatigue.state(data, "p0", 0, rules)
    record["current"] = record["max"] / 2
    record["pace"] = pace
    fatigue.sync_unit(data, "p0")
    carrying.sync(data, 0)
    before = record["current"]
    if load == 0:
        with pytest.raises(GameError) as failure:
            act(data, "walk", x=6, y=4, path=[[5, 4], [6, 4]])
        assert failure.value.code == "overloaded"
        assert unit["position"] == [4, 4]
        assert record["current"] == before
        return
    speed = fatigue.speed_factor(data, "p0") * load
    act(data, "walk", x=6, y=4, path=[[5, 4], [6, 4]])
    step(data, 0.3)
    distance = math.dist([4, 4], unit["position"])
    assert distance == pytest.approx(0.3 / tactics.MOVE_TIME * speed)
    multiplier = rules["stamina_run_multiplier"] if pace == "run" else 1
    assert record["current"] == pytest.approx(
        before - distance * rules["stamina_walk_cost"] * multiplier
    )
