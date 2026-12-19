import sqlite3

from jeuxRPG.multiplayer.player_persistence import SQLitePlayerStore
from jeuxRPG.multiplayer.service import GameService


def test_sqlite_player_store_persists_and_resolves_player_identities():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(
        """
        CREATE TABLE players (
            id TEXT PRIMARY KEY, token_hash TEXT, scope TEXT, external_id TEXT,
            name TEXT, class_name TEXT, hp INTEGER, damage INTEGER
        );
        CREATE TABLE account_sessions (
            token_hash TEXT PRIMARY KEY, account_id TEXT, player_id TEXT, expires REAL
        );
        CREATE TABLE account_status (player_id TEXT PRIMARY KEY, suspended INTEGER);
        CREATE TABLE account_characters (account_id TEXT, player_id TEXT);
        """
    )
    store = SQLitePlayerStore(db)
    store.create_player(
        "player-1", "hash-1", "discord:1", "123", "Knight", "Knight", 100, 12
    )
    db.execute(
        "INSERT INTO account_sessions VALUES('session-hash','account-1','player-1',9999999999)"
    )
    db.execute("INSERT INTO account_characters VALUES('account-1','player-1')")

    assert store.count_players() == 1
    assert store.find_account_session("session-hash")["player_id"] == "player-1"
    assert store.find_player_by_id("player-1")["name"] == "Knight"
    assert store.find_player_by_token_hash("hash-1")["id"] == "player-1"
    assert store.find_external_player("discord:1", "123")["id"] == "player-1"
    assert store.find_account_id("player-1")["account_id"] == "account-1"
    assert store.has_account_character("player-1")
    assert not store.has_account_character("missing")

    store.rotate_player_token("player-1", "hash-2")
    assert store.find_player_by_token_hash("hash-1") is None
    assert store.find_player_by_token_hash("hash-2")["id"] == "player-1"
    db.close()


class RecordingPlayerStore:
    def __init__(self, connection):
        self.store = SQLitePlayerStore(connection)
        self.calls = []

    def __getattr__(self, name):
        return getattr(self.store, name)

    def count_players(self):
        self.calls.append("count_players")
        return self.store.count_players()

    def create_player(self, *args):
        self.calls.append("create_player")
        return self.store.create_player(*args)

    def find_account_session(self, token_hash):
        self.calls.append("find_account_session")
        return self.store.find_account_session(token_hash)

    def find_player_by_token_hash(self, token_hash):
        self.calls.append("find_player_by_token_hash")
        return self.store.find_player_by_token_hash(token_hash)


def test_game_service_uses_an_injected_player_persistence_port(tmp_path):
    connection = sqlite3.connect(":memory:", isolation_level=None)
    connection.row_factory = sqlite3.Row
    store = RecordingPlayerStore(connection)
    service = GameService(
        connection=connection,
        player_store=store,
        log_directory=tmp_path,
    )
    try:
        player = service.register("Injected player", "Knight")
        authenticated = service._authenticate(player["token"])

        assert authenticated["id"] == player["player"]["id"]
        assert service.player_store is store
        assert "count_players" in store.calls
        assert "create_player" in store.calls
        assert "find_account_session" in store.calls
        assert "find_player_by_token_hash" in store.calls
    finally:
        service.close()
