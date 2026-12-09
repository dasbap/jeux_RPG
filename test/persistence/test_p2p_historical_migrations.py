import sqlite3

import pytest

from jeuxRPG.multiplayer import schema


@pytest.mark.parametrize("historical_version", (1, 2, 3))
def test_historical_database_migrates_without_losing_p2p_recovery_data(
    historical_version,
):
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(
            (schema.MIGRATIONS / "0001_initial.sql").read_text(encoding="utf-8")
        )
        schema.current_version(connection)
        connection.execute("UPDATE schema_version SET version=1")
        connection.execute(
            "INSERT INTO players VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("player-1", "token-hash", "local", None, "Joueur", "Knight", 100, 10),
        )
        connection.execute(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "session-1",
                "local",
                "player-1",
                "invite-hash",
                "running",
                7,
                9999999999,
                None,
                1.0,
            ),
        )
        connection.execute(
            "INSERT INTO events(session_id, game_time, message) VALUES (?, ?, ?)",
            ("session-1", 12.5, "Événement historique"),
        )
        connection.execute(
            "INSERT INTO receipts VALUES (?, ?, ?, ?)",
            ("player-1", "request-0001", "fingerprint", '{"revision":7}'),
        )
        connection.commit()

        for version in range(2, historical_version + 1):
            path = next(schema.MIGRATIONS.glob(f"{version:04d}_*.sql"))
            connection.executescript(path.read_text(encoding="utf-8"))
            connection.execute("UPDATE schema_version SET version=?", (version,))
            connection.commit()

        assert schema.initialize(connection) == 4
        assert schema.validate_schema(connection) is True
        assert connection.execute(
            "SELECT revision, state FROM sessions WHERE id='session-1'"
        ).fetchone() == (7, "running")
        assert connection.execute(
            "SELECT response FROM receipts WHERE request_id='request-0001'"
        ).fetchone() == ('{"revision":7}',)
        assert connection.execute(
            "SELECT message, sequence, tick, event_type FROM events WHERE session_id='session-1'"
        ).fetchone() == ("Événement historique", 1, 0, "message")
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM receipt_expiry WHERE request_id='request-0001'"
            ).fetchone()[0]
            == 1
        )
        assert schema.initialize(connection) == 4
    finally:
        connection.close()
