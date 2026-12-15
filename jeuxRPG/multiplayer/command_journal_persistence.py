from typing import Protocol

from .command_journal import compact_receipt, decode_receipt, encode_receipt


class CommandJournalPersistencePort(Protocol):
    def prune_expired(self, now: float) -> None: ...

    def find_receipt(self, player_id: str, request_id: str): ...

    def compact_solo_receipts(self) -> None: ...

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

    def compact_solo_receipts(self):
        rows = self.connection.execute(
            "SELECT player_id,request_id,response FROM receipts"
        )
        for player, request, response in rows:
            previous = decode_receipt(response)
            result = compact_receipt(previous)
            if result == previous:
                continue
            encoded = encode_receipt(result)
            if len(encoded) < len(response):
                self.connection.execute(
                    "UPDATE receipts SET response=? WHERE player_id=? AND request_id=?",
                    (encoded, player, request),
                )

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
