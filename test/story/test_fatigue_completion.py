import json
from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import fatigue

TIME = {
    "resource_interval_real": 1,
    "energy_regen_max": 1.5,
    "energy_regen_min": 0.2,
    "energy_regen_fraction": 0.1,
    "energy_regen_divisor": 10,
}


class Refusal(Exception):
    def __init__(self, code, message, status=409):
        super().__init__(message)
        self.code = code


@pytest.fixture
def rules(monkeypatch):
    values = dict(fatigue.DEFAULT_RULES, enabled=True)
    monkeypatch.setattr(fatigue, "settings", lambda: values)
    return values


@pytest.fixture
def party(rules):
    data = {
        "characters": {
            "p": {
                "stats": {
                    "hp": {"max": 100, "current": 80},
                    "endurance": {"max": 10, "current": 10},
                },
                "energies": [],
            }
        },
        "battle": None,
        "mobs": [],
        "ready": {"p": 0},
    }
    fatigue.tick(data, 0, 3, TIME, force=True)
    return data


def test_running_cost_and_speed_and_automatic_fallback(party):
    record = party["fatigue"]["p"]
    record["pace"] = "run"
    assert fatigue.speed_factor(party, "p") == pytest.approx(1.5)
    fatigue.walk(party, "p", 20, 0)
    assert record["current"] == pytest.approx(97)
    record["current"] = 0.1
    fatigue.walk(party, "p", 1, 0)
    assert record["current"] == 0
    assert record["pace"] == "walk"
    assert fatigue.speed_factor(party, "p") == pytest.approx(1 / 3)


def test_running_does_not_increase_stealth_speed_or_cost(party):
    record = party["fatigue"]["p"]
    record["pace"] = "run"
    party["battle"] = {"players": {"p": {"hidden": True}}}
    assert fatigue.speed_factor(party, "p") == 1
    fatigue.walk(party, "p", 20, 0)
    assert record["current"] == pytest.approx(99)


def test_travel_cost_is_based_on_distance_equivalent_not_poll_count(party):
    party["transit"] = {"started_at": 0, "ready_at": 180, "fatigue_travel_factor": 1.5}
    frequent = deepcopy(party)
    for now in range(3, 181, 3):
        fatigue.tick(frequent, now, 3, TIME, force=True)
    fatigue.tick(party, 180, 3, TIME, force=True)
    assert party["fatigue"]["p"]["current"] == pytest.approx(95)
    assert frequent["fatigue"]["p"]["current"] == pytest.approx(95)
    restored = json.loads(json.dumps(party))
    fatigue.tick(restored, 180, 3, TIME, force=True)
    assert restored["fatigue"]["p"]["current"] == pytest.approx(95)


@pytest.mark.parametrize(
    "extra", [{"mode": "coach"}, {"waiting": True}, {"paused_at": 0}]
)
def test_passive_or_interrupted_travel_has_no_effort(party, extra):
    party["transit"] = {"started_at": 0, "ready_at": 180, **extra}
    party["fatigue"]["p"]["current"] = 20
    fatigue.tick(party, 180, 3, TIME, force=True)
    assert party["fatigue"]["p"]["current"] == pytest.approx(21)


def test_only_elapsed_part_of_a_segment_is_charged(party):
    party["transit"] = {"started_at": 0, "ready_at": 30}
    fatigue.tick(party, 60, 3, TIME, force=True)
    assert party["fatigue"]["p"]["current"] == pytest.approx(100 - 1.25 + 1 / 6)


def test_group_walks_at_speed_of_slowest_living_member(party):
    party["characters"]["q"] = deepcopy(party["characters"]["p"])
    fatigue.tick(party, 0, 3, TIME, force=True)
    party["fatigue"]["q"]["current"] = 0
    assert fatigue.travel_factor(party) == 3
    party["characters"]["q"]["stats"]["hp"]["current"] = 0
    assert fatigue.travel_factor(party) == 1


def test_work_cost_and_fatigue_cooldown_are_atomic(party):
    record = party["fatigue"]["p"]
    record["current"] = 50
    before = deepcopy(party)
    effort = fatigue.prepare_work(party, "p", "craft", 10, Refusal)
    assert party == before
    fatigue.finish_work(party, "p", effort, 10, 1.2, 3)
    assert record["current"] == 48
    assert party["ready"]["p"] == pytest.approx(15.4)
    before = deepcopy(party)
    with pytest.raises(Refusal):
        fatigue.prepare_work(party, "p", "craft", 11, Refusal)
    assert party == before
    record["current"] = 1
    before = deepcopy(party)
    with pytest.raises(Refusal) as failure:
        fatigue.prepare_work(party, "p", "harvest", 20, Refusal)
    assert failure.value.code == "stamina_empty"
    assert party == before


def test_resurrection_does_not_accrue_recovery_for_time_spent_dead(party):
    data = party["characters"]["p"]
    record = party["fatigue"]["p"]
    record["current"] = 20
    data["stats"]["hp"]["current"] = 0
    fatigue.tick(party, 3, 3, TIME, force=True)
    data["stats"]["hp"]["current"] = 10
    fatigue.tick(party, 3600, 3, TIME, force=True)
    assert record["current"] == 20
    assert data["stats"]["hp"]["current"] == 10
    assert record["at"] == 3600


def test_pace_changes_preserve_route_and_enforce_one_real_second(party, monkeypatch):
    from jeuxRPG.multiplayer import free_movement, progression, tactics

    unit = {"route": [[5, 4], [6, 4]], "position": [4, 4], "motion_axis": [0, 0]}
    party["battle"] = {"preset": "test_pace", "players": {"p": unit}}
    monkeypatch.setitem(tactics.PRESETS, "test_pace", {})
    monkeypatch.setattr(tactics, "ready", lambda *args, **kwargs: object())
    monkeypatch.setattr(free_movement, "advance_player", lambda *args: None)
    fatigue.set_pace(party, "p", "run", 0, Refusal)
    assert unit["route"] == [[5, 4], [6, 4]]
    assert party["fatigue"]["p"]["pace"] == "run"
    with pytest.raises(Refusal) as failure:
        fatigue.set_pace(party, "p", "walk", progression.RATIO - 0.01, Refusal)
    assert failure.value.code == "pace_cooldown"
    fatigue.set_pace(party, "p", "walk", progression.RATIO, Refusal)
    assert unit["route"] == [[5, 4], [6, 4]]
    assert party["fatigue"]["p"]["pace"] == "walk"
    with pytest.raises(Refusal) as failure:
        fatigue.set_pace(party, "p", "run", progression.RATIO + 0.01, Refusal)
    assert failure.value.code == "pace_cooldown"
