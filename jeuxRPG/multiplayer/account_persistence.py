from typing import Protocol


class AccountPersistencePort(Protocol):
    def find_identity(self, token_hash: str, now: float): ...

    def list_characters(self, account_id: str) -> list[dict]: ...

    def find_password_hash(self, username_key: str): ...


class SQLiteAccountStore:
    def __init__(self, connection):
        self.db = connection

    def find_identity(self, token_hash, now):
        return self.db.execute(
            """
            SELECT a.id,a.username,a.suspended,s.player_id
            FROM accounts a
            JOIN account_sessions s ON s.account_id=a.id
            WHERE s.token_hash=? AND s.expires>?
            """,
            (token_hash, now),
        ).fetchone()

    def list_characters(self, account_id):
        rows = self.db.execute(
            """
            SELECT p.id,p.name,p.class_name
            FROM account_characters c
            JOIN players p ON p.id=c.player_id
            WHERE c.account_id=?
            ORDER BY p.class_name
            """,
            (account_id,),
        )
        return [dict(row) for row in rows]

    def find_password_hash(self, username_key):
        return self.db.execute(
            "SELECT password_hash FROM accounts WHERE username_key=?",
            (username_key,),
        ).fetchone()
