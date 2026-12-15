import sqlite3

from jeuxRPG.multiplayer.account_persistence import SQLiteAccountStore
from jeuxRPG.multiplayer.service import GameService


class RecordingAccountStore:
    def __init__(self, connection):
        self.store = SQLiteAccountStore(connection)
        self.calls = []

    def find_identity(self, token_hash, now):
        self.calls.append("find_identity")
        return self.store.find_identity(token_hash, now)

    def list_characters(self, account_id):
        self.calls.append("list_characters")
        return self.store.list_characters(account_id)

    def find_password_hash(self, username_key):
        self.calls.append("find_password_hash")
        return self.store.find_password_hash(username_key)


def test_account_service_uses_injected_persistence_for_account_reads():
    connection = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    connection.row_factory = sqlite3.Row
    store = RecordingAccountStore(connection)
    game = GameService(connection=connection, account_store=store)
    try:
        created = game.account_login("persisted", "password-12345", signup=True)
        view = game.account_view(created["token"])

        assert view["account"]["id"] == created["account"]["id"]
        assert store.calls.count("find_identity") >= 2
        assert "list_characters" in store.calls

        game.prepare_account_login("persisted", "password-12345")
        assert "find_password_hash" in store.calls
    finally:
        game.close()
