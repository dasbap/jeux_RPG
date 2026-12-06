import json
import random

from jeuxRPG.multiplayer import tutorial


def battle_party():
    party = tutorial.new_party([{"id": "p", "name": "Test", "class_name": "Knight"}])
    tutorial.migrate(party, 0)
    tutorial.spawn(party, 0, lambda: 0.0, [], origin="explore")
    return party


def advance(party, source, instants):
    for instant in instants:
        tutorial.advance(party, instant, source.random)


def canonical(party):
    return json.dumps(party, sort_keys=True, separators=(",", ":"), allow_nan=False)


def test_same_initial_state_commands_and_rng_produce_same_simulation_state():
    first = battle_party()
    second = battle_party()
    first_rng = random.Random(741)
    second_rng = random.Random(741)

    advance(first, first_rng, (0.6, 1.2, 1.8, 2.4, 3.0, 3.6))
    advance(second, second_rng, (0.6, 1.2, 1.8, 2.4, 3.0, 3.6))

    assert canonical(first) == canonical(second)
    assert first_rng.getstate() == second_rng.getstate()


def test_rng_state_and_json_snapshot_restore_the_same_tick_replay():
    uninterrupted = battle_party()
    resumed = battle_party()
    uninterrupted_rng = random.Random(9127)
    resumed_rng = random.Random(9127)
    first_ticks = (0.6, 1.2, 1.8)
    second_ticks = (2.4, 3.0, 3.6, 4.2, 4.8)

    advance(uninterrupted, uninterrupted_rng, first_ticks)
    advance(resumed, resumed_rng, first_ticks)

    snapshot = json.loads(canonical(resumed))
    restored_rng = random.Random()
    restored_rng.setstate(resumed_rng.getstate())

    advance(uninterrupted, uninterrupted_rng, second_ticks)
    advance(snapshot, restored_rng, second_ticks)

    assert canonical(snapshot) == canonical(uninterrupted)
    assert restored_rng.getstate() == uninterrupted_rng.getstate()

from jeuxRPG.multiplayer.simulation_rng import SimulationRNG
from jeuxRPG.multiplayer.simulation_snapshot import decode_snapshot, encode_snapshot


def test_production_rng_state_restores_the_exact_future_stream():
    uninterrupted = SimulationRNG.from_state(None, "session-42")
    for _ in range(7):
        uninterrupted()
    restored = SimulationRNG.from_state(uninterrupted.export_state(), "session-42")

    assert [uninterrupted() for _ in range(20)] == [restored() for _ in range(20)]
    assert uninterrupted.export_state() == restored.export_state()


def test_production_rng_is_stable_for_the_same_session_seed():
    first = SimulationRNG.from_state(None, "session-42")
    second = SimulationRNG.from_state(None, "session-42")

    assert [first() for _ in range(30)] == [second() for _ in range(30)]


def test_versioned_snapshot_round_trips_private_backend_state():
    state = {
        "characters": {"p1": {"level": 4}},
        "npc_notes": {"p1": {"news": ["public-report"]}},
        "bank_permissions": {"p1": {"token": "backend-secret"}},
        "_simulation_rng": SimulationRNG.from_state(None, "session-42").export_state(),
    }
    encoded = encode_snapshot("session-42", 18, 1234.5, state)
    restored = decode_snapshot(encoded, expected_session_id="session-42")

    assert restored["format"] == "jeux-rpg-simulation"
    assert restored["version"] == 1
    assert restored["scope"] == "backend_only"
    assert restored["revision"] == 18
    assert restored["game_time"] == 1234.5
    assert restored["state"] == state


def test_versioned_snapshot_rejects_unknown_versions_and_other_sessions():
    encoded = encode_snapshot("session-42", 1, 0, {"characters": {}})
    unsupported = json.loads(encoded)
    unsupported["version"] = 2

    try:
        decode_snapshot(unsupported)
    except ValueError as error:
        assert "version" in str(error)
    else:
        raise AssertionError("Une version inconnue doit être refusée")

    try:
        decode_snapshot(encoded, expected_session_id="session-99")
    except ValueError as error:
        assert "autre session" in str(error)
    else:
        raise AssertionError("Un snapshot d'une autre session doit être refusé")


def test_runtime_store_exposes_a_versioned_backend_simulation_snapshot(tmp_path):
    from jeuxRPG.multiplayer.realtime_store import RuntimeStore

    clock = type("Clock", (), {"ratio": 3, "now": lambda self: 0})()
    store = RuntimeStore({}, clock=clock)
    try:
        player = store.service.register("Snapshot test", "Knight")
        response = store.service.command(
            player["token"], "phase0-test-01", "tutorial", field_mode=True
        )
        session_id = response["session"]["id"]
        store.service.tick(session_id, prepare_views=False)
        snapshot = decode_snapshot(
            store.simulation_snapshot(session_id),
            expected_session_id=session_id,
        )

        assert snapshot["version"] == 1
        assert snapshot["state"]["_simulation_rng"]["algorithm"] == "splitmix64"
        assert snapshot["state"]["_simulation_rng"]["version"] == 1
    finally:
        store.close()
