import ast
import inspect
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

from jeuxRPG.multiplayer.service import GameService


def test_twenty_identical_commands_are_idempotent(tmp_path):
    game = GameService(tmp_path / "concurrency.sqlite3", random_source=lambda: 0.5)
    try:
        token = game.register("Concurrent", "Knight")["token"]
        request_id = uuid.uuid4().hex
        barrier = threading.Barrier(20)

        def execute(_):
            barrier.wait()
            return game.command(token, request_id, "tutorial")

        with ThreadPoolExecutor(max_workers=20) as pool:
            results = list(pool.map(execute, range(20)))

        assert all(result == results[0] for result in results)
        assert game.db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
        assert game.db.execute("SELECT COUNT(*) FROM tutorials").fetchone()[0] == 1
        assert (
            game.db.execute(
                "SELECT COUNT(*) FROM receipts WHERE request_id=?", (request_id,)
            ).fetchone()[0]
            == 1
        )
    finally:
        game.close()


def test_command_journal_store_owns_receipt_reads_writes_and_expiry(tmp_path):
    from jeuxRPG.multiplayer.command_journal_persistence import (
        SQLiteCommandJournalStore,
    )

    game = GameService(tmp_path / "receipt-store.sqlite3", random_source=lambda: 0.5)
    try:
        game.register("Receipt store", "Knight")
        player_id = game.db.execute("SELECT id FROM players").fetchone()["id"]
        store = SQLiteCommandJournalStore(game.db)
        store.save_receipt(player_id, "request", "fingerprint", '{"ok":true}', 20)
        receipt = store.find_receipt(player_id, "request")

        assert receipt["fingerprint"] == "fingerprint"
        assert receipt["response"] == '{"ok":true}'

        store.prune_expired(19)
        assert store.find_receipt(player_id, "request") is not None

        store.prune_expired(20)
        assert store.find_receipt(player_id, "request") is None
        assert (
            game.db.execute(
                "SELECT 1 FROM receipt_expiry WHERE player_id=? AND request_id='request'",
                (player_id,),
            ).fetchone()
            is None
        )
    finally:
        game.close()


def test_game_service_uses_injected_command_journal_persistence(tmp_path):
    class RecordingJournalStore:
        def __init__(self, connection):
            from jeuxRPG.multiplayer.command_journal_persistence import (
                SQLiteCommandJournalStore,
            )

            self.store = SQLiteCommandJournalStore(connection)
            self.calls = []

        def prune_expired(self, now):
            self.calls.append("prune_expired")
            return self.store.prune_expired(now)

        def find_receipt(self, player_id, request_id):
            self.calls.append("find_receipt")
            return self.store.find_receipt(player_id, request_id)

        def save_receipt(self, *args):
            self.calls.append("save_receipt")
            return self.store.save_receipt(*args)

    connection = sqlite3.connect(
        tmp_path / "injected-receipt-store.sqlite3",
        check_same_thread=False,
        isolation_level=None,
    )
    connection.row_factory = sqlite3.Row
    store = RecordingJournalStore(connection)
    game = GameService(
        connection=connection,
        command_journal_store=store,
        random_source=lambda: 0.5,
        log_directory=tmp_path,
    )
    try:
        token = game.register("Journal port", "Knight")["token"]
        game.command(token, "journal-port-001", "tutorial")

        assert game.command_journal_store is store
        assert store.calls == ["prune_expired", "find_receipt", "save_receipt"]
    finally:
        game.close()


def test_game_service_keeps_sqlite_data_access_outside_orchestration():
    source = inspect.getsource(GameService)
    service = ast.parse(source).body[0]
    violations = []

    for method in service.body:
        if not isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if method.name in {"__init__", "close"}:
            continue
        for node in ast.walk(method):
            if not isinstance(node, ast.Call) or not isinstance(
                node.func, ast.Attribute
            ):
                continue
            target = node.func.value
            if (
                node.func.attr == "execute"
                and isinstance(target, ast.Attribute)
                and target.attr == "db"
                and isinstance(target.value, ast.Name)
                and target.value.id == "self"
            ):
                violations.append((method.name, node.lineno))

    assert not violations
