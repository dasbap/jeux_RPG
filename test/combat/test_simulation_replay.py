import json
import random
import sqlite3
from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import tutorial
from jeuxRPG.multiplayer.simulation_rng import SimulationRNG
from jeuxRPG.multiplayer.simulation_snapshot import decode_snapshot, encode_snapshot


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


def test_injected_random_source_keeps_the_nonpersistent_rng_contract(tmp_path):
    from jeuxRPG.multiplayer.service import GameService

    service = GameService(
        tmp_path / "injected-rng.sqlite3",
        random_source=lambda: 0.25,
        log_directory=tmp_path,
    )
    try:
        party = {}
        rng, persistent, initial_state = service._session_random(
            party, "injected-rng-session"
        )

        assert rng() == pytest.approx(0.25)
        assert persistent is False
        assert initial_state is None

        service._save_session_random(party, rng, persistent, initial_state)
        assert "_simulation_rng" not in party
    finally:
        service.close()


def test_game_clock_restore_rebases_the_tick_without_wall_clock_drift():
    from jeuxRPG.multiplayer.clock import GameClock

    monotonic = [100.0]
    clock = GameClock(
        epoch_wall=50.0,
        epoch_game=12.0,
        monotonic=lambda: monotonic[0],
        wall=lambda: 50.0,
    )
    assert clock.now() == 12.0

    clock.restore(42.0)
    assert clock.now() == 42.0

    monotonic[0] += 2.0
    assert clock.now() == 42.0 + 2.0 * GameClock.ratio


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

    with pytest.raises(ValueError, match="version"):
        decode_snapshot(unsupported)

    with pytest.raises(ValueError, match="autre session"):
        decode_snapshot(encoded, expected_session_id="session-99")

    invalid_time = json.loads(encoded)
    invalid_time["game_time"] = -1
    with pytest.raises(ValueError, match="Métadonnées"):
        decode_snapshot(invalid_time)


