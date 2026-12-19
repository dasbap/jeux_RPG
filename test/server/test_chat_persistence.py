import sqlite3

from jeuxRPG.multiplayer.chat_persistence import SQLiteChatStore


def make_store():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE chat (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scope TEXT NOT NULL,
            session_id TEXT,
            player_id TEXT NOT NULL,
            name TEXT NOT NULL,
            message TEXT NOT NULL,
            sent REAL NOT NULL
        )
        """
    )
    return connection, SQLiteChatStore(connection)


def test_group_history_is_scoped_and_keeps_latest_fifty():
    connection, store = make_store()
    try:
        for index in range(60):
            store.append_group_message(
                "local", "session-a", "player-a", "Alice", str(index), index
            )
        store.append_group_message(
            "local", "session-b", "player-b", "Bob", "private", 61
        )

        history = store.list_group_messages("local", "session-a")

        assert len(history) == 50
        assert history[0]["message"] == "10"
        assert history[-1]["message"] == "59"
        assert (
            store.list_group_messages("local", "session-b")[0]["message"] == "private"
        )
        assert store.list_group_messages("discord:1", "session-a") == []
    finally:
        connection.close()


def test_group_history_retention_is_limited_to_two_hundred_messages():
    connection, store = make_store()
    try:
        for index in range(205):
            store.append_group_message(
                "local", "session-a", "player-a", "Alice", str(index), index
            )

        history = store.list_group_messages("local", "session-a")

        assert len(history) == 50
        assert history[0]["message"] == "155"
        assert history[-1]["message"] == "204"
        assert connection.execute("SELECT COUNT(*) FROM chat").fetchone()[0] == 200
    finally:
        connection.close()


def test_latest_player_message_time_is_independent_of_group_scope():
    connection, store = make_store()
    try:
        store.append_group_message(
            "local", "session-a", "player-a", "Alice", "first", 10
        )
        store.append_group_message(
            "local", "session-b", "player-a", "Alice", "second", 20
        )

        assert store.latest_player_message_time("player-a") == 20
        assert store.latest_player_message_time("player-b") is None
    finally:
        connection.close()


def test_legacy_global_chat_migration_reads_and_deletes_only_global_rows():
    connection, store = make_store()
    try:
        store.append_group_message(
            "local", "session-a", "player-a", "Alice", "group", 10
        )
        connection.execute(
            """
            INSERT INTO chat(scope,session_id,player_id,name,message,sent)
            VALUES('local',NULL,'player-b','Bob','legacy',11)
            """
        )

        legacy = store.list_legacy_global_messages()
        store.delete_legacy_global_messages()

        assert [row["message"] for row in legacy] == ["legacy"]
        assert [
            row["message"] for row in store.list_group_messages("local", "session-a")
        ] == ["group"]
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM chat WHERE session_id IS NULL"
            ).fetchone()[0]
            == 0
        )
    finally:
        connection.close()
