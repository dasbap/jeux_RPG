import math

import pytest
from test_free_movement import arena, step  # noqa: F401
from test_tactics import act

from jeuxRPG.multiplayer import carrying, tactics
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
