import sqlite3

from jeuxRPG.multiplayer.account_persistence import SQLiteAccountStore
from jeuxRPG.multiplayer.service import GameService
from jeuxRPG.multiplayer.simulation_persistence import SQLiteSimulationStore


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

    def __getattr__(self, name):
        method = getattr(self.store, name)
        if not callable(method):
            return method

        def record(*args, **kwargs):
            self.calls.append(name)
            return method(*args, **kwargs)

        return record


def test_account_service_uses_injected_persistence_for_account_reads():
    connection = sqlite3.connect(
        ":memory:", check_same_thread=False, isolation_level=None
    )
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
        assert "find_account" in store.calls
        assert "create_account" in store.calls
        assert "create_session" in store.calls
        assert "prune_expired_sessions" in store.calls
        assert "prune_account_sessions" in store.calls

        sessions = game.account_sessions(created["token"])["sessions"]
        assert len(sessions) == 1
        assert sessions[0]["current"] is True
        assert "list_sessions" in store.calls

        game.account_logout(created["token"])
        assert "revoke_session" in store.calls
        assert "has_active_sessions" in store.calls
    finally:
        game.close()

class RecordingSimulationStore:
    def __init__(self, connection):
        self.store = SQLiteSimulationStore(connection)
        self.calls = []

    def __getattr__(self, name):
        method = getattr(self.store, name)
        if not callable(method):
            return method

        def record(*args, **kwargs):
            self.calls.append(name)
            return method(*args, **kwargs)

        return record


def test_character_location_loads_tutorial_through_simulation_persistence(tmp_path):
    connection = sqlite3.connect(
        ":memory:", check_same_thread=False, isolation_level=None
    )
    connection.row_factory = sqlite3.Row
    store = RecordingSimulationStore(connection)
    game = GameService(
        connection=connection,
        simulation_store=store,
        log_directory=tmp_path,
    )
    try:
        player = game.register("Location persistence", "Knight")
        location = game._character_location(player["player"]["id"])

        assert location["mode"] == "lobby"
        assert location["location"] == "Choix du tutoriel"
        assert "load_latest_tutorial_for_player" in store.calls
    finally:
        game.close()


