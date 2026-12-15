from typing import Protocol


class ChatPersistencePort(Protocol):
    def list_legacy_global_messages(self) -> list[dict]: ...

    def delete_legacy_global_messages(self) -> None: ...

    def list_group_messages(self, scope: str, session_id: str) -> list[dict]: ...

    def latest_player_message_time(self, player_id: str) -> float | None: ...

    def append_group_message(
        self,
        scope: str,
        session_id: str,
        player_id: str,
        name: str,
        message: str,
        sent: float,
    ) -> None: ...


class SQLiteChatStore:
    def __init__(self, connection):
        self.connection = connection

    def list_legacy_global_messages(self):
        rows = self.connection.execute(
            "SELECT id,scope,player_id,name,message,sent FROM chat WHERE session_id IS NULL"
        ).fetchall()
        return [dict(row) for row in rows]

    def delete_legacy_global_messages(self):
        self.connection.execute("DELETE FROM chat WHERE session_id IS NULL")

    def list_group_messages(self, scope, session_id):
        rows = self.connection.execute(
            """
            SELECT id,name,message FROM (
                SELECT id,name,message FROM chat
                WHERE scope=? AND session_id=?
                ORDER BY id DESC LIMIT 50
            ) ORDER BY id
            """,
            (scope, session_id),
        ).fetchall()
        return [dict(row) for row in rows]

    def latest_player_message_time(self, player_id):
        row = self.connection.execute(
            "SELECT sent FROM chat WHERE player_id=? ORDER BY id DESC LIMIT 1",
            (player_id,),
        ).fetchone()
        return row["sent"] if row is not None else None

    def append_group_message(
        self, scope, session_id, player_id, name, message, sent
    ):
        self.connection.execute(
            """
            INSERT INTO chat(scope,session_id,player_id,name,message,sent)
            VALUES(?,?,?,?,?,?)
            """,
            (scope, session_id, player_id, name, message, sent),
        )
        self.connection.execute(
            """
            DELETE FROM chat
            WHERE scope=? AND session_id=? AND id NOT IN (
                SELECT id FROM chat
                WHERE scope=? AND session_id=?
                ORDER BY id DESC LIMIT 200
            )
            """,
            (scope, session_id, scope, session_id),
        )
