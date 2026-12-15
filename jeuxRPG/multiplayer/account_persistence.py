from typing import Protocol


class AccountPersistencePort(Protocol):
    def find_identity(self, token_hash: str, now: float): ...

    def list_characters(self, account_id: str) -> list[dict]: ...

    def find_password_hash(self, username_key: str): ...

    def find_account(self, username_key: str): ...

    def create_account(
        self,
        identifier: str,
        username: str,
        username_key: str,
        password_hash: str,
        created: float,
    ): ...

    def create_session(
        self, token_hash: str, account_id: str, player_id: str | None, expires: float
    ): ...

    def prune_expired_sessions(self, now: float): ...

    def prune_account_sessions(self, account_id: str, limit: int): ...

    def list_sessions(self, account_id: str, now: float): ...

    def find_password_hash_by_account(self, account_id: str): ...

    def update_password_hash(self, account_id: str, password_hash: str): ...

    def revoke_account_sessions(self, account_id: str): ...

    def list_character_ids(self, account_id: str): ...

    def has_character_class(self, account_id: str, class_name: str): ...

    def add_character(self, account_id: str, class_name: str, player_id: str): ...

    def owns_character(self, account_id: str, player_id: str): ...

    def list_session_character_ids(self, account_id: str): ...

    def assign_active_sessions(self, account_id: str, player_id: str, now: float): ...

    def revoke_session(self, token_hash: str): ...

    def has_active_sessions(self, account_id: str, now: float): ...

    def find_player_owner(self, player_id: str): ...

    def list_active_team_accounts(self, team_id: str): ...

    def find_visible_player(self, player_id: str): ...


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

    def find_account(self, username_key):
        return self.db.execute(
            "SELECT * FROM accounts WHERE username_key=?",
            (username_key,),
        ).fetchone()

    def create_account(
        self, identifier, username, username_key, password_hash, created
    ):
        self.db.execute(
            "INSERT INTO accounts VALUES(?,?,?,?,?,?)",
            (identifier, username, username_key, password_hash, 0, created),
        )
        return self.db.execute(
            "SELECT * FROM accounts WHERE id=?",
            (identifier,),
        ).fetchone()

    def create_session(self, token_hash, account_id, player_id, expires):
        self.db.execute(
            "INSERT INTO account_sessions(token_hash,account_id,player_id,expires) VALUES(?,?,?,?)",
            (token_hash, account_id, player_id, expires),
        )

    def prune_expired_sessions(self, now):
        self.db.execute("DELETE FROM account_sessions WHERE expires<=?", (now,))

    def prune_account_sessions(self, account_id, limit):
        self.db.execute(
            "DELETE FROM account_sessions WHERE account_id=? AND token_hash NOT IN "
            "(SELECT token_hash FROM account_sessions WHERE account_id=? ORDER BY expires DESC LIMIT ?)",
            (account_id, account_id, limit),
        )

    def list_sessions(self, account_id, now):
        return self.db.execute(
            "SELECT token_hash,player_id,expires FROM account_sessions "
            "WHERE account_id=? AND expires>? ORDER BY expires DESC",
            (account_id, now),
        ).fetchall()

    def find_password_hash_by_account(self, account_id):
        return self.db.execute(
            "SELECT password_hash FROM accounts WHERE id=?",
            (account_id,),
        ).fetchone()

    def update_password_hash(self, account_id, password_hash):
        self.db.execute(
            "UPDATE accounts SET password_hash=? WHERE id=?",
            (password_hash, account_id),
        )

    def revoke_account_sessions(self, account_id):
        self.db.execute(
            "UPDATE account_sessions SET expires=0 WHERE account_id=?",
            (account_id,),
        )

    def list_character_ids(self, account_id):
        return [
            row[0]
            for row in self.db.execute(
                "SELECT player_id FROM account_characters WHERE account_id=?",
                (account_id,),
            )
        ]

    def has_character_class(self, account_id, class_name):
        return (
            self.db.execute(
                "SELECT 1 FROM account_characters WHERE account_id=? AND class_name=?",
                (account_id, class_name),
            ).fetchone()
            is not None
        )

    def add_character(self, account_id, class_name, player_id):
        self.db.execute(
            "INSERT INTO account_characters VALUES(?,?,?)",
            (account_id, class_name, player_id),
        )

    def owns_character(self, account_id, player_id):
        return (
            self.db.execute(
                "SELECT 1 FROM account_characters WHERE account_id=? AND player_id=?",
                (account_id, player_id),
            ).fetchone()
            is not None
        )

    def list_session_character_ids(self, account_id):
        return [
            row[0]
            for row in self.db.execute(
                "SELECT player_id FROM account_sessions "
                "WHERE account_id=? AND player_id IS NOT NULL",
                (account_id,),
            )
        ]

    def assign_active_sessions(self, account_id, player_id, now):
        self.db.execute(
            "UPDATE account_sessions SET player_id=? WHERE account_id=? AND expires>?",
            (player_id, account_id, now),
        )

    def revoke_session(self, token_hash):
        self.db.execute(
            "UPDATE account_sessions SET expires=0 WHERE token_hash=?",
            (token_hash,),
        )

    def has_active_sessions(self, account_id, now):
        return (
            self.db.execute(
                "SELECT 1 FROM account_sessions WHERE account_id=? AND expires>?",
                (account_id, now),
            ).fetchone()
            is not None
        )

    def find_player_owner(self, player_id):
        return self.db.execute(
            "SELECT account_id FROM account_characters WHERE player_id=?",
            (player_id,),
        ).fetchone()

    def list_active_team_accounts(self, team_id):
        return [
            row[0]
            for row in self.db.execute(
                "SELECT account_id FROM team_members WHERE team_id=? AND active=1",
                (team_id,),
            )
        ]

    def find_visible_player(self, player_id):
        return self.db.execute(
            "SELECT p.id,p.name,p.class_name,c.account_id "
            "FROM players p "
            "LEFT JOIN account_characters c ON c.player_id=p.id "
            "LEFT JOIN account_status a ON a.player_id=p.id "
            "WHERE p.id=? AND COALESCE(a.suspended,0)=0",
            (player_id,),
        ).fetchone()