def test_account_store_reads_world_presence_relationships(tmp_path):
    connection = sqlite3.connect(tmp_path / "account-presence.sqlite3")
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE players(id TEXT PRIMARY KEY, name TEXT, class_name TEXT);
        CREATE TABLE account_characters(account_id TEXT, player_id TEXT);
        CREATE TABLE account_status(player_id TEXT PRIMARY KEY, suspended INTEGER);
        CREATE TABLE team_members(team_id TEXT, account_id TEXT, active INTEGER);
        INSERT INTO players VALUES('player-1', 'Knight', 'Knight');
        INSERT INTO account_characters VALUES('account-1', 'player-1');
        INSERT INTO account_status VALUES('player-1', 0);
        INSERT INTO team_members VALUES
            ('team-1', 'account-1', 1),
            ('team-1', 'account-2', 0),
            ('team-1', 'account-3', 1);
        """
    )
    store = SQLiteAccountStore(connection)

    assert store.find_player_owner("player-1")["account_id"] == "account-1"
    assert store.list_active_team_accounts("team-1") == ["account-1", "account-3"]
    assert store.find_visible_player("player-1")["name"] == "Knight"
    connection.execute(
        "UPDATE account_status SET suspended=1 WHERE player_id='player-1'"
    )
    assert store.find_visible_player("player-1") is None
    connection.close()


def test_social_view_reads_through_injected_account_persistence():
    connection = sqlite3.connect(
        ":memory:", check_same_thread=False, isolation_level=None
    )
    connection.row_factory = sqlite3.Row
    store = RecordingAccountStore(connection)
    game = GameService(connection=connection, account_store=store)
    try:
        account = game.account_login(
            "socialport", "password-12345", signup=True
        )
        view = game.social_view(account["token"])

        assert view["friends"] == []
        assert view["requests"] == []
        assert view["team"] is None
        assert view["guild"] is None
        assert "find_team" in store.calls
        assert "find_guild" in store.calls
        assert "list_friendships" in store.calls
        assert "list_team_invitations" in store.calls
        assert "list_guild_invitations" in store.calls
    finally:
        game.close()


def test_friendship_rules_use_injected_account_persistence():
    connection = sqlite3.connect(
        ":memory:", check_same_thread=False, isolation_level=None
    )
    connection.row_factory = sqlite3.Row
    store = RecordingAccountStore(connection)
    game = GameService(connection=connection, account_store=store)
    try:
        alice = game.account_login("friendalice", "password-12345", signup=True)
        bob = game.account_login("friendbob", "password-12345", signup=True)

        game.social_action(alice["token"], "friend_add", {"username": "friendbob"})
        assert "find_friendship" in store.calls
        assert "count_friendships" in store.calls
        assert "create_friend_request" in store.calls
        assert game.social_view(bob["token"])["requests"][0]["incoming"] is True

        game.social_action(
            bob["token"],
            "friend_accept",
            {"account_id": alice["account"]["id"]},
        )
        assert "accept_friendship" in store.calls
        game.social_action(
            alice["token"],
            "friend_remove",
            {"account_id": bob["account"]["id"]},
        )
        assert "remove_friendship" in store.calls
    finally:
        game.close()



def test_team_membership_writes_use_injected_account_persistence():
    connection = sqlite3.connect(
        ":memory:", check_same_thread=False, isolation_level=None
    )
    connection.row_factory = sqlite3.Row
    store = RecordingAccountStore(connection)
    game = GameService(connection=connection, account_store=store)
    try:
        alice = game.account_login("teama", "password-12345", signup=True)
        bob = game.account_login("teamb", "password-12345", signup=True)

        game.social_action(alice["token"], "team_invite", {"username": "teamb"})
        invitation = game.social_view(bob["token"])["invitations"][0]
        game.social_action(
            bob["token"], "team_accept", {"invite_id": invitation["id"]}
        )
        game.social_action(alice["token"], "team_leave", {})

        team = game.social_view(bob["token"])["team"]
        assert team["owner"] == bob["account"]["id"]
        assert "create_team" in store.calls
        assert "count_active_team_members" in store.calls
        assert "replace_pending_team_invitation" in store.calls
        assert "create_team_invitation" in store.calls
        assert "find_team_invitation" in store.calls
        assert "is_active_team_member" in store.calls
        assert "add_team_member" in store.calls
        assert "set_team_invitation_status" in store.calls
        assert "deactivate_team_member" in store.calls
        assert "find_next_team_owner" in store.calls
        assert "update_team_owner" in store.calls
    finally:
        game.close()



def test_guild_membership_writes_use_injected_account_persistence():
    connection = sqlite3.connect(
        ":memory:", check_same_thread=False, isolation_level=None
    )
    connection.row_factory = sqlite3.Row
    store = RecordingAccountStore(connection)
    game = GameService(connection=connection, account_store=store)
    try:
        alice = game.account_login("guilda", "password-12345", signup=True)
        bob = game.account_login("guildb", "password-12345", signup=True)

        game.social_action(alice["token"], "guild_create", {"name": "Persistants"})
        game.social_action(
            alice["token"], "guild_invite", {"username": "guildb"}
        )
        invitation = game.social_view(bob["token"])["guild_invitations"][0]
        game.social_action(
            bob["token"], "guild_accept", {"invite_id": invitation["id"]}
        )
        game.social_action(
            alice["token"],
            "guild_kick",
            {"account_id": bob["account"]["id"]},
        )
        game.social_action(
            alice["token"], "guild_invite", {"username": "guildb"}
        )
        invitation = game.social_view(bob["token"])["guild_invitations"][0]
        game.social_action(
            bob["token"], "guild_accept", {"invite_id": invitation["id"]}
        )
        game.social_action(alice["token"], "guild_leave", {})

        assert game.social_view(bob["token"])["guild"]["owner"] == bob["account"]["id"]
        for name in (
            "create_guild",
            "count_guild_members",
            "replace_pending_guild_invitation",
            "create_guild_invitation",
            "find_guild_invitation",
            "guild_exists",
            "add_guild_member",
            "set_guild_invitation_status",
            "is_guild_member",
            "remove_guild_member",
            "cancel_guild_invitations_for_recipient",
            "find_next_guild_owner",
            "demote_guild_members",
            "promote_guild_owner",
            "update_guild_owner",
        ):
            assert name in store.calls
    finally:
        game.close()