def test_runtime_store_restores_versioned_simulation_snapshot_and_rng():
    from jeuxRPG.multiplayer.realtime_store import RuntimeStore

    class Clock:
        ratio = 3

        def __init__(self):
            self.value = 0

        def now(self):
            return self.value

    clock = Clock()
    store = RuntimeStore({}, clock=clock)
    restored_store = None
    try:
        player = store.service.register("Snapshot test", "Knight")
        response = store.service.command(
            player["token"], "phase0-test-01", "tutorial", field_mode=True
        )
        session_id = response["session"]["id"]
        store.db.execute(
            "INSERT INTO meta(key,value) VALUES(?,?)",
            ("world_life:phase0-fixture", json.dumps({"revision": 1})),
        )
        clock.value = 0.2
        store.tick()
        party = json.loads(
            store.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
            ).fetchone()["data"]
        )
        rng, persistent, initial_state = store.service._session_random(
            party, session_id
        )
        rng()
        store.service._save_session_random(party, rng, persistent, initial_state)
        store.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        store.capture()
        snapshot_payload = store.simulation_snapshot(session_id)
        initial = decode_snapshot(
            snapshot_payload,
            expected_session_id=session_id,
        )
        store.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps({"corrupt": True}), session_id),
        )
        store.db.commit()
        before_session = tuple(
            store.db.execute(
                "SELECT * FROM sessions WHERE id=?", (session_id,)
            ).fetchone()
        )
        before_tutorial = store.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
        ).fetchone()["data"]
        before_meta = {
            row["key"]: row["value"]
            for row in store.db.execute("SELECT key,value FROM meta")
        }
        store.db.execute(
            """
            CREATE TRIGGER reject_snapshot_restore
            BEFORE UPDATE OF data ON tutorials
            BEGIN
                SELECT RAISE(ABORT, 'forced snapshot restore failure');
            END
            """
        )
        store.db.commit()
        with pytest.raises(
            sqlite3.IntegrityError, match="forced snapshot restore failure"
        ):
            store.restore_simulation_snapshot(snapshot_payload)
        assert (
            tuple(
                store.db.execute(
                    "SELECT * FROM sessions WHERE id=?", (session_id,)
                ).fetchone()
            )
            == before_session
        )
        assert (
            store.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
            ).fetchone()["data"]
            == before_tutorial
        )
        assert {
            row["key"]: row["value"]
            for row in store.db.execute("SELECT key,value FROM meta")
        } == before_meta
        store.db.execute("DROP TRIGGER reject_snapshot_restore")
        store.db.commit()
        store.restore_simulation_snapshot(snapshot_payload)
        assert decode_snapshot(store.simulation_snapshot(session_id)) == initial
        store.db.execute(
            "UPDATE meta SET value=? WHERE key='last_game'",
            (str(initial["game_time"] + 1),),
        )
        with pytest.raises(ValueError, match="horloge de simulation"):
            store.restore_simulation_snapshot(snapshot_payload)
        store.db.execute(
            "UPDATE meta SET value=? WHERE key='last_game'",
            (str(initial["game_time"]),),
        )
        store.db.execute(
            "UPDATE meta SET value=? WHERE key=?",
            (json.dumps({"revision": 2}), "world_life:phase0-fixture"),
        )
        with pytest.raises(ValueError, match="monde persistant"):
            store.restore_simulation_snapshot(snapshot_payload)
        store.db.execute(
            "UPDATE meta SET value=? WHERE key=?",
            (json.dumps({"revision": 1}), "world_life:phase0-fixture"),
        )

        restored_store = RuntimeStore({}, durable=store.durable, clock=Clock())
        restored = decode_snapshot(
            restored_store.simulation_snapshot(session_id),
            expected_session_id=session_id,
        )
        assert restored == initial
        assert restored_store.service._now(persist=False) == initial["game_time"]
        assert (
            restored["state"]["party"]["_simulation_rng"]["algorithm"] == "splitmix64"
        )
        assert restored["state"]["session"]["id"] == session_id
        assert restored["state"]["world_life"] == [
            {"key": "world_life:phase0-fixture", "value": '{"revision": 1}'}
        ]
        invalid_rng_state = deepcopy(initial["state"])
        invalid_rng_state["party"]["_simulation_rng"]["version"] = 99
        invalid_rng = encode_snapshot(
            session_id,
            initial["revision"],
            initial["game_time"],
            invalid_rng_state,
        )
        with pytest.raises(ValueError, match="Version ou état RNG"):
            store.restore_simulation_snapshot(invalid_rng)

        invalid_sequence_state = deepcopy(initial["state"])
        invalid_sequence_state["party"]["spawn_sequence"] = -1
        invalid_sequence = encode_snapshot(
            session_id,
            initial["revision"],
            initial["game_time"],
            invalid_sequence_state,
        )
        with pytest.raises(ValueError, match="Compteur de génération"):
            store.restore_simulation_snapshot(invalid_sequence)
        assert len(restored["state"]["members"]) == 1
        assert "players" not in restored["state"]

        clock.value = 0.4
        restored_store.service.clock.value = 0.4
        store.tick()
        restored_store.tick()

        assert decode_snapshot(
            store.simulation_snapshot(session_id)
        ) == decode_snapshot(restored_store.simulation_snapshot(session_id))
        store.db.execute(
            "UPDATE sessions SET revision=revision+1 WHERE id=?", (session_id,)
        )
        with pytest.raises(ValueError, match="plus ancien"):
            store.restore_simulation_snapshot(snapshot_payload)
    finally:
        store.close()
        if restored_store is not None:
            restored_store.close()


def test_game_service_uses_persisted_session_rng_by_default(tmp_path):
    from jeuxRPG.multiplayer.service import GameService

    service = GameService(tmp_path / "production-rng.sqlite3", log_directory=tmp_path)
    try:
        party = {}
        rng, persistent, initial_state = service._session_random(
            party, "production-rng-session"
        )

        assert isinstance(rng, SimulationRNG)
        assert persistent is True
        assert initial_state == rng.state
        rng()

        service._save_session_random(party, rng, persistent, initial_state)
        assert party["_simulation_rng"] == rng.export_state()
    finally:
        service.close()
