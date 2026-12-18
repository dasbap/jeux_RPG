import sqlite3

from jeuxRPG.multiplayer.schema import (
    MIGRATIONS,
    current_version,
    initialize,
    validate_schema,
)


def test_initialize_schema_is_versioned_and_idempotent():
    connection = sqlite3.connect(":memory:")
    try:
        assert initialize(connection) == 5
        assert current_version(connection) == 5
        assert validate_schema(connection) is True
        assert (
            connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='p2p_signals'"
            ).fetchone()
            is not None
        )
        assert initialize(connection) == 5
        assert current_version(connection) == 5
    finally:
        connection.close()


def test_initialize_adopts_unversioned_legacy_database():
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute(
            "CREATE TABLE players (id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, scope TEXT NOT NULL, external_id TEXT, name TEXT NOT NULL, class_name TEXT NOT NULL, hp INTEGER NOT NULL, damage INTEGER NOT NULL, UNIQUE(scope, external_id))"
        )
        connection.commit()
        assert initialize(connection) == 5
        assert current_version(connection) == 5
        assert validate_schema(connection) is True
    finally:
        connection.close()


def test_receipt_migration_preserves_legacy_response_and_is_idempotent():
    connection = sqlite3.connect(":memory:")
    connection.executescript((MIGRATIONS / "0001_initial.sql").read_text())
    current_version(connection)
    connection.execute("UPDATE schema_version SET version=1")
    connection.execute(
        "INSERT INTO players VALUES ('p','token','local',NULL,'Joueur','Knight',100,10)"
    )
    connection.execute("INSERT INTO receipts VALUES ('p','r','fingerprint','{}')")
    connection.commit()
    assert initialize(connection) == 5
    assert connection.execute("SELECT response FROM receipts").fetchone()[0] == "{}"
    expiry = connection.execute("SELECT expires FROM receipt_expiry").fetchone()[0]
    assert initialize(connection) == 5
    assert (
        connection.execute("SELECT expires FROM receipt_expiry").fetchone()[0] == expiry
    )
    connection.close()


def test_simulation_event_migration_backfills_session_sequences():
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript((MIGRATIONS / "0001_initial.sql").read_text())
        current_version(connection)
        connection.execute("UPDATE schema_version SET version=1")
        connection.executemany(
            "INSERT INTO events(session_id, game_time, message) VALUES (?, ?, ?)",
            [
                ("session-a", 1.0, "Premier"),
                ("session-a", 2.0, "Second"),
                ("session-b", 3.0, "Autre session"),
            ],
        )
        connection.commit()

        assert initialize(connection) == 5
        events = connection.execute(
            "SELECT session_id, sequence, tick, event_type FROM events ORDER BY id"
        ).fetchall()
        assert events == [
            ("session-a", 1, 0, "message"),
            ("session-a", 2, 0, "message"),
            ("session-b", 1, 0, "message"),
        ]
        assert initialize(connection) == 5
    finally:
        connection.close()


def test_failed_migration_rolls_back_schema_changes_and_version(tmp_path, monkeypatch):
    from jeuxRPG.multiplayer import schema

    migration = tmp_path / "0001_initial.sql"
    migration.write_text(
        "CREATE TABLE migration_probe (id INTEGER PRIMARY KEY);\n"
        "INVALID MIGRATION STATEMENT;\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(schema, "MIGRATIONS", tmp_path)
    connection = sqlite3.connect(":memory:")
    try:
        try:
            initialize(connection)
        except sqlite3.OperationalError as error:
            assert "syntax" in str(error).lower()
        else:
            raise AssertionError("Une migration invalide doit échouer.")

        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert "migration_probe" not in tables
        assert current_version(connection) == 0
        assert connection.in_transaction is False
    finally:
        connection.close()
