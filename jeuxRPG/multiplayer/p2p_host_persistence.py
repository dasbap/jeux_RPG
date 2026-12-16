from typing import Protocol

import sqlite3


SQLiteDatabaseError = sqlite3.DatabaseError


def open_p2p_host_database(database_path):
    connection = sqlite3.connect(
        database_path,
        isolation_level=None,
        check_same_thread=False,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA journal_mode=DELETE")
    connection.execute("PRAGMA synchronous=FULL")
    return connection


class P2PHostPersistencePort(Protocol):
    def ensure_schema(self) -> None: ...

    def find(self, client_id: str) -> dict | None: ...

    def create(
        self,
        client_id: str,
        player_id: str,
        resume_token_hash: str,
        expires_at: float,
        created_at: float,
    ) -> None: ...

    def update_player_token(self, player_id: str, token_hash: str) -> bool: ...

    def rotate(
        self,
        client_id: str,
        expected_resume_token_hash: str,
        resume_token_hash: str,
        expires_at: float,
    ) -> bool: ...

    def revoke(self, client_id: str, player_token_hash: str) -> bool: ...


class SQLiteP2PHostStore:
    def __init__(self, connection):
        self.connection = connection

    def ensure_schema(self):
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS p2p_clients (
                client_id TEXT PRIMARY KEY,
                player_id TEXT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
                resume_token_hash TEXT NOT NULL,
                expires_at REAL NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            )
            """
        )

    def find(self, client_id):
        row = self.connection.execute(
            """
            SELECT player_id, resume_token_hash, expires_at, revoked
            FROM p2p_clients WHERE client_id=?
            """,
            (client_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def create(self, client_id, player_id, resume_token_hash, expires_at, created_at):
        self.connection.execute(
            """
            INSERT INTO p2p_clients
                (client_id, player_id, resume_token_hash, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (client_id, player_id, resume_token_hash, expires_at, created_at),
        )

    def update_player_token(self, player_id, token_hash):
        cursor = self.connection.execute(
            "UPDATE players SET token_hash=? WHERE id=?",
            (token_hash, player_id),
        )
        return cursor.rowcount == 1

    def rotate(
        self, client_id, expected_resume_token_hash, resume_token_hash, expires_at
    ):
        cursor = self.connection.execute(
            """
            UPDATE p2p_clients
            SET resume_token_hash=?, expires_at=?, revoked=0
            WHERE client_id=? AND resume_token_hash=? AND revoked=0
            """,
            (resume_token_hash, expires_at, client_id, expected_resume_token_hash),
        )
        return cursor.rowcount == 1

    def revoke(self, client_id, player_token_hash):
        client = self.find(client_id)
        if client is None:
            return False
        if not self.update_player_token(client["player_id"], player_token_hash):
            return False
        cursor = self.connection.execute(
            "UPDATE p2p_clients SET revoked=1 WHERE client_id=?",
            (client_id,),
        )
        return cursor.rowcount == 1
