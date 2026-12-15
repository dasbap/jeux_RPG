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

    def find_team(self, account_id: str): ...

    def find_guild(self, account_id: str): ...

    def list_friendships(self, account_id: str): ...

    def find_active_account(self, account_id: str): ...

    def list_team_invitations(self, account_id: str, now: float): ...

    def list_team_members(self, team_id: str): ...

    def list_character_summaries(self, account_id: str): ...

    def list_guild_invitations(self, account_id: str, now: float): ...

    def list_guild_members(self, guild_id: str): ...

    def find_active_account_by_username(self, username_key: str): ...

    def list_active_team_character_ids(self, team_id: str): ...

    def find_friendship(self, first_id: str, second_id: str): ...

    def count_friendships(self, account_id: str) -> int: ...

    def create_friend_request(
        self, first_id: str, second_id: str, requester: str
    ): ...

    def accept_friendship(self, first_id: str, second_id: str): ...

    def remove_friendship(self, first_id: str, second_id: str): ...

    def create_team(self, team_id: str, owner_id: str, joined: float): ...

    def count_active_team_members(self, team_id: str) -> int: ...

    def replace_pending_team_invitation(self, sender: str, recipient: str): ...

    def create_team_invitation(
        self, invite_id: str, team_id: str, sender: str, recipient: str, expires: float
    ): ...

    def find_team_invitation(self, invite_id: str, recipient: str, now: float): ...

    def is_active_team_member(self, account_id: str, team_id: str) -> bool: ...

    def add_team_member(self, account_id: str, team_id: str, joined: float): ...

    def set_team_invitation_status(self, invite_id: str, status: str): ...

    def deactivate_team_member(self, account_id: str): ...

    def find_next_team_owner(self, team_id: str): ...

    def update_team_owner(self, team_id: str, account_id: str): ...

    def create_guild(self, guild_id: str, name: str, owner_id: str, created: float): ...

    def count_guild_members(self, guild_id: str) -> int: ...

    def replace_pending_guild_invitation(self, guild_id: str, recipient: str): ...

    def create_guild_invitation(
        self, invite_id: str, guild_id: str, sender: str, recipient: str, expires: float
    ): ...

    def find_guild_invitation(self, invite_id: str, recipient: str, now: float): ...

    def guild_exists(self, guild_id: str) -> bool: ...

    def add_guild_member(self, account_id: str, guild_id: str, joined: float): ...

    def set_guild_invitation_status(self, invite_id: str, status: str): ...

    def is_guild_member(self, guild_id: str, account_id: str) -> bool: ...

    def remove_guild_member(self, account_id: str): ...

    def cancel_guild_invitations_for_recipient(self, recipient: str): ...

    def find_next_guild_owner(self, guild_id: str): ...

    def demote_guild_members(self, guild_id: str): ...

    def promote_guild_owner(self, account_id: str): ...

    def update_guild_owner(self, guild_id: str, account_id: str): ...

    def cancel_guild_invitations(self, guild_id: str): ...

    def delete_guild(self, guild_id: str): ...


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

    def find_team(self, account_id):
        return self.db.execute(
            "SELECT t.* FROM teams t "
            "JOIN team_members m ON m.team_id=t.id "
            "WHERE m.account_id=? AND m.active=1",
            (account_id,),
        ).fetchone()

    def find_guild(self, account_id):
        return self.db.execute(
            "SELECT g.*,m.role,m.joined FROM guilds g "
            "JOIN guild_members m ON m.guild_id=g.id "
            "WHERE m.account_id=?",
            (account_id,),
        ).fetchone()

    def list_friendships(self, account_id):
        return self.db.execute(
            "SELECT * FROM friendships "
            "WHERE (first_id=? OR second_id=?) "
            "AND status IN ('pending','accepted')",
            (account_id, account_id),
        ).fetchall()

    def find_active_account(self, account_id):
        return self.db.execute(
            "SELECT id,username FROM accounts WHERE id=? AND suspended=0",
            (account_id,),
        ).fetchone()

    def list_team_invitations(self, account_id, now):
        return self.db.execute(
            "SELECT i.id,i.team_id,a.username FROM team_invites i "
            "JOIN accounts a ON a.id=i.sender "
            "WHERE i.recipient=? AND i.status='pending' AND i.expires>?",
            (account_id, now),
        ).fetchall()

    def list_team_members(self, team_id):
        return self.db.execute(
            "SELECT a.id,a.username FROM team_members m "
            "JOIN accounts a ON a.id=m.account_id "
            "WHERE m.team_id=? AND m.active=1 ORDER BY m.joined",
            (team_id,),
        ).fetchall()

    def list_character_summaries(self, account_id):
        return self.db.execute(
            "SELECT p.id,p.name FROM players p "
            "JOIN account_characters c ON c.player_id=p.id "
            "WHERE c.account_id=?",
            (account_id,),
        ).fetchall()

    def list_guild_invitations(self, account_id, now):
        return self.db.execute(
            "SELECT i.id,i.guild_id,g.name,a.username FROM guild_invites i "
            "JOIN guilds g ON g.id=i.guild_id "
            "JOIN accounts a ON a.id=i.sender "
            "WHERE i.recipient=? AND i.status='pending' AND i.expires>?",
            (account_id, now),
        ).fetchall()

    def list_guild_members(self, guild_id):
        return self.db.execute(
            "SELECT a.id,a.username,m.role,m.joined FROM guild_members m "
            "JOIN accounts a ON a.id=m.account_id "
            "WHERE m.guild_id=? "
            "ORDER BY CASE m.role WHEN 'owner' THEN 0 ELSE 1 END,m.joined",
            (guild_id,),
        ).fetchall()

    def find_active_account_by_username(self, username_key):
        return self.db.execute(
            "SELECT id FROM accounts WHERE username_key=? AND suspended=0",
            (username_key,),
        ).fetchone()

    def list_active_team_character_ids(self, team_id):
        return [
            row[0]
            for row in self.db.execute(
                "SELECT c.player_id FROM account_characters c "
                "JOIN team_members m ON m.account_id=c.account_id "
                "WHERE m.team_id=? AND m.active=1",
                (team_id,),
            )
        ]

    def find_friendship(self, first_id, second_id):
        return self.db.execute(
            "SELECT * FROM friendships WHERE first_id=? AND second_id=?",
            (first_id, second_id),
        ).fetchone()

    def count_friendships(self, account_id):
        return self.db.execute(
            "SELECT COUNT(*) FROM friendships "
            "WHERE (first_id=? OR second_id=?) "
            "AND status IN ('pending','accepted')",
            (account_id, account_id),
        ).fetchone()[0]

    def create_friend_request(self, first_id, second_id, requester):
        self.db.execute(
            "INSERT INTO friendships VALUES(?,?,?,'pending') "
            "ON CONFLICT(first_id,second_id) DO UPDATE "
            "SET requester=excluded.requester,status='pending'",
            (first_id, second_id, requester),
        )

    def accept_friendship(self, first_id, second_id):
        self.db.execute(
            "UPDATE friendships SET status='accepted' "
            "WHERE first_id=? AND second_id=?",
            (first_id, second_id),
        )

    def remove_friendship(self, first_id, second_id):
        self.db.execute(
            "UPDATE friendships SET status='removed' "
            "WHERE first_id=? AND second_id=?",
            (first_id, second_id),
        )

    def create_team(self, team_id, owner_id, joined):
        self.db.execute(
            "INSERT INTO teams VALUES(?,?)",
            (team_id, owner_id),
        )
        self.add_team_member(owner_id, team_id, joined)

    def count_active_team_members(self, team_id):
        return self.db.execute(
            "SELECT COUNT(*) FROM team_members WHERE team_id=? AND active=1",
            (team_id,),
        ).fetchone()[0]

    def replace_pending_team_invitation(self, sender, recipient):
        self.db.execute(
            "UPDATE team_invites SET status='replaced' "
            "WHERE sender=? AND recipient=? AND status='pending'",
            (sender, recipient),
        )

    def create_team_invitation(self, invite_id, team_id, sender, recipient, expires):
        self.db.execute(
            "INSERT INTO team_invites VALUES(?,?,?,?,'pending',?)",
            (invite_id, team_id, sender, recipient, expires),
        )

    def find_team_invitation(self, invite_id, recipient, now):
        return self.db.execute(
            "SELECT * FROM team_invites "
            "WHERE id=? AND recipient=? AND status='pending' AND expires>?",
            (invite_id, recipient, now),
        ).fetchone()

    def is_active_team_member(self, account_id, team_id):
        return (
            self.db.execute(
                "SELECT 1 FROM team_members "
                "WHERE account_id=? AND team_id=? AND active=1",
                (account_id, team_id),
            ).fetchone()
            is not None
        )

    def add_team_member(self, account_id, team_id, joined):
        self.db.execute(
            "INSERT INTO team_members VALUES(?,?,1,?) "
            "ON CONFLICT(account_id) DO UPDATE SET "
            "team_id=excluded.team_id,active=1,joined=excluded.joined",
            (account_id, team_id, joined),
        )

    def set_team_invitation_status(self, invite_id, status):
        self.db.execute(
            "UPDATE team_invites SET status=? WHERE id=?",
            (status, invite_id),
        )

    def deactivate_team_member(self, account_id):
        self.db.execute(
            "UPDATE team_members SET active=0 WHERE account_id=?",
            (account_id,),
        )

    def find_next_team_owner(self, team_id):
        return self.db.execute(
            "SELECT account_id FROM team_members "
            "WHERE team_id=? AND active=1 ORDER BY joined LIMIT 1",
            (team_id,),
        ).fetchone()

    def update_team_owner(self, team_id, account_id):
        self.db.execute(
            "UPDATE teams SET owner=? WHERE id=?",
            (account_id, team_id),
        )

    def create_guild(self, guild_id, name, owner_id, created):
        self.db.execute(
            "INSERT INTO guilds VALUES(?,?,?,?,?)",
            (guild_id, name, name.casefold(), owner_id, created),
        )
        self.db.execute(
            "INSERT INTO guild_members VALUES(?,?,'owner',?)",
            (owner_id, guild_id, created),
        )

    def count_guild_members(self, guild_id):
        return self.db.execute(
            "SELECT COUNT(*) FROM guild_members WHERE guild_id=?",
            (guild_id,),
        ).fetchone()[0]

    def replace_pending_guild_invitation(self, guild_id, recipient):
        self.db.execute(
            "UPDATE guild_invites SET status='replaced' "
            "WHERE guild_id=? AND recipient=? AND status='pending'",
            (guild_id, recipient),
        )

    def create_guild_invitation(self, invite_id, guild_id, sender, recipient, expires):
        self.db.execute(
            "INSERT INTO guild_invites VALUES(?,?,?,?,'pending',?)",
            (invite_id, guild_id, sender, recipient, expires),
        )

    def find_guild_invitation(self, invite_id, recipient, now):
        return self.db.execute(
            "SELECT * FROM guild_invites "
            "WHERE id=? AND recipient=? AND status='pending' AND expires>?",
            (invite_id, recipient, now),
        ).fetchone()

    def guild_exists(self, guild_id):
        return (
            self.db.execute(
                "SELECT 1 FROM guilds WHERE id=?",
                (guild_id,),
            ).fetchone()
            is not None
        )

    def add_guild_member(self, account_id, guild_id, joined):
        self.db.execute(
            "INSERT INTO guild_members VALUES(?,?,'member',?)",
            (account_id, guild_id, joined),
        )

    def set_guild_invitation_status(self, invite_id, status):
        self.db.execute(
            "UPDATE guild_invites SET status=? WHERE id=?",
            (status, invite_id),
        )

    def is_guild_member(self, guild_id, account_id):
        return (
            self.db.execute(
                "SELECT 1 FROM guild_members WHERE guild_id=? AND account_id=?",
                (guild_id, account_id),
            ).fetchone()
            is not None
        )

    def remove_guild_member(self, account_id):
        self.db.execute(
            "DELETE FROM guild_members WHERE account_id=?",
            (account_id,),
        )

    def cancel_guild_invitations_for_recipient(self, recipient):
        self.db.execute(
            "UPDATE guild_invites SET status='cancelled' "
            "WHERE recipient=? AND status='pending'",
            (recipient,),
        )

    def find_next_guild_owner(self, guild_id):
        return self.db.execute(
            "SELECT account_id FROM guild_members "
            "WHERE guild_id=? ORDER BY joined LIMIT 1",
            (guild_id,),
        ).fetchone()

    def demote_guild_members(self, guild_id):
        self.db.execute(
            "UPDATE guild_members SET role='member' WHERE guild_id=?",
            (guild_id,),
        )

    def promote_guild_owner(self, account_id):
        self.db.execute(
            "UPDATE guild_members SET role='owner' WHERE account_id=?",
            (account_id,),
        )

    def update_guild_owner(self, guild_id, account_id):
        self.db.execute(
            "UPDATE guilds SET owner=? WHERE id=?",
            (account_id, guild_id),
        )

    def cancel_guild_invitations(self, guild_id):
        self.db.execute(
            "UPDATE guild_invites SET status='cancelled' "
            "WHERE guild_id=? AND status='pending'",
            (guild_id,),
        )

    def delete_guild(self, guild_id):
        self.db.execute("DELETE FROM guilds WHERE id=?", (guild_id,))
