import json
from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import tutorial
from jeuxRPG.multiplayer.simulation_contracts import SimulationState, TickContext
from jeuxRPG.multiplayer.simulation_engine import SimulationEngine
from jeuxRPG.multiplayer.simulation_rng import SimulationRNG


def battle_party():
    party = tutorial.new_party(
        [{"id": "player-1", "name": "Test", "class_name": "Knight"}]
    )
    tutorial.migrate(party, 0)
    tutorial.spawn(party, 0, lambda: 0.0, [], origin="explore")
    return party


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def test_extracted_engine_matches_the_legacy_tick_and_random_stream():
    legacy_party = battle_party()
    extracted_party = deepcopy(legacy_party)
    legacy_rng = SimulationRNG.from_state(None, "parity-session")
    extracted_rng = SimulationRNG.from_state(None, "parity-session")

    legacy_messages = tutorial.advance(legacy_party, 0.6, legacy_rng)
    state = SimulationState(
        session_id="parity-session",
        revision=0,
        tick=0,
        game_time=0.0,
        data={"party": extracted_party},
    )
    transition = SimulationEngine().advance(
        state,
        TickContext(
            tick=1,
            game_time=0.6,
            delta=0.6,
            random_source=extracted_rng,
        ),
    )

    assert canonical(transition.state.data["party"]) == canonical(legacy_party)
    assert transition.messages == tuple(legacy_messages)
    assert extracted_rng.export_state() == legacy_rng.export_state()
    assert transition.state.revision == state.revision
    assert transition.state.tick == 1
    assert transition.state.game_time == 0.6


def test_extracted_engine_rejects_non_monotonic_ticks_and_time():
    state = SimulationState("parity-session", 4, 4, 10.0, {"party": battle_party()})
    engine = SimulationEngine()

    with pytest.raises(ValueError, match="tick"):
        engine.advance(state, TickContext(4, 10.0, 0.0, lambda: 0.5))

    with pytest.raises(ValueError, match="horloge"):
        engine.advance(state, TickContext(5, 9.0, 0.0, lambda: 0.5))


def test_extracted_engine_rejects_a_missing_party():
    state = SimulationState("parity-session", 0, 0, 0.0, {})

    with pytest.raises(ValueError, match="groupe"):
        SimulationEngine().advance(
            state,
            TickContext(1, 0.1, 0.1, lambda: 0.5),
        )


class DeterministicRules:
    def execute(self, party, player_id, action, params, now, error, random):
        party["counter"] = party.get("counter", 0) + 1
        party["last_command"] = [player_id, action, params, now, random()]
        return ["command applied"], False

    def advance(self, party, now, random):
        party["counter"] = party.get("counter", 0) + 1
        party["last_tick"] = [now, random()]
        return ["tick applied"]


def test_engine_injects_rules_and_keeps_input_state_isolated(monkeypatch):
    original = {"party": {"counter": 0}, "metadata": {"owner": "host"}}
    state = SimulationState("isolated-session", 2, 2, 4.0, original)
    engine = SimulationEngine(DeterministicRules())

    def forbidden_deepcopy(*args, **kwargs):
        raise AssertionError("SimulationEngine ne doit pas appeler deepcopy.")

    monkeypatch.setattr(
        "jeuxRPG.multiplayer.simulation_engine.deepcopy",
        forbidden_deepcopy,
        raising=False,
    )

    transition = engine.advance(
        state,
        TickContext(3, 5.0, 1.0, lambda: 0.25),
    )

    assert original == {"party": {"counter": 0}, "metadata": {"owner": "host"}}
    assert transition.state.data["party"]["counter"] == 1
    assert transition.state.data["metadata"] == {"owner": "host"}
    assert transition.state.data["metadata"] is not original["metadata"]
    transition.state.data["metadata"]["owner"] = "client"
    assert original["metadata"]["owner"] == "host"
    assert transition.messages == ("tick applied",)


def test_engine_command_uses_injected_rules_and_rejects_mismatched_tick():
    from jeuxRPG.multiplayer.simulation_contracts import Command

    original = {"party": {"counter": 0}}
    state = SimulationState("command-session", 2, 2, 4.0, original)
    engine = SimulationEngine(DeterministicRules())

    transition = engine.execute_command(
        state,
        Command("cmd-1", "player-1", "interact", {"target": "npc"}),
        TickContext(2, 4.0, 0.0, lambda: 0.5),
        ValueError,
    )

    assert original["party"]["counter"] == 0
    assert transition.state.data["party"]["counter"] == 1
    assert transition.messages == ("command applied",)

    with pytest.raises(ValueError, match="tick de commande"):
        engine.execute_command(
            state,
            Command("cmd-2", "player-1", "interact", {}),
            TickContext(3, 4.0, 0.0, lambda: 0.5),
            ValueError,
        )


def test_extracted_engine_replays_a_complete_tick_sequence():
    first = SimulationState(
        "sequence-session",
        0,
        0,
        0.0,
        {"party": battle_party()},
    )
    second = SimulationState(
        "sequence-session",
        0,
        0,
        0.0,
        {"party": battle_party()},
    )
    first_rng = SimulationRNG.from_state(None, "sequence-session")
    second_rng = SimulationRNG.from_state(None, "sequence-session")
    first_engine = SimulationEngine()
    second_engine = SimulationEngine()

    for tick in range(1, 13):
        first_transition = first_engine.advance(
            first,
            TickContext(tick, tick * 0.6, 0.6, first_rng),
        )
        second_transition = second_engine.advance(
            second,
            TickContext(tick, tick * 0.6, 0.6, second_rng),
        )

        assert canonical(first_transition.state.data) == canonical(
            second_transition.state.data
        )
        assert first_transition.messages == second_transition.messages
        assert first_rng.export_state() == second_rng.export_state()
        first = first_transition.state
        second = second_transition.state

    assert first.tick == second.tick == 12
    assert first.game_time == second.game_time
    assert first.game_time == pytest.approx(7.2)
