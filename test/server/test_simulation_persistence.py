import ast
import copy
import json
import math
import sqlite3
from pathlib import Path

import pytest

from jeuxRPG.multiplayer import (
    living_world,
    living_world_service,
    simulation_contracts,
    simulation_engine,
    simulation_persistence,
)
from jeuxRPG.multiplayer.clock import GameClock
from jeuxRPG.multiplayer.service import GameService
from jeuxRPG.multiplayer.simulation_contracts import Event
from jeuxRPG.multiplayer.simulation_persistence import SQLiteSimulationStore


class FakeClock:
    def __init__(self):
        self.value = 0.0

    def now(self):
        return self.value


def test_game_service_persists_simulation_state_and_events_through_adapter(tmp_path):
    clock = FakeClock()
    service = GameService(
        tmp_path / "simulation.sqlite3",
        clock=clock,
        log_directory=tmp_path,
    )
    try:
        player = service.register("P2P test", "Knight")
        result = service.command(
            player["token"],
            "p2p-store-001",
            "tutorial",
            field_mode=True,
        )
        session_id = result["session"]["id"]
        state = service.simulation_store.load_state(session_id, game_time=clock.now())

        assert state is not None
        assert state.session_id == session_id
        assert state.revision == result["session"]["revision"]
        assert state.tick == state.revision
        assert isinstance(state.data["party"], dict)

        state.data["party"]["_p2p_adapter_test"] = True
        with service._transaction():
            saved = service.simulation_store.save_state(state)

        restored = service.simulation_store.load_state(
            session_id,
            game_time=clock.now(),
        )
        assert saved.revision == state.revision + 1
        assert restored.revision == saved.revision
        assert restored.data["party"]["_p2p_adapter_test"] is True

        with service._transaction():
            service._event(session_id, clock.now(), "Événement de test P2P.")

        event = service.db.execute(
            "SELECT game_time, message, sequence, tick, event_type "
            "FROM events WHERE session_id=? ORDER BY id DESC LIMIT 1",
            (session_id,),
        ).fetchone()
        assert tuple(event) == (
            clock.now(),
            "Événement de test P2P.",
            3,
            saved.revision,
            "message",
        )
    finally:
        service.close()


