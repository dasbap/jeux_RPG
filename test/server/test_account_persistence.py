import sqlite3

from jeuxRPG.multiplayer.account_persistence import SQLiteAccountStore
from jeuxRPG.multiplayer.service import GameService
from jeuxRPG.multiplayer.simulation_persistence import SQLiteSimulationStore


class RecordingAccountStore:
    def __init__(self, connection):
        self.store = SQLiteAccountStore(connection)
        self.calls = []

    def find_identity(self, token_hash, now):
        self.calls.append("find_identity")
        return self.store.find_identity(token_hash, now)

    def list_characters(self, account_id):
        self.calls.append("list_characters")
        return self.store.list_characters(account_id)

    def find_password_hash(self, username_key):
        self.calls.append("find_password_hash")
        return self.store.find_password_hash(username_key)

    def __getattr__(self, name):
        method = getattr(self.store, name)
        if not callable(method):
            return method

        def record(*args, **kwargs):
            self.calls.append(name)
            return method(*args, **kwargs)

        return record


def test_account_service_uses_injected_persistence_for_account_reads():
    connection = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    connection.row_factory = sqlite3.Row
    store = RecordingAccountStore(connection)
    game = GameService(connection=connection, account_store=store)
    try:
        created = game.account_login("persisted", "password-12345", signup=True)
        view = game.account_view(created["token"])

        assert view["account"]["id"] == created["account"]["id"]
        assert store.calls.count("find_identity") >= 2
        assert "list_characters" in store.calls

        game.prepare_account_login("persisted", "password-12345")
        assert "find_password_hash" in store.calls
        assert "find_account" in store.calls
        assert "create_account" in store.calls
        assert "create_session" in store.calls
        assert "prune_expired_sessions" in store.calls
        assert "prune_account_sessions" in store.calls

        sessions = game.account_sessions(created["token"])["sessions"]
        assert len(sessions) == 1
        assert sessions[0]["current"] is True
        assert "list_sessions" in store.calls

        game.account_logout(created["token"])
        assert "revoke_session" in store.calls
        assert "has_active_sessions" in store.calls
    finally:
        game.close()



class RecordingSimulationStore:
    def __init__(self, connection):
        self.store = SQLiteSimulationStore(connection)
        self.calls = []

    def __getattr__(self, name):
        method = getattr(self.store, name)
        if not callable(method):
            return method

        def record(*args, **kwargs):
            self.calls.append(name)
            return method(*args, **kwargs)

        return record


def test_character_location_loads_tutorial_through_simulation_persistence(tmp_path):
    connection = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    connection.row_factory = sqlite3.Row
    store = RecordingSimulationStore(connection)
    game = GameService(
        connection=connection,
        simulation_store=store,
        log_directory=tmp_path,
    )
    try:
        player = game.register("Location persistence", "Knight")
        location = game._character_location(player["player"]["id"])

        assert location["mode"] == "lobby"
        assert location["location"] == "Choix du tutoriel"
        assert "load_latest_tutorial_for_player" in store.calls
    finally:
        game.close()
