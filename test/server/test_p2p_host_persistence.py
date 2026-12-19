import ast
import concurrent.futures
import threading
import time
from pathlib import Path

from jeuxRPG.multiplayer import p2p_host
from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime
from jeuxRPG.multiplayer.p2p_host_persistence import (
    SQLiteP2PHostStore,
    open_p2p_host_database,
)
from jeuxRPG.multiplayer.service import GameError, digest


class RecordingP2PHostStore:
    def __init__(self, store):
        self.store = store
        self.calls = []

    def ensure_schema(self):
        self.calls.append("ensure_schema")
        self.store.ensure_schema()

    def find(self, client_id):
        self.calls.append("find")
        return self.store.find(client_id)

    def create(self, *values):
        self.calls.append("create")
        return self.store.create(*values)

    def update_player_token(self, *values):
        self.calls.append("update_player_token")
        return self.store.update_player_token(*values)

    def rotate(self, *values):
        self.calls.append("rotate")
        return self.store.rotate(*values)

    def revoke(self, *values):
        self.calls.append("revoke")
        return self.store.revoke(*values)


def test_p2p_host_routes_client_persistence_through_injected_port():
    host = P2PHostRuntime()
    store = RecordingP2PHostStore(SQLiteP2PHostStore(host.db))
    host.client_store = store
    try:
        host.register("port-client", "Client port", "Knight", "a" * 64)
        resumed = host.resume("port-client", "a" * 64, "b" * 64)
        assert resumed["resume_token"] == "b" * 64
        host.revoke("port-client")

        assert store.calls.count("ensure_schema") == 0
        assert store.calls.count("find") == 2
        assert store.calls.count("create") == 1
        assert store.calls.count("update_player_token") == 1
        assert store.calls.count("rotate") == 1
        assert store.calls.count("revoke") == 1
    finally:
        host.close()


def test_p2p_host_resume_rolls_back_token_rotation_when_state_loading_fails(
    monkeypatch,
):
    host = P2PHostRuntime()
    try:
        host.register("rollback-client", "Client rollback", "Knight", "c" * 64)

        def fail_state(*args, **kwargs):
            raise RuntimeError("state unavailable")

        monkeypatch.setattr(host.service, "state", fail_state)
        try:
            host.resume("rollback-client", "c" * 64, "d" * 64)
        except RuntimeError as error:
            assert str(error) == "state unavailable"
        else:
            raise AssertionError("La reprise devait échouer")

        monkeypatch.undo()
        resumed = host.resume("rollback-client", "c" * 64, "e" * 64)
        assert resumed["resume_token"] == "e" * 64
    finally:
        host.close()


def test_p2p_host_resume_token_is_single_use_across_concurrent_hosts(tmp_path):
    database_path = tmp_path / "concurrent-resume.sqlite3"
    hosts = [
        P2PHostRuntime(database_path=database_path),
        P2PHostRuntime(database_path=database_path),
    ]
    try:
        hosts[0].register("concurrent-resume", "Client concurrent", "Knight", "a" * 64)
        barrier = threading.Barrier(2)

        def resume(item):
            host, next_token = item
            barrier.wait(timeout=5)
            try:
                result = host.resume("concurrent-resume", "a" * 64, next_token)
                return "success", next_token, host, result
            except GameError as error:
                return "error", error.code, host, None

        attempts = ((hosts[0], "b" * 64), (hosts[1], "c" * 64))
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(resume, attempts))

        successes = [outcome for outcome in outcomes if outcome[0] == "success"]
        failures = [outcome for outcome in outcomes if outcome[0] == "error"]
        assert len(successes) == 1
        assert len(failures) == 1
        assert failures[0][1] == "unauthorized"
        client = hosts[0].client_store.find("concurrent-resume")
        assert client["resume_token_hash"] == digest(successes[0][1])
        assert client["revoked"] == 0
        assert successes[0][2].state("concurrent-resume") is not None
    finally:
        for host in hosts:
            host.close()


