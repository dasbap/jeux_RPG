import math
import re
import sqlite3
import typing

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


class P2PHostPersistencePort(typing.Protocol):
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
                resume_token_hash TEXT NOT NULL CHECK (length(resume_token_hash) = 64),
                expires_at REAL NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0 CHECK (revoked IN (0, 1)),
                created_at REAL NOT NULL
            )
            """
        )
        columns = {
            row["name"]: row["type"].upper()
            for row in self.connection.execute("PRAGMA table_info(p2p_clients)")
        }
        expected = {
            "client_id": "TEXT",
            "player_id": "TEXT",
            "resume_token_hash": "TEXT",
            "expires_at": "REAL",
            "revoked": "INTEGER",
            "created_at": "REAL",
        }
        if columns != expected:
            raise ValueError("Schéma de persistance P2P inconnu ou incompatible")
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS p2p_tutorial_versions (
                session_id TEXT PRIMARY KEY
                    REFERENCES tutorials(session_id) ON DELETE CASCADE,
                format_version INTEGER NOT NULL CHECK (format_version >= 0)
            )
            """
        )
        version_columns = {
            row["name"]: row["type"].upper()
            for row in self.connection.execute(
                "PRAGMA table_info(p2p_tutorial_versions)"
            )
        }
        if version_columns != {"session_id": "TEXT", "format_version": "INTEGER"}:
            raise ValueError("Schéma de versionnement des snapshots P2P incompatible")

    @staticmethod
    def _valid_hash(value):
        return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)

    @staticmethod
    def _valid_timestamp(value):
        return type(value) in (int, float) and math.isfinite(value) and value > 0

    def find(self, client_id):
        row = self.connection.execute(
            """
            SELECT client_id, player_id, resume_token_hash, expires_at, revoked, created_at
            FROM p2p_clients WHERE client_id=?
            """,
            (client_id,),
        ).fetchone()
        if row is None:
            return None
        client = dict(row)
        if (
            client["client_id"] != client_id
            or not isinstance(client["player_id"], str)
            or not client["player_id"]
            or not self._valid_hash(client["resume_token_hash"])
            or not self._valid_timestamp(client["expires_at"])
            or not self._valid_timestamp(client["created_at"])
            or type(client["revoked"]) is not int
            or client["revoked"] not in (0, 1)
        ):
            raise ValueError("Enregistrement de client P2P corrompu ou incomplet")
        return {
            key: client[key]
            for key in ("player_id", "resume_token_hash", "expires_at", "revoked")
        }

    def create(self, client_id, player_id, resume_token_hash, expires_at, created_at):
        if (
            not isinstance(client_id, str)
            or not client_id
            or not isinstance(player_id, str)
            or not player_id
            or not self._valid_hash(resume_token_hash)
            or not self._valid_timestamp(expires_at)
            or not self._valid_timestamp(created_at)
        ):
            raise ValueError("Enregistrement de client P2P invalide")
        self.connection.execute(
            """
            INSERT INTO p2p_clients
                (client_id, player_id, resume_token_hash, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (client_id, player_id, resume_token_hash, expires_at, created_at),
        )

    def update_player_token(self, player_id, token_hash):
        if (
            not isinstance(player_id, str)
            or not player_id
            or not self._valid_hash(token_hash)
        ):
            raise ValueError("Jeton interne P2P invalide")
        cursor = self.connection.execute(
            "UPDATE players SET token_hash=? WHERE id=?",
            (token_hash, player_id),
        )
        return cursor.rowcount == 1

    def rotate(
        self, client_id, expected_resume_token_hash, resume_token_hash, expires_at
    ):
        if (
            not isinstance(client_id, str)
            or not client_id
            or not self._valid_hash(expected_resume_token_hash)
            or not self._valid_hash(resume_token_hash)
            or not self._valid_timestamp(expires_at)
        ):
            raise ValueError("Rotation de jeton P2P invalide")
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
        if not isinstance(player_token_hash, str) or not self._valid_hash(
            player_token_hash
        ):
            raise ValueError("Révocation P2P invalide")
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
