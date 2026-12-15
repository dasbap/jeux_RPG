from typing import Protocol


class CommandJournalPersistencePort(Protocol):
    def prune_expired(self, now: float) -> None: ...

    def find_receipt(self, player_id: str, request_id: str): ...

    def save_receipt(
        self,
        player_id: str,
        request_id: str,
        fingerprint: str,
        response: str,
        expires: float,
    ) -> None: ...


class SQLiteCommandJournalStore:
    def __init__(self, connection):
        self.connection = connection

    def prune_expired(self, now):
        self.connection.execute(
            "DELETE FROM receipts WHERE (player_id,request_id) IN "
            "(SELECT player_id,request_id FROM receipt_expiry WHERE expires<=?)",
            (now,),
        )
        self.connection.execute("DELETE FROM receipt_expiry WHERE expires<=?", (now,))

    def find_receipt(self, player_id, request_id):
        return self.connection.execute(
            "SELECT * FROM receipts WHERE player_id=? AND request_id=?",
            (player_id, request_id),
        ).fetchone()

    def save_receipt(self, player_id, request_id, fingerprint, response, expires):
        self.connection.execute(
            "INSERT INTO receipts VALUES (?, ?, ?, ?)",
            (player_id, request_id, fingerprint, response),
        )
        self.connection.execute(
            "INSERT INTO receipt_expiry VALUES(?,?,?)",
            (player_id, request_id, expires),
        )