def test_p2p_host_store_rotation_rejects_a_stale_resume_token():
    host = P2PHostRuntime()
    try:
        host.register("stale-resume", "Client stale", "Knight", "a" * 64)
        client = host.client_store.find("stale-resume")
        with host.service._transaction():
            assert host.client_store.rotate(
                "stale-resume",
                client["resume_token_hash"],
                digest("b" * 64),
                client["expires_at"],
            )
            assert not host.client_store.rotate(
                "stale-resume",
                client["resume_token_hash"],
                digest("c" * 64),
                client["expires_at"],
            )
        rotated = host.client_store.find("stale-resume")
        assert rotated["resume_token_hash"] == digest("b" * 64)
    finally:
        host.close()


def test_sqlite_p2p_host_store_rejects_reuse_after_revocation():
    host = P2PHostRuntime()
    try:
        host.register("revoke-client", "Client révoqué", "Knight", "f" * 64)
        host.revoke("revoke-client")

        client = host.client_store.find("revoke-client")
        assert client["revoked"] == 1
        assert client["resume_token_hash"] != "f" * 64
        assert client["expires_at"] > time.time()
    finally:
        host.close()


def test_p2p_host_orchestration_has_no_sqlite_dependency_or_queries():
    tree = ast.parse(Path(p2p_host.__file__).read_text(encoding="utf-8"))
    assert not any(
        alias.name.split(".", 1)[0] == "sqlite3"
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr
        in {"execute", "executescript", "cursor", "commit", "rollback"}
        for node in ast.walk(tree)
    )


def test_p2p_host_database_adapter_configures_durable_sqlite_connection(tmp_path):
    connection = open_p2p_host_database(tmp_path / "host.sqlite3")
    try:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert (
            connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "delete"
        )
        assert connection.execute("PRAGMA synchronous").fetchone()[0] == 2
    finally:
        connection.close()


def test_p2p_host_transport_keeps_npc_notebooks_private_between_players():
    import json

    host = P2PHostRuntime()
    try:
        alice = host.register("private-alice", "Alice", "Knight", "a" * 64)
        bob = host.register("private-bob", "Bob", "Mage", "b" * 64)
        lobby = host.command("private-alice", "private-create", "create", {})
        host.command(
            "private-bob",
            "private-join",
            "join",
            {"invite": lobby["invite"]},
        )
        started = host.command(
            "private-alice",
            "private-tutorial",
            "tutorial",
            {"field_mode": True},
        )
        session_id = started["session"]["id"]
        alice_id = alice["player"]["id"]
        bob_id = bob["player"]["id"]
        assert host.service.session_contains_player(session_id, alice_id)
        assert host.service.session_contains_player(session_id, bob_id)
        assert not host.service.session_contains_player(session_id, "not-a-member")
        assert isinstance(host.service.session_has_active_combat(alice_id), bool)
        party = host.service.simulation_store.load_tutorial_data(session_id)
        party["npc_notes"] = {
            alice_id: {
                "people": {
                    "mira": {
                        "id": "mira",
                        "name": "Mira",
                        "place": "Rosée",
                        "role": "capitaine",
                        "important": True,
                        "private_fact": "secret-alice",
                    }
                },
                "adventurers": {},
                "bards": {},
                "news": {},
            },
            bob_id: {
                "people": {
                    "rusk": {
                        "id": "rusk",
                        "name": "Rusk",
                        "place": "Brume",
                        "role": "éclaireur",
                        "important": True,
                        "private_fact": "secret-bob",
                    }
                },
                "adventurers": {},
                "bards": {},
                "news": {},
            },
        }
        revision = host.state("private-alice", session_id)["revision"]
        host.service.simulation_store.save_tutorial_data(
            session_id,
            party,
            expected_revision=revision,
        )

        for client_id, own_name, other_name, own_secret, other_secret in (
            ("private-alice", "Mira", "Rusk", "secret-alice", "secret-bob"),
            ("private-bob", "Rusk", "Mira", "secret-bob", "secret-alice"),
        ):
            response = json.loads(
                host.handle(
                    {
                        "type": "state",
                        "client_id": client_id,
                        "session_id": session_id,
                    }
                )
            )
            assert response["status"] == 200
            tutorial = response["body"]["tutorial"]
            assert "npc_notes" not in tutorial
            notebook = tutorial["npc_notebook"]
            notebook_json = json.dumps(notebook)
            assert own_name in notebook_json
            assert own_secret in notebook_json
            assert other_name not in notebook_json
            assert other_secret not in notebook_json
    finally:
        host.close()


