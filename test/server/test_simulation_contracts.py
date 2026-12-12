import math

import pytest

from jeuxRPG.multiplayer.simulation_contracts import (
    Command,
    Event,
    SimulationState,
    TickContext,
)


def test_simulation_state_keeps_versionable_session_progression_metadata():
    state = SimulationState(
        session_id="session-1",
        revision=4,
        tick=12,
        game_time=36.5,
        data={"party": {"position": [2, 3]}},
    )

    assert state.session_id == "session-1"
    assert state.revision == 4
    assert state.tick == 12
    assert state.game_time == 36.5
    assert state.data["party"]["position"] == [2, 3]


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"session_id": ""}, "Identifiant"),
        ({"revision": -1}, "Révision"),
        ({"revision": True}, "Révision"),
        ({"tick": -1}, "Tick"),
        ({"game_time": math.nan}, "Horloge"),
        ({"game_time": math.inf}, "Horloge"),
        ({"data": []}, "Données"),
    ],
)
def test_simulation_state_rejects_invalid_metadata(values, message):
    arguments = {
        "session_id": "session-1",
        "revision": 0,
        "tick": 0,
        "game_time": 0.0,
        "data": {},
    }
    arguments.update(values)

    with pytest.raises(ValueError, match=message):
        SimulationState(**arguments)


def test_command_and_event_are_transport_independent_records():
    command = Command("cmd-1", "player-1", "move", {"x": 3, "y": 8})
    event = Event("event-1", "session-1", 7, 12, "player_moved", {"x": 3, "y": 8})

    assert command.parameters == {"x": 3, "y": 8}
    assert event.sequence == 7
    assert event.tick == 12


def test_command_rejects_missing_identity_or_non_mapping_parameters():
    with pytest.raises(ValueError, match="Identité"):
        Command("", "player-1", "move", {})

    with pytest.raises(ValueError, match="Paramètres"):
        Command("cmd-1", "player-1", "move", [])


def test_event_rejects_invalid_sequence_and_payload():
    with pytest.raises(ValueError, match="Séquence"):
        Event("event-1", "session-1", -1, 0, "changed", {})

    with pytest.raises(ValueError, match="Charge utile"):
        Event("event-1", "session-1", 0, 0, "changed", [])


def test_tick_context_requires_a_finite_clock_and_callable_random_source():
    context = TickContext(3, 10.0, 0.2, lambda: 0.5)

    assert context.random_source() == 0.5

    with pytest.raises(ValueError, match="Horloge"):
        TickContext(3, math.nan, 0.2, lambda: 0.5)

    with pytest.raises(ValueError, match="Delta"):
        TickContext(3, 10.0, math.inf, lambda: 0.5)

    with pytest.raises(ValueError, match="Source aléatoire"):
        TickContext(3, 10.0, 0.2, None)
