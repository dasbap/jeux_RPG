from typing import Protocol


class WorldPersistencePort(Protocol):
    def load(self, realm: int) -> str | None: ...

    def save(self, realm: int, raw: str) -> None: ...


class SQLiteWorldStore:
    def __init__(self, connection):
        self.connection = connection

    def load(self, realm):
        row = self.connection.execute(
            "SELECT value FROM meta WHERE key=?",
            (f"world_life:{realm}",),
        ).fetchone()
        return None if row is None else row["value"]

    def save(self, realm, raw):
        if not self.connection.in_transaction:
            raise RuntimeError("Le monde doit être sauvegardé dans une transaction")
        self.connection.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (f"world_life:{realm}", raw),
        )