def test_simulation_store_iteration_order_does_not_depend_on_identity_ids(
    tmp_path, monkeypatch
):
    identifiers = iter(("f" * 32, "a" * 32))
    monkeypatch.setattr(
        "jeuxRPG.multiplayer.service.secrets.token_hex",
        lambda nbytes=16: next(identifiers),
    )
    service = GameService(
        tmp_path / "simulation-order.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        first = service.register("First order", "Knight")
        second = service.register("Second order", "Knight")
        first_id = first["player"]["id"]
        second_id = second["player"]["id"]
        first_session = "e" * 32
        second_session = "1" * 32

        with service._transaction():
            service.simulation_store.create_session(
                first_session,
                "local",
                first_id,
                "0" * 64,
                100,
                0,
            )
            service.simulation_store.add_session_member(first_session, first_id, 100)
            service.simulation_store.add_session_member(first_session, second_id, 100)
            service.simulation_store.create_session(
                second_session,
                "local",
                second_id,
                "1" * 64,
                100,
                1,
            )
            service.db.execute(
                "INSERT INTO tutorials(session_id, data) VALUES (?, '{}')",
                (first_session,),
            )
            service.db.execute(
                "INSERT INTO tutorials(session_id, data) VALUES (?, '{}')",
                (second_session,),
            )
            service.db.execute(
                "UPDATE sessions SET state='running' WHERE id IN (?, ?)",
                (first_session, second_session),
            )

        assert first_id > second_id
        assert [
            player["id"]
            for player in service.simulation_store.list_session_players(first_session)
        ] == [first_id, second_id]
        assert [
            member["id"]
            for member in service.simulation_store.list_session_members(first_session)
        ] == [first_id, second_id]
        assert (
            service.simulation_store.find_session_opponent(first_session, first_id)[
                "player_id"
            ]
            == second_id
        )
        assert service.simulation_store.list_running_sessions() == (
            first_session,
            second_session,
        )
        expected_members = (first_id, second_id)
        expected_sessions = (first_session, second_session)
        service.db.execute("VACUUM")
        assert (
            tuple(
                player["id"]
                for player in service.simulation_store.list_session_players(
                    first_session
                )
            )
            == expected_members
        )
        assert service.simulation_store.list_running_sessions() == expected_sessions
        assert tuple(
            row["insertion_order"]
            for row in service.db.execute(
                "SELECT insertion_order FROM sessions ORDER BY insertion_order"
            )
        ) == (1, 2)
        assert tuple(
            row["insertion_order"]
            for row in service.db.execute(
                "SELECT insertion_order FROM members WHERE session_id=? ORDER BY insertion_order",
                (first_session,),
            )
        ) == (1, 2)
    finally:
        service.close()


def test_sqlite_simulation_store_rejects_a_stale_revision(tmp_path):
    clock = FakeClock()
    service = GameService(
        tmp_path / "simulation-stale.sqlite3",
        clock=clock,
        log_directory=tmp_path,
    )
    try:
        player = service.register("P2P stale", "Knight")
        result = service.command(
            player["token"],
            "p2p-stale-001",
            "tutorial",
            field_mode=True,
        )
        session_id = result["session"]["id"]
        state = service.simulation_store.load_state(session_id, game_time=clock.now())
        service.db.execute(
            "UPDATE sessions SET revision=revision+1 WHERE id=?",
            (session_id,),
        )

        with service._transaction():
            try:
                service.simulation_store.save_state(state)
            except RuntimeError as error:
                assert "périmé" in str(error)
            else:
                raise AssertionError("Une révision périmée doit être refusée")
    finally:
        service.close()


def test_simulation_store_expires_only_due_non_tutorial_sessions(tmp_path):
    service = GameService(
        tmp_path / "simulation-expiration.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        now = service._now()
        due = []
        for index in range(3):
            player = service.register(f"Expiration {index}", "Knight")
            created = service.command(
                player["token"],
                f"expiration-session-{index}",
                "create",
            )
            due.append(created["session"]["id"])

        for session_id, deadline in zip(due, (now - 1, now, now + 1), strict=True):
            service.db.execute(
                "UPDATE sessions SET deadline=? WHERE id=?",
                (deadline, session_id),
            )

        expired = service.simulation_store.expire_sessions(now)

        assert expired == tuple(sorted(due[:2]))
        states = {
            row["id"]: row["state"]
            for row in service.db.execute(
                "SELECT id, state FROM sessions WHERE id IN (?, ?, ?)",
                due,
            )
        }
        assert states[due[0]] == "finished"
        assert states[due[1]] == "finished"
        assert states[due[2]] == "lobby"
        for session_id in due[:2]:
            event = service.db.execute(
                "SELECT message FROM events WHERE session_id=? ORDER BY id DESC LIMIT 1",
                (session_id,),
            ).fetchone()
            assert event["message"] == "Session expirée : aucun vainqueur."
    finally:
        service.close()


def test_simulation_store_rejects_invalid_expiration_clock(tmp_path):
    service = GameService(
        tmp_path / "simulation-expiration-clock.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        for value in (-1, float("nan"), float("inf"), True):
            with pytest.raises(ValueError, match="expiration"):
                service.simulation_store.expire_sessions(value)
    finally:
        service.close()


def test_simulation_state_save_rolls_back_if_revision_update_fails(tmp_path):
    clock = FakeClock()
    service = GameService(
        tmp_path / "simulation-atomic.sqlite3",
        clock=clock,
        log_directory=tmp_path,
    )
    try:
        player = service.register("P2P atomic", "Knight")
        result = service.command(
            player["token"],
            "p2p-atomic-001",
            "tutorial",
            field_mode=True,
        )
        session_id = result["session"]["id"]
        state = service.simulation_store.load_state(session_id, game_time=clock.now())
        original = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
        state.data["party"]["_atomic_probe"] = True
        service.db.execute(
            """
            CREATE TRIGGER reject_simulation_revision
            BEFORE UPDATE OF revision ON sessions
            BEGIN
                SELECT RAISE(ABORT, 'forced revision failure');
            END
            """
        )

        with pytest.raises(sqlite3.IntegrityError, match="forced revision failure"):
            service.simulation_store.save_state(state)

        restored = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
        assert restored == original
        assert (
            service.simulation_store.load_state(
                session_id, game_time=clock.now()
            ).revision
            == state.revision
        )
    finally:
        service.close()


def test_simulation_event_batch_is_atomic_when_a_later_event_is_invalid(tmp_path):
    clock = FakeClock()
    service = GameService(
        tmp_path / "simulation-events-atomic.sqlite3",
        clock=clock,
        log_directory=tmp_path,
    )
    try:
        player = service.register("P2P events", "Knight")
        result = service.command(
            player["token"],
            "p2p-events-001",
            "tutorial",
            field_mode=True,
        )
        session_id = result["session"]["id"]
        previous = service.db.execute(
            "SELECT COALESCE(MAX(sequence), 0) FROM events WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]
        before = service.db.execute(
            "SELECT COUNT(*) FROM events WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]
        events = (
            Event(
                f"{session_id}:{previous + 1}",
                session_id,
                previous + 1,
                result["session"]["revision"],
                "message",
                {"game_time": clock.now(), "message": "first"},
            ),
            Event(
                f"{session_id}:{previous + 2}",
                session_id,
                previous + 3,
                result["session"]["revision"],
                "message",
                {"game_time": clock.now(), "message": "invalid sequence"},
            ),
        )

        with pytest.raises(ValueError, match="Séquence"):
            service.simulation_store.append_events(session_id, events)

        after = service.db.execute(
            "SELECT COUNT(*) FROM events WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]
        assert after == before
    finally:
        service.close()


def test_sqlite_simulation_store_owns_game_clock_checkpoint(tmp_path):
    clock = FakeClock()
    service = GameService(
        tmp_path / "simulation-clock.sqlite3",
        clock=clock,
        log_directory=tmp_path,
    )
    try:
        assert service.simulation_store.load_game_checkpoint() is None
        clock.value = 42.5
        with service._transaction():
            assert service._now() == 42.5
        assert service.simulation_store.load_game_checkpoint() == 42.5
        player = service.register("P2P clock checkpoint", "Knight")
        created = service.command(
            player["token"],
            "p2p-clock-checkpoint",
            "tutorial",
            field_mode=True,
        )
        restored = service.simulation_store.load_state(created["session"]["id"])
        assert restored.game_time == 42.5
        service.db.execute("UPDATE meta SET value='invalid' WHERE key='last_game'")
        with pytest.raises(ValueError, match="Checkpoint"):
            service.simulation_store.load_game_checkpoint()
        with pytest.raises(ValueError, match="Checkpoint"):
            service.simulation_store.save_game_checkpoint(float("nan"))
    finally:
        service.close()


def test_sqlite_simulation_store_owns_clock_configuration(tmp_path):
    service = GameService(
        tmp_path / "simulation-clock-configuration.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        metadata = service.simulation_store.load_clock_metadata()
        assert "epoch_wall" in metadata
        assert metadata["clock_ratio"] == str(GameClock.ratio)
        service.simulation_store.save_clock_metadata(
            epoch_game=125.5,
            clock_ratio=GameClock.ratio,
        )
        restored = service.simulation_store.load_clock_metadata()
        assert float(restored["epoch_game"]) == 125.5
        with pytest.raises(ValueError, match="Métadonnées"):
            service.simulation_store.save_clock_metadata(unclassified=1)
        with pytest.raises(ValueError, match="Métadonnées"):
            service.simulation_store.save_clock_metadata(epoch_game=float("inf"))
    finally:
        service.close()


class RecordingSimulationStore:
    def __init__(self, connection):
        self.store = SQLiteSimulationStore(connection)
        self.calls = []

    def __getattr__(self, name):
        return getattr(self.store, name)

    def find_invited_session(self, invite_hash, scope):
        self.calls.append("find_invited_session")
        return self.store.find_invited_session(invite_hash, scope)

    def count_session_members(self, session_id):
        self.calls.append("count_session_members")
        return self.store.count_session_members(session_id)

    def has_tutorial(self, session_id):
        self.calls.append("has_tutorial")
        return self.store.has_tutorial(session_id)

    def find_session_member(self, session_id, player_id):
        self.calls.append("find_session_member")
        return self.store.find_session_member(session_id, player_id)

    def find_session_opponent(self, session_id, player_id):
        self.calls.append("find_session_opponent")
        return self.store.find_session_opponent(session_id, player_id)

    def count_sessions(self):
        self.calls.append("count_sessions")
        return self.store.count_sessions()

    def create_session(
        self, session_id, scope, owner, invite_hash, deadline, created_at
    ):
        self.calls.append("create_session")
        return self.store.create_session(
            session_id, scope, owner, invite_hash, deadline, created_at
        )

    def add_session_member(self, session_id, player_id, hp):
        self.calls.append("add_session_member")
        return self.store.add_session_member(session_id, player_id, hp)

    def increment_session_revision(self, session_id):
        self.calls.append("increment_session_revision")
        return self.store.increment_session_revision(session_id)

    def start_session(self, session_id, deadline):
        self.calls.append("start_session")
        return self.store.start_session(session_id, deadline)

    def finish_session(self, session_id, winner, *, increment_revision=True):
        self.calls.append("finish_session")
        return self.store.finish_session(
            session_id, winner, increment_revision=increment_revision
        )

    def update_member_hp(self, session_id, player_id, hp):
        self.calls.append("update_member_hp")
        return self.store.update_member_hp(session_id, player_id, hp)

    def update_member_ready_at(self, session_id, player_id, ready_at):
        self.calls.append("update_member_ready_at")
        return self.store.update_member_ready_at(session_id, player_id, ready_at)

    def list_session_players(self, session_id):
        self.calls.append("list_session_players")
        return self.store.list_session_players(session_id)

    def create_tutorial(self, session_id, party):
        self.calls.append("create_tutorial")
        return self.store.create_tutorial(session_id, party)

    def find_active_session(self, player_id):
        self.calls.append("find_active_session")
        return self.store.find_active_session(player_id)

    def find_member_session(self, session_id, scope, player_id):
        self.calls.append("find_member_session")
        return self.store.find_member_session(session_id, scope, player_id)

    def find_latest_member_session(self, player_id):
        self.calls.append("find_latest_member_session")
        return self.store.find_latest_member_session(player_id)

    def list_session_members(self, session_id):
        self.calls.append("list_session_members")
        return self.store.list_session_members(session_id)

    def list_session_events(self, session_id):
        self.calls.append("list_session_events")
        return self.store.list_session_events(session_id)

    def list_running_sessions(self, session_id=None, active_players=None):
        self.calls.append("list_running_sessions")
        return self.store.list_running_sessions(session_id, active_players)

    def load_latest_tutorial_for_player(self, player_id):
        self.calls.append("load_latest_tutorial_for_player")
        return self.store.load_latest_tutorial_for_player(player_id)

    def save_tutorial_pair(
        self, source_session_id, source_party, target_session_id, target_party
    ):
        self.calls.append("save_tutorial_pair")
        return self.store.save_tutorial_pair(
            source_session_id, source_party, target_session_id, target_party
        )

    def load_state(self, session_id, game_time=None):
        self.calls.append("load_state")
        return self.store.load_state(session_id, game_time)

    def save_transition(self, state, messages, *, validate=True):
        self.calls.append("save_transition")
        return self.store.save_transition(state, messages, validate=validate)

    def append_message_event(self, session_id, game_time, message):
        self.calls.append("append_message_event")
        return self.store.append_message_event(session_id, game_time, message)


class MutatingSimulationRules:
    def execute(self, party, player_id, action, params, now, error, random):
        return [], None

    def advance(self, party, now, random):
        party["injected_port_probe"] = now
        return ["Transition via port injecté"]


def test_game_service_uses_an_injected_simulation_persistence_port(tmp_path):
    clock = FakeClock()
    connection = sqlite3.connect(":memory:", isolation_level=None)
    connection.row_factory = sqlite3.Row
    store = RecordingSimulationStore(connection)
    service = GameService(
        clock=clock,
        connection=connection,
        simulation_store=store,
        simulation_rules=MutatingSimulationRules(),
        log_directory=tmp_path,
    )
    try:
        player = service.register("P2P port", "Knight")
        created = service.command(
            player["token"],
            "p2p-injected-store",
            "tutorial",
            field_mode=True,
        )
        clock.value += 1
        service.tick()

        assert service.simulation_store is store
        state = service.state(player["token"])
        assert state["session"]["id"] == created["session"]["id"]
        explicit = service.state(player["token"], session_id=created["session"]["id"])
        assert explicit["id"] == created["session"]["id"]
        assert explicit["revision"] == state["session"]["revision"]
        assert explicit["tutorial"]
        service.db.execute(
            "UPDATE sessions SET state='finished' WHERE id=?",
            (created["session"]["id"],),
        )
        historical = service.state(player["token"])
        assert historical["session"]["id"] == created["session"]["id"]
        assert historical["session"]["state"] == "finished"
        assert "find_active_session" in store.calls
        assert "list_session_players" in store.calls
        assert "create_tutorial" in store.calls
        assert "find_member_session" in store.calls
        assert "find_latest_member_session" in store.calls
        assert "list_session_members" in store.calls
        assert "list_session_events" in store.calls
        assert "list_running_sessions" in store.calls
        assert "load_state" in store.calls
        assert "save_transition" in store.calls
        assert "append_message_event" in store.calls
        restored = store.load_state(created["session"]["id"], game_time=clock.now())
        assert restored is not None
        assert restored.tick == created["session"]["revision"] + 1
    finally:
        service.close()


def test_tutorial_data_port_saves_atomically_with_optimistic_revision(tmp_path):
    service = GameService(
        tmp_path / "tutorial-port.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        player = service.register("Tutorial port", "Knight")
        created = service.command(
            player["token"],
            "tutorial-port-create",
            "tutorial",
            field_mode=True,
        )
        session_id = created["session"]["id"]
        latest = service.simulation_store.load_latest_tutorial_for_player(
            player["player"]["id"]
        )
        assert latest["session_id"] == session_id
        assert latest["revision"] == created["session"]["revision"]
        expected_revision = latest["revision"]
        party = latest["data"]
        party["_tutorial_port_probe"] = True

        next_revision = service.simulation_store.save_tutorial_data(
            session_id,
            party,
            expected_revision=expected_revision,
        )

        assert next_revision == expected_revision + 1
        assert (
            service.simulation_store.load_tutorial_data(session_id)[
                "_tutorial_port_probe"
            ]
            is True
        )
        with pytest.raises(ValueError, match="obsolète"):
            service.simulation_store.save_tutorial_data(
                session_id,
                party,
                expected_revision=expected_revision,
            )
    finally:
        service.close()


def test_simulation_and_world_layers_do_not_access_sqlite_directly():
    modules = (
        living_world,
        living_world_service,
        simulation_contracts,
        simulation_engine,
    )
    for module in modules:
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        assert not any(
            alias.name.split(".", 1)[0] == "sqlite3"
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        )
        assert not any(
            node.module == "sqlite3"
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
        )
        assert not any(
            isinstance(node, ast.Attribute)
            and node.attr == "db"
            and isinstance(node.value, ast.Name)
            and node.value.id == "self"
            for node in ast.walk(tree)
        )
        assert not any(
            isinstance(node, ast.Attribute)
            and node.attr == "execute"
            and isinstance(node.value, ast.Name)
            and node.value.id == "connection"
            for node in ast.walk(tree)
        )


def test_game_service_delegates_duel_membership_reads_to_simulation_port(tmp_path):
    clock = FakeClock()
    connection = sqlite3.connect(":memory:", isolation_level=None)
    connection.row_factory = sqlite3.Row
    store = RecordingSimulationStore(connection)
    service = GameService(
        clock=clock,
        connection=connection,
        simulation_store=store,
        log_directory=tmp_path,
    )
    try:
        alice = service.register("P2P duel Alice", "Knight")
        bob = service.register("P2P duel Bob", "Knight")
        created = service.command(alice["token"], "duel-create-001", "create")
        joined = service.command(
            bob["token"],
            "duel-join-001",
            "join",
            invite=created["invite"],
        )
        started = service.command(
            alice["token"],
            "duel-start-001",
            "start",
            session_id=joined["session"]["id"],
            revision=joined["session"]["revision"],
        )
        attacked = service.command(
            bob["token"],
            "duel-attack-001",
            "attack",
            session_id=started["session"]["id"],
            revision=started["session"]["revision"],
        )
        left = service.command(
            alice["token"],
            "duel-leave-001",
            "leave",
            session_id=attacked["session"]["id"],
            revision=attacked["session"]["revision"],
        )

        assert attacked["session"]["revision"] > started["session"]["revision"]
        assert left["session"]["state"] == "finished"
        assert "count_sessions" in store.calls
        assert "create_session" in store.calls
        assert store.calls.count("add_session_member") == 2
        assert "increment_session_revision" in store.calls
        assert "start_session" in store.calls
        assert "update_member_hp" in store.calls
        assert "update_member_ready_at" in store.calls
        assert "finish_session" in store.calls
        assert "find_invited_session" in store.calls
        assert store.calls.count("count_session_members") >= 2
        assert store.calls.count("has_tutorial") >= 2
        assert "find_session_member" in store.calls
        assert "find_session_opponent" in store.calls
    finally:
        service.close()


def test_simulation_store_saves_trade_parties_and_increments_each_session_once(
    tmp_path,
):
    service = GameService(
        tmp_path / "tutorial-trade-persistence.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        alice = service.register("Trade Alice", "Knight")
        bob = service.register("Trade Bob", "Knight")
        created = service.command(alice["token"], "trade-session-001", "create")
        service.command(
            bob["token"],
            "trade-session-002",
            "join",
            invite=created["invite"],
        )
        started = service.command(
            alice["token"],
            "trade-tutorial-001",
            "tutorial",
            field_mode=True,
        )
        session_id = started["session"]["id"]
        alice_party = service.simulation_store.load_tutorial_data(session_id)
        bob_state = service.simulation_store.load_latest_tutorial_for_player(
            bob["player"]["id"]
        )
        assert bob_state["session_id"] == session_id
        revision = service.db.execute(
            "SELECT revision FROM sessions WHERE id=?",
            (session_id,),
        ).fetchone()["revision"]
        alice_party["_trade_probe"] = "shared"
        service.simulation_store.save_tutorial_pair(
            session_id,
            alice_party,
            session_id,
            alice_party,
        )

        assert (
            service.simulation_store.load_tutorial_data(session_id)["_trade_probe"]
            == "shared"
        )
        updated_revision = service.db.execute(
            "SELECT revision FROM sessions WHERE id=?",
            (session_id,),
        ).fetchone()["revision"]
        assert updated_revision == revision + 1
    finally:
        service.close()


def test_simulation_store_trade_pair_rolls_back_both_parties_on_revision_failure(
    tmp_path,
):
    service = GameService(
        tmp_path / "tutorial-trade-rollback.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        alice = service.register("Trade rollback Alice", "Knight")
        bob = service.register("Trade rollback Bob", "Knight")
        alice_session = service.command(
            alice["token"], "trade-rollback-a", "tutorial", field_mode=True
        )["session"]["id"]
        bob_session = service.command(
            bob["token"], "trade-rollback-b", "tutorial", field_mode=True
        )["session"]["id"]
        alice_party = service.simulation_store.load_tutorial_data(alice_session)
        bob_party = service.simulation_store.load_tutorial_data(bob_session)
        alice_before = json.dumps(alice_party, sort_keys=True)
        bob_before = json.dumps(bob_party, sort_keys=True)
        alice_party["_trade_rollback_probe"] = True
        bob_party["_trade_rollback_probe"] = True
        service.db.execute(
            """
            CREATE TRIGGER reject_trade_revision
            BEFORE UPDATE OF revision ON sessions
            BEGIN
                SELECT RAISE(ABORT, 'forced trade revision failure');
            END
            """
        )

        with pytest.raises(
            sqlite3.IntegrityError,
            match="forced trade revision failure",
        ):
            service.simulation_store.save_tutorial_pair(
                alice_session,
                alice_party,
                bob_session,
                bob_party,
            )

        assert (
            json.dumps(
                service.simulation_store.load_tutorial_data(alice_session),
                sort_keys=True,
            )
            == alice_before
        )
        assert (
            json.dumps(
                service.simulation_store.load_tutorial_data(bob_session),
                sort_keys=True,
            )
            == bob_before
        )
    finally:
        service.close()


def _create_persisted_tutorial(service, request_id):
    service.db.execute(
        """
        CREATE TABLE IF NOT EXISTS p2p_tutorial_versions (
            session_id TEXT PRIMARY KEY REFERENCES tutorials(session_id) ON DELETE CASCADE,
            format_version INTEGER NOT NULL CHECK (format_version >= 0)
        )
        """
    )
    service.simulation_store.strict_validation = True
    player = service.register("P2P restauration", "Knight")
    created = service.command(
        player["token"],
        request_id,
        "tutorial",
        field_mode=True,
    )
    return created["session"]["id"]


def _snapshot_format_version(connection, session_id):
    row = connection.execute(
        "SELECT format_version FROM p2p_tutorial_versions WHERE session_id=?",
        (session_id,),
    ).fetchone()
    return row["format_version"] if row is not None else 0


def _set_snapshot_format_version(connection, session_id, version):
    connection.execute(
        """
        INSERT INTO p2p_tutorial_versions(session_id, format_version)
        VALUES (?, ?)
        ON CONFLICT(session_id) DO UPDATE SET format_version=excluded.format_version
        """,
        (session_id, version),
    )


@pytest.mark.parametrize(
    "raw",
    (
        "{malformed",
        "[]",
        '{"value":NaN}',
        '{"value":Infinity}',
        '{"value":-Infinity}',
        '{"step":"a","step":"b"}',
    ),
)
def test_simulation_restore_rejects_malformed_or_non_object_json_without_mutation(
    tmp_path, raw
):
    service = GameService(
        tmp_path / "simulation-corrupt-json.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(service, "corrupt-json")
        service.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (raw, session_id),
        )

        with pytest.raises(ValueError):
            service.simulation_store.load_state(session_id)

        stored = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        assert stored["data"] == raw
        assert _snapshot_format_version(service.db, session_id) == 1
    finally:
        service.close()


def test_simulation_restore_rejects_missing_required_party_fields_without_mutation(
    tmp_path,
):
    service = GameService(
        tmp_path / "simulation-missing-field.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(service, "missing-party-field")
        original = service.simulation_store.load_tutorial_data(session_id)
        original.pop("characters")
        raw = json.dumps(original)
        service.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (raw, session_id),
        )

        with pytest.raises(ValueError, match="incomplètes"):
            service.simulation_store.load_state(session_id)

        stored = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        assert stored["data"] == raw
        assert _snapshot_format_version(service.db, session_id) == 1
    finally:
        service.close()


def test_simulation_restore_rejects_unknown_format_version_without_mutation(
    tmp_path,
):
    service = GameService(
        tmp_path / "simulation-unknown-version.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(service, "unknown-party-version")
        original = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
        _set_snapshot_format_version(service.db, session_id, 99)

        with pytest.raises(ValueError, match="Version"):
            service.simulation_store.load_state(session_id)

        stored = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        assert stored["data"] == original
        assert _snapshot_format_version(service.db, session_id) == 99
    finally:
        service.close()


def test_simulation_restore_migrates_valid_legacy_snapshot_atomically(tmp_path):
    service = GameService(
        tmp_path / "simulation-legacy-version.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(service, "legacy-party-version")
        original = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
        service.db.execute(
            "DELETE FROM p2p_tutorial_versions WHERE session_id=?",
            (session_id,),
        )

        restored = service.simulation_store.load_state(session_id)

        assert restored.data["party"] == json.loads(original)
        stored = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        assert stored["data"] == original
        assert _snapshot_format_version(service.db, session_id) == 1
    finally:
        service.close()


def test_failed_legacy_snapshot_migration_keeps_original_row_unchanged(tmp_path):
    service = GameService(
        tmp_path / "simulation-legacy-rollback.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(service, "legacy-party-rollback")
        original = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
        _set_snapshot_format_version(service.db, session_id, 0)
        service.db.execute(
            """
            CREATE TRIGGER reject_snapshot_version_upgrade
            BEFORE UPDATE OF format_version ON p2p_tutorial_versions
            WHEN NEW.format_version=1
            BEGIN
                SELECT RAISE(ABORT, 'forced snapshot migration failure');
            END
            """
        )

        with pytest.raises(sqlite3.IntegrityError, match="forced snapshot migration"):
            service.simulation_store.load_state(session_id)

        stored = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        assert stored["data"] == original
        assert _snapshot_format_version(service.db, session_id) == 0
    finally:
        service.close()


def test_corrupt_legacy_snapshot_is_not_marked_as_migrated(tmp_path):
    service = GameService(
        tmp_path / "simulation-legacy-corrupt.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(service, "legacy-party-corrupt")
        raw = "{broken legacy data"
        service.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (raw, session_id),
        )
        _set_snapshot_format_version(service.db, session_id, 0)

        with pytest.raises(ValueError):
            service.simulation_store.load_tutorial_data(session_id)

        stored = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        assert stored["data"] == raw
        assert _snapshot_format_version(service.db, session_id) == 0
    finally:
        service.close()


def test_default_simulation_store_keeps_legacy_solo_restore_behavior(tmp_path):
    service = GameService(
        tmp_path / "simulation-solo-compatibility.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        assert service.simulation_store.strict_validation is False
        sidecar = service.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='p2p_tutorial_versions'"
        ).fetchone()
        assert sidecar is None
        player = service.register("Solo compatibilité", "Knight")
        created = service.command(
            player["token"],
            "solo-compatibility",
            "tutorial",
            field_mode=True,
        )
        session_id = created["session"]["id"]
        raw = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
        party = json.loads(raw)
        party["legacy_extension"] = float("nan")
        service.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )

        restored = service.simulation_store.load_state(session_id)

        assert math.isnan(restored.data["party"]["legacy_extension"])
    finally:
        service.close()


@pytest.mark.parametrize(
    "format_version,raw",
    (
        (99, '{"unsupported":true}'),
        (0, "{corrupt legacy snapshot"),
    ),
)
def test_snapshot_write_cannot_overwrite_corrupt_or_incompatible_existing_data(
    tmp_path, format_version, raw
):
    service = GameService(
        tmp_path / f"simulation-refuse-overwrite-{format_version}.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(
            service, f"refuse-overwrite-{format_version}"
        )
        row = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        replacement = json.loads(row["data"])
        revision = service.db.execute(
            "SELECT revision FROM sessions WHERE id=?",
            (session_id,),
        ).fetchone()["revision"]
        service.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (raw, session_id),
        )
        _set_snapshot_format_version(service.db, session_id, format_version)

        with pytest.raises(ValueError):
            service.simulation_store.save_tutorial_data(
                session_id,
                replacement,
                expected_revision=revision,
            )

        stored = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        assert stored["data"] == raw
        assert _snapshot_format_version(service.db, session_id) == format_version
    finally:
        service.close()


def test_save_state_validates_new_snapshot_without_revalidating_replaced_disk_data(
    tmp_path, monkeypatch
):
    service = GameService(
        tmp_path / "simulation-save-state-validation.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(service, "save-state-validation")
        validation_calls = 0
        validate = simulation_persistence._validate_tutorial_data

        def counted_validation(party):
            nonlocal validation_calls
            validation_calls += 1
            return validate(party)

        monkeypatch.setattr(
            simulation_persistence, "_validate_tutorial_data", counted_validation
        )
        state = service.simulation_store.load_state(session_id)
        assert validation_calls == 1
        invalid_state = copy.deepcopy(state)
        invalid_state.data["party"]["untrusted_extension"] = float("nan")
        validation_calls = 0

        with pytest.raises(ValueError):
            service.simulation_store.save_state(invalid_state)
        assert validation_calls == 1

        validation_calls = 0
        row = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        assert row["data"] is not None

        service.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            ("{corrupt snapshot", session_id),
        )
        _set_snapshot_format_version(service.db, session_id, 99)

        saved = service.simulation_store.save_state(state)

        assert validation_calls == 1
        assert saved.revision == state.revision + 1
        validation_calls = 0
        restored = service.simulation_store.load_state(session_id)
        assert validation_calls == 1
        assert restored.data["party"] == state.data["party"]
        assert _snapshot_format_version(service.db, session_id) == 1
    finally:
        service.close()


def test_tick_validates_persisted_snapshot_only_at_load_boundary(tmp_path, monkeypatch):
    clock = FakeClock()
    service = GameService(
        tmp_path / "simulation-tick-validation-boundary.sqlite3",
        clock=clock,
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(service, "tick-validation-boundary")
        second_session_id = _create_persisted_tutorial(
            service, "tick-validation-boundary-second"
        )
        validation_calls = 0
        load_calls = 0
        validate = simulation_persistence._validate_tutorial_data
        load_state = service.simulation_store.load_state

        def counted_load_state(requested_session_id, game_time=None):
            nonlocal load_calls
            load_calls += 1
            return load_state(requested_session_id, game_time=game_time)

        def counted_validation(party):
            nonlocal validation_calls
            validation_calls += 1
            return validate(party)

        monkeypatch.setattr(
            simulation_persistence, "_validate_tutorial_data", counted_validation
        )
        monkeypatch.setattr(service.simulation_store, "load_state", counted_load_state)
        clock.value += 1
        service.tick()

        assert load_calls == 2
        assert validation_calls == 2
        assert (
            service.db.execute(
                "SELECT revision FROM sessions WHERE id=?", (session_id,)
            ).fetchone()["revision"]
            >= 2
        )
        assert (
            service.db.execute(
                "SELECT revision FROM sessions WHERE id=?",
                (second_session_id,),
            ).fetchone()["revision"]
            >= 2
        )
        validation_calls = 0
        restored = service.simulation_store.load_state(session_id)
        assert validation_calls == 1
        assert restored is not None
    finally:
        service.close()


def test_strict_snapshot_store_refuses_unknown_version_table_schema_without_rewriting():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute(
        "CREATE TABLE tutorials (session_id TEXT PRIMARY KEY, data TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE TABLE p2p_tutorial_versions (session_id TEXT, format_version TEXT)"
    )
    try:
        with pytest.raises(ValueError, match="versionnement"):
            SQLiteSimulationStore(connection, strict_validation=True).ensure_schema()

        columns = {
            row["name"]: row["type"].upper()
            for row in connection.execute("PRAGMA table_info(p2p_tutorial_versions)")
        }
        assert columns == {"session_id": "TEXT", "format_version": "TEXT"}
    finally:
        connection.close()


def test_simulation_restore_rejects_missing_snapshot_row_without_mutation(tmp_path):
    service = GameService(
        tmp_path / "simulation-missing-row.sqlite3",
        clock=FakeClock(),
        log_directory=tmp_path,
    )
    try:
        session_id = _create_persisted_tutorial(service, "missing-snapshot-row")
        service.db.execute(
            "DELETE FROM tutorials WHERE session_id=?",
            (session_id,),
        )

        with pytest.raises(ValueError, match="Snapshot de tutoriel absent"):
            service.simulation_store.load_state(session_id)

        session = service.db.execute(
            "SELECT state, revision FROM sessions WHERE id=?",
            (session_id,),
        ).fetchone()
        assert session["state"] == "running"
        assert session["revision"] >= 1
        assert (
            service.db.execute(
                "SELECT 1 FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()
            is None
        )
        assert (
            service.db.execute(
                "SELECT 1 FROM p2p_tutorial_versions WHERE session_id=?",
                (session_id,),
            ).fetchone()
            is None
        )
    finally:
        service.close()


def test_simulation_insertion_order_migration_preserves_legacy_rowid_order(tmp_path):
    connection = sqlite3.connect(tmp_path / "legacy-simulation-order.sqlite3")
    connection.row_factory = sqlite3.Row
    try:
        connection.execute(
            "CREATE TABLE schema_version (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL)"
        )
        connection.execute("INSERT INTO schema_version(id, version) VALUES(1, 0)")
        migrations = Path(simulation_persistence.__file__).with_name("migrations")
        for path in sorted(migrations.glob("[0-9][0-9][0-9][0-9]_*.sql")):
            version = int(path.name.split("_", 1)[0])
            if version > 4:
                continue
            connection.executescript(path.read_text(encoding="utf-8"))
            connection.execute(
                "UPDATE schema_version SET version=? WHERE id=1", (version,)
            )
        connection.executemany(
            "INSERT INTO players(id, token_hash, scope, external_id, name, class_name, hp, damage) "
            "VALUES (?, ?, 'local', NULL, ?, 'Knight', 100, 10)",
            (
                ("player-z", "z" * 64, "First"),
                ("player-a", "a" * 64, "Second"),
            ),
        )
        connection.executemany(
            "INSERT INTO sessions(id, scope, owner, invite_hash, state, revision, deadline, winner, created) "
            "VALUES (?, 'local', ?, ?, 'running', 1, 100, NULL, ?)",
            (
                ("session-z", "player-z", "1" * 64, 1),
                ("session-a", "player-a", "2" * 64, 2),
            ),
        )
        connection.executemany(
            "INSERT INTO members(session_id, player_id, hp, ready_at) VALUES (?, ?, 100, 0)",
            (
                ("session-z", "player-z"),
                ("session-z", "player-a"),
                ("session-a", "player-a"),
            ),
        )
        connection.executemany(
            "INSERT INTO tutorials(session_id, data) VALUES (?, '{}')",
            (("session-z",), ("session-a",)),
        )
        implicit_sessions = tuple(
            row[0]
            for row in connection.execute(
                "SELECT t.session_id FROM tutorials t "
                "JOIN sessions s ON s.id=t.session_id WHERE s.state='running'"
            )
        )
        rowid_sessions = tuple(
            row[0]
            for row in connection.execute(
                "SELECT t.session_id FROM tutorials t "
                "JOIN sessions s ON s.id=t.session_id "
                "WHERE s.state='running' ORDER BY s.rowid"
            )
        )
        assert implicit_sessions == rowid_sessions == ("session-z", "session-a")

        implicit_players = tuple(
            row[0]
            for row in connection.execute(
                "SELECT p.id FROM players p JOIN members m ON m.player_id=p.id "
                "WHERE m.session_id=?",
                ("session-z",),
            )
        )
        rowid_players = tuple(
            row[0]
            for row in connection.execute(
                "SELECT p.id FROM players p JOIN members m ON m.player_id=p.id "
                "WHERE m.session_id=? ORDER BY m.rowid",
                ("session-z",),
            )
        )
        assert implicit_players == ("player-a", "player-z")
        assert rowid_players == ("player-z", "player-a")
        legacy_member_view = tuple(
            row[0]
            for row in connection.execute(
                "SELECT p.id FROM members m JOIN players p ON p.id=m.player_id "
                "WHERE m.session_id=? ORDER BY p.id",
                ("session-z",),
            )
        )
        assert legacy_member_view == ("player-a", "player-z")

        migration = migrations / "0005_simulation_insertion_order.sql"
        connection.executescript(migration.read_text(encoding="utf-8"))
        connection.execute("VACUUM")
        assert tuple(
            row["id"]
            for row in connection.execute(
                "SELECT id FROM sessions ORDER BY insertion_order"
            )
        ) == ("session-z", "session-a")
        assert tuple(
            row["player_id"]
            for row in connection.execute(
                "SELECT player_id FROM members WHERE session_id=? ORDER BY insertion_order",
                ("session-z",),
            )
        ) == ("player-z", "player-a")
    finally:
        connection.close()
