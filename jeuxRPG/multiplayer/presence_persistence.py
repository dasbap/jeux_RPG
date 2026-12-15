from typing import Protocol


class PresencePersistencePort(Protocol):
    def touch(self, player_id: str, now: float, refresh_interval: float) -> None: ...

    def list_online(self, scope: str, since: float) -> list[dict]: ...

    def remove(self, player_id: str) -> None: ...


class SQLitePresenceStore:
    def __init__(self, connection):
        self.connection = connection

    def touch(self, player_id, now, refresh_interval):
        row = self.connection.execute(
            "SELECT seen FROM presence WHERE player_id=?",
            (player_id,),
        ).fetchone()
        if row is None or now - row["seen"] >= refresh_interval:
            self.connection.execute(
                "INSERT INTO presence(player_id, seen) VALUES(?, ?) "
                "ON CONFLICT(player_id) DO UPDATE SET seen=excluded.seen",
                (player_id, now),
            )

    def list_online(self, scope, since):
        rows = self.connection.execute(
            "SELECT p.id, p.name FROM players p "
            "JOIN presence o ON o.player_id=p.id "
            "WHERE p.scope=? AND o.seen>=? ORDER BY p.name",
            (scope, since),
        ).fetchall()
        return [dict(row) for row in rows]

    def remove(self, player_id):
        self.connection.execute(
            "DELETE FROM presence WHERE player_id=?",
            (player_id,),
        )
