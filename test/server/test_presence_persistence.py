import sqlite3

from jeuxRPG.multiplayer.presence_persistence import SQLitePresenceStore


def test_presence_store_refreshes_only_after_the_configured_interval(tmp_path):
    connection = sqlite3.connect(tmp_path / "presence.sqlite3")
    connection.row_factory = sqlite3.Row
    connection.execute(
        "CREATE TABLE presence(player_id TEXT PRIMARY KEY, seen REAL NOT NULL)"
    )
    store = SQLitePresenceStore(connection)

    store.touch("player-1", 10, 5)
    store.touch("player-1", 14, 5)
    assert (
        connection.execute(
            "SELECT seen FROM presence WHERE player_id='player-1'"
        ).fetchone()["seen"]
        == 10
    )

    store.touch("player-1", 15, 5)
    assert (
        connection.execute(
            "SELECT seen FROM presence WHERE player_id='player-1'"
        ).fetchone()["seen"]
        == 15
    )
    connection.close()


def test_presence_store_lists_only_recent_players_in_the_same_scope(tmp_path):
    connection = sqlite3.connect(tmp_path / "presence-online.sqlite3")
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE players(id TEXT PRIMARY KEY, name TEXT, scope TEXT);
        CREATE TABLE presence(player_id TEXT PRIMARY KEY, seen REAL);
        INSERT INTO players VALUES
            ('a', 'Alice', 'local'),
            ('b', 'Bob', 'local'),
            ('c', 'Chloé', 'other');
        INSERT INTO presence VALUES ('a', 20), ('b', 5), ('c', 20);
        """
    )
    store = SQLitePresenceStore(connection)

    assert store.list_online("local", 10) == [{"id": "a", "name": "Alice"}]
    connection.close()


def test_presence_store_removes_a_disconnected_player(tmp_path):
    connection = sqlite3.connect(tmp_path / "presence-remove.sqlite3")
    connection.row_factory = sqlite3.Row
    connection.execute(
        "CREATE TABLE presence(player_id TEXT PRIMARY KEY, seen REAL NOT NULL)"
    )
    connection.execute("INSERT INTO presence(player_id, seen) VALUES('player-1', 10)")
    store = SQLitePresenceStore(connection)

    store.remove("player-1")

    assert (
        connection.execute(
            "SELECT 1 FROM presence WHERE player_id='player-1'"
        ).fetchone()
        is None
    )
    connection.close()