def test_p2p_host_registration_rolls_back_player_when_client_persistence_fails():
    host = P2PHostRuntime()
    before = host.service.player_store.count_players()
    original_create = host.client_store.create

    def reject_client_record(*args):
        raise RuntimeError("client persistence failed")

    host.client_store.create = reject_client_record
    try:
        try:
            host.register("atomic-register", "Atomic", "Knight", "9" * 64)
        except RuntimeError as error:
            assert str(error) == "client persistence failed"
        else:
            raise AssertionError("L'inscription devait échouer")

        assert host.service.player_store.count_players() == before
        assert "atomic-register" not in host.clients

        host.client_store.create = original_create
        registered = host.register("atomic-register", "Atomic", "Knight", "9" * 64)
        assert registered["player"]["name"] == "Atomic"
    finally:
        host.close()


def test_p2p_runtime_sqlite_access_stays_inside_persistence_boundaries():
    root = Path(__file__).resolve().parents[2] / "jeuxRPG" / "multiplayer"
    orchestration_modules = (
        "p2p_host.py",
        "server.py",
        "living_world.py",
        "simulation_engine.py",
        "simulation_contracts.py",
        "simulation_rng.py",
        "simulation_snapshot.py",
        "p2p_signaling.py",
    )
    forbidden_calls = {"execute", "executescript", "cursor", "commit", "rollback"}
    for filename in orchestration_modules:
        tree = ast.parse((root / filename).read_text(encoding="utf-8"))
        assert not any(
            alias.name.split(".", 1)[0] == "sqlite3"
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        ), filename
        assert not any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in forbidden_calls
            and isinstance(node.func.value, ast.Attribute)
            and node.func.value.attr in {"db", "connection", "cursor"}
            for node in ast.walk(tree)
        ), filename

    from jeuxRPG.multiplayer import service

    service_tree = ast.parse(Path(service.__file__).read_text(encoding="utf-8"))
    function_stack = []

    class SqliteBoundaryVisitor(ast.NodeVisitor):
        def visit_FunctionDef(self, node):
            function_stack.append(node.name)
            self.generic_visit(node)
            function_stack.pop()

        def visit_AsyncFunctionDef(self, node):
            function_stack.append(node.name)
            self.generic_visit(node)
            function_stack.pop()

        def visit_Call(self, node):
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr in forbidden_calls
                and isinstance(node.func.value, ast.Attribute)
                and isinstance(node.func.value.value, ast.Name)
                and node.func.value.value.id == "self"
                and node.func.value.attr == "db"
            ):
                assert function_stack[-1:] == ["__init__"], ast.unparse(node)
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "connect"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "sqlite3"
            ):
                assert function_stack[-1:] == ["__init__"], ast.unparse(node)
            self.generic_visit(node)

    SqliteBoundaryVisitor().visit(service_tree)


def test_p2p_host_revoke_rolls_back_player_token_when_client_revocation_fails():
    host = P2PHostRuntime()
    try:
        host.register("atomic-revoke", "Atomic revoke", "Knight", "8" * 64)
        player = host.client_store.find("atomic-revoke")
        original_token_hash = host.service.player_store.find_player_by_id(
            player["player_id"]
        )["token_hash"]
        original_revoke = host.client_store.revoke

        def fail_after_player_token_rotation(client_id, token_hash):
            client = host.client_store.find(client_id)
            assert host.client_store.update_player_token(
                client["player_id"], token_hash
            )
            raise RuntimeError("client revocation failed")

        host.client_store.revoke = fail_after_player_token_rotation
        try:
            host.revoke("atomic-revoke")
        except RuntimeError as error:
            assert str(error) == "client revocation failed"
        else:
            raise AssertionError("La révocation devait échouer")

        restored_client = host.client_store.find("atomic-revoke")
        restored_player = host.service.player_store.find_player_by_id(
            player["player_id"]
        )
        assert restored_client["revoked"] == 0
        assert restored_client["resume_token_hash"] == digest("8" * 64)
        assert restored_player["token_hash"] == original_token_hash
        assert "atomic-revoke" in host.clients

        host.client_store.revoke = original_revoke
        host.revoke("atomic-revoke")
        assert host.client_store.find("atomic-revoke")["revoked"] == 1
        assert "atomic-revoke" not in host.clients
    finally:
        host.close()


def test_revocation_on_another_host_invalidates_cached_runtime_authority(tmp_path):
    database_path = tmp_path / "cross-host-revocation.sqlite3"
    original_host = P2PHostRuntime(database_path=database_path)
    revoking_host = P2PHostRuntime(database_path=database_path)
    try:
        original_host.register("cross-host-client", "Cross host", "Knight", "a" * 64)
        assert "cross-host-client" in original_host.clients

        revoking_host.revoke("cross-host-client")

        assert "cross-host-client" in original_host.clients
        for operation in (
            lambda: original_host.state("cross-host-client"),
            lambda: original_host.command(
                "cross-host-client", "stale-command", "tutorial", {}
            ),
        ):
            try:
                operation()
            except GameError as error:
                assert error.code == "unauthorized"
                assert error.status == 401
            else:
                raise AssertionError(
                    "Une autorité mise en cache après révocation doit être refusée"
                )
    finally:
        revoking_host.close()
        original_host.close()


def test_p2p_host_store_rejects_corrupt_client_record_without_rewriting_it():
    host = P2PHostRuntime()
    try:
        host.register("corrupt-client-record", "Client corrompu", "Knight", "a" * 64)
        corrupt_hash = "z" * 64
        host.db.execute(
            "UPDATE p2p_clients SET resume_token_hash=? WHERE client_id=?",
            (corrupt_hash, "corrupt-client-record"),
        )

        try:
            host.client_store.find("corrupt-client-record")
        except ValueError as error:
            assert "corrompu" in str(error)
        else:
            raise AssertionError("Un hash persistant invalide doit être refusé")

        stored = host.db.execute(
            "SELECT resume_token_hash, revoked FROM p2p_clients WHERE client_id=?",
            ("corrupt-client-record",),
        ).fetchone()
        assert tuple(stored) == (corrupt_hash, 0)
    finally:
        host.close()


def test_p2p_host_returns_storage_error_when_resume_record_is_corrupt():
    import json

    host = P2PHostRuntime()
    try:
        host.register("corrupt-resume-client", "Client corrompu", "Knight", "b" * 64)
        corrupt_hash = "z" * 64
        host.db.execute(
            "UPDATE p2p_clients SET resume_token_hash=? WHERE client_id=?",
            (corrupt_hash, "corrupt-resume-client"),
        )

        response = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "corrupt-resume-client",
                    "resume_token": "b" * 64,
                    "next_resume_token": "c" * 64,
                }
            )
        )

        assert response["status"] == 503
        assert response["body"]["error"] == "host_storage_unavailable"
        stored = host.db.execute(
            "SELECT resume_token_hash, revoked FROM p2p_clients WHERE client_id=?",
            ("corrupt-resume-client",),
        ).fetchone()
        assert tuple(stored) == (corrupt_hash, 0)
    finally:
        host.close()


def test_p2p_host_store_rejects_unknown_existing_table_schema_without_rewriting():
    import sqlite3

    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("CREATE TABLE players (id TEXT PRIMARY KEY)")
    connection.execute(
        """
        CREATE TABLE p2p_clients (
            client_id TEXT PRIMARY KEY,
            player_id TEXT NOT NULL,
            obsolete_payload TEXT
        )
        """
    )
    try:
        try:
            SQLiteP2PHostStore(connection).ensure_schema()
        except ValueError as error:
            assert "incompatible" in str(error)
        else:
            raise AssertionError("Un schéma P2P inconnu doit être refusé")

        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(p2p_clients)")
        }
        assert columns == {"client_id", "player_id", "obsolete_payload"}
    finally:
        connection.close()
