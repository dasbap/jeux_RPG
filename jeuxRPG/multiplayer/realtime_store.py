import io
import json
import sqlite3
import time
from copy import deepcopy

from .d1_client import D1Client
from .local_state import PresenceRegistry
from .protocol_types import PendingBatch, RuntimeMessage, RuntimeResponse
from .runtime_configuration import account_auth_required
from .schema import initialize
from .serverless import Application, RemoteGameService
from .storage_configuration import database_backend
from .turso import TursoConnection
from .world import zone_of

SOCIAL_TABLES = (
    "accounts",
    "account_characters",
    "account_sessions",
    "friendships",
    "teams",
    "team_members",
    "team_invites",
    "guilds",
    "guild_members",
    "guild_invites",
)
TABLES = (
    "meta",
    "accounts",
    "players",
    "account_characters",
    "account_sessions",
    "friendships",
    "teams",
    "team_members",
    "team_invites",
    "guilds",
    "guild_members",
    "guild_invites",
    "account_status",
    "sessions",
    "members",
    "tutorials",
    "events",
    "receipts",
    "receipt_expiry",
    "admin_audit",
    "p2p_signals",
)
KEYS = {
    "accounts": ("id",),
    "account_characters": ("account_id", "class_name"),
    "account_sessions": ("token_hash",),
    "friendships": ("first_id", "second_id"),
    "teams": ("id",),
    "team_members": ("account_id",),
    "team_invites": ("id",),
    "guilds": ("id",),
    "guild_members": ("account_id",),
    "guild_invites": ("id",),
    "meta": ("key",),
    "players": ("id",),
    "account_status": ("player_id",),
    "sessions": ("id",),
    "members": ("session_id", "player_id"),
    "tutorials": ("session_id",),
    "events": ("id",),
    "receipts": ("player_id", "request_id"),
    "receipt_expiry": ("player_id", "request_id"),
    "admin_audit": ("id",),
    "p2p_signals": ("id",),
}


def progress_signature(party):
    quests = {
        key: {"status": value.get("status"), "progress": value.get("progress", 0)}
        for key, value in sorted(party.get("custom_quests", {}).items())
    }
    value = {
        "inventory": party.get("inventory"),
        "known_equipment": party.get("known_equipment"),
        "bank_accounts": party.get("bank_accounts"),
        "bank_permissions": party.get("bank_permissions"),
        "bestiary_notes": party.get("bestiary_notes"),
        "cartography": party.get("cartography"),
        "bags": party.get("bags"),
        "equipment": party.get("equipment"),
        "characters": {
            key: [value.get("name"), value.get("level"), value.get("exp")]
            for key, value in party.get("characters", {}).items()
        },
        "quests": [party.get("quest"), quests],
        "endgame": party.get("endgame", {}),
        "narrative": party.get("narrative_state", {}),
        "social_memory": party.get("social_memory", {}),
        "npc_notes": party.get("npc_notes", {}),
        "kill_experience": party.get("kill_experience", {}),
        "zone": zone_of(party.get("position")) or zone_of(party.get("field_map")),
        "checkpoint": party.get("autosave_checkpoint"),
        "simulation_rng": party.get("_simulation_rng"),
        "spawn_sequence": party.get("spawn_sequence", 0),
    }
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class MemoryService(RemoteGameService):
    def tick(self, session_id=None):
        if session_id is None:
            players = (
                None
                if self.legacy_auth
                else {
                    key
                    for key, value in self.runtime_presence.items()
                    if time.time() - value["seen"] < 60
                }
            )
            super().tick(prepare_views=False, active_players=players)

    def close(self):
        pass


class RuntimeStore:
    def __init__(self, environment, durable=None, clock=None):
        self.environment = environment
        self.db = sqlite3.connect(
            ":memory:", check_same_thread=False, isolation_level=None
        )
        self.db.row_factory = sqlite3.Row
        initialize(self.db)
        self.db.execute("PRAGMA foreign_keys=ON")
        if durable:
            for table in TABLES:
                for row in durable.get(table, []):
                    columns = list(row)
                    self.db.execute(
                        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
                        tuple(row.values()),
                    )
        self.db.execute(
            "INSERT OR IGNORE INTO receipt_expiry SELECT player_id,request_id,strftime('%s','now')+900 FROM receipts"
        )
        self.service = MemoryService(
            connection=self.db,
            log_directory="-",
            clock=clock,
            presence_registry=PresenceRegistry(),
            living_world=environment.get("RPG_LIVING_WORLD") == "1",
            world_speed=float(environment.get("RPG_WORLD_SPEED", "1")),
            world_seed=environment.get("RPG_WORLD_SEED", "jeux-rpg-living-world-v1"),
        )
        self.service.legacy_auth = not account_auth_required(environment)
        self.service.realm_count = max(
            1, min(3, int(environment.get("RPG_RUNTIME_REALMS", "1")))
        )
        self.app = Application(lambda: self.service, environment)
        self.durable = {table: self.rows(table) for table in TABLES}
        self.journal_rows = {
            table: {
                (row["player_id"], row["request_id"]): row
                for row in self.durable[table]
            }
            for table in ("receipts", "receipt_expiry")
        }
        self.db.execute(
            "CREATE TEMP TABLE journal_changes(table_name TEXT, player_id TEXT, request_id TEXT, PRIMARY KEY(table_name,player_id,request_id))"
        )
        for table in self.journal_rows:
            for operation in ("INSERT", "UPDATE", "DELETE"):
                source = "OLD" if operation == "DELETE" else "NEW"
                self.db.execute(
                    f"CREATE TEMP TRIGGER track_{table}_{operation} AFTER {operation} ON main.{table} BEGIN INSERT OR IGNORE INTO journal_changes VALUES ('{table}', {source}.player_id, {source}.request_id); END"
                )
        self.signatures = self.session_signatures()
        self.pending = {}
        self.due = None
        self.save_count = 0
        self.schema_ready = False
        self.last_save_error = False
        self.observed_changes = self.db.total_changes

    @classmethod
    def load(cls, environment, fence=None):
        if database_backend(environment) == "d1":
            if fence is None:
                raise RuntimeError("Un fence est requis pour charger depuis D1")
            client = D1Client(environment)
            client.health()
            return cls(environment, client.load_snapshot(fence))
        connection = TursoConnection(
            environment["TURSO_DATABASE_URL"], environment["TURSO_AUTH_TOKEN"]
        )
        try:
            initialize(connection)
            reset = False
            if environment.get("RPG_RESET_TEST_PLAYERS") == "1" and not environment.get(
                "VERCEL"
            ):
                from .account_rollout import reset_test_players

                reset = reset_test_players(connection)
            if fence is not None:
                current = connection.execute_many(
                    [
                        ("BEGIN IMMEDIATE", ()),
                        ("SELECT value FROM meta WHERE key='runtime_fence'", ()),
                    ]
                )[-1].fetchone()
                if current and int(current[0]) > fence:
                    raise RuntimeError("Moteur remplacé")
                connection.execute(
                    "INSERT INTO meta VALUES('runtime_fence',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (str(fence),),
                )
            else:
                connection.execute("BEGIN")
            results = connection.execute_many(
                [(f"SELECT * FROM {table}", ()) for table in TABLES] + [("COMMIT", ())]
            )[:-1]
            store = cls(
                environment,
                {
                    table: [dict(row) for row in rows]
                    for table, rows in zip(TABLES, results, strict=True)
                },
            )
            store.reset_performed = reset
            return store
        finally:
            connection.close()

    def rows(self, table, session_id=None):
        if session_id is not None:
            column = "id" if table == "sessions" else "session_id"
            return [
                dict(row)
                for row in self.db.execute(
                    f"SELECT * FROM {table} WHERE {column}=?", (session_id,)
                )
            ]
        return [dict(row) for row in self.db.execute(f"SELECT * FROM {table}")]

    def session_signatures(self, only=None):
        result = {}
        parameters = tuple(only) if only is not None else ()
        if only is not None and not parameters:
            return result
        query = "SELECT s.id,s.state,t.data FROM sessions s LEFT JOIN tutorials t ON t.session_id=s.id"
        if only is not None:
            query += " WHERE s.id IN (" + ",".join("?" for _ in parameters) + ")"
        for row in self.db.execute(query, parameters):
            members = tuple(
                item[0]
                for item in self.db.execute(
                    "SELECT player_id FROM members WHERE session_id=? ORDER BY player_id",
                    (row["id"],),
                )
            )
            result[row["id"]] = (
                members,
                bool(row["data"]),
                progress_signature(json.loads(row["data"])) if row["data"] else None,
            )
        return result

    def capture(self, now=None, dirty_only=False):
        now = time.monotonic() if now is None else now
        old_world = {
            row["key"]: row
            for row in self.durable["meta"]
            if row["key"].startswith("world_life:")
        }
        for raw in self.db.execute(
            "SELECT key,value FROM meta WHERE substr(key,1,11)='world_life:'"
        ):
            row = dict(raw)
            if old_world.get(row["key"]) != row:
                self.pending[("meta", (row["key"],))] = row
                old_world[row["key"]] = row
        self.durable["meta"] = [
            row
            for row in self.durable["meta"]
            if not row["key"].startswith("world_life:")
        ] + list(old_world.values())
        social_tables = SOCIAL_TABLES if self.service.persistent_social_changed else ()
        self.service.persistent_social_changed = False
        changed_journals = set()
        for table, player_id, request_id in self.db.execute(
            "SELECT * FROM journal_changes"
        ).fetchall():
            key = (player_id, request_id)
            row = self.db.execute(
                f"SELECT * FROM {table} WHERE player_id=? AND request_id=?", key
            ).fetchone()
            current = dict(row) if row is not None else None
            if self.journal_rows[table].get(key) != current:
                self.pending[(table, key)] = current
                if current is None:
                    self.journal_rows[table].pop(key, None)
                else:
                    self.journal_rows[table][key] = current
                changed_journals.add(table)
        self.db.execute("DELETE FROM journal_changes")
        for table in changed_journals:
            self.durable[table] = list(self.journal_rows[table].values())
        for table in (
            "players",
            "account_status",
            "admin_audit",
            "p2p_signals",
            *social_tables,
        ):
            old = {
                tuple(row[key] for key in KEYS[table]): row
                for row in self.durable[table]
            }
            current = self.rows(table)
            current_keys = {
                tuple(row[value] for value in KEYS[table]) for row in current
            }
            for key in old.keys() - current_keys:
                self.pending[(table, key)] = None
                del old[key]
            for row in current:
                key = tuple(row[value] for value in KEYS[table])
                if old.get(key) != row:
                    self.pending[(table, key)] = row
                    old[key] = row
            self.durable[table] = list(old.values())
        dirty_sessions = set(self.service.dirty_sessions) if dirty_only else None
        checkpoint_sessions = set(self.service.checkpoint_sessions)
        updates = self.session_signatures(dirty_sessions)
        self.service.dirty_sessions.clear()
        self.service.checkpoint_sessions.clear()
        signatures = {**self.signatures, **updates} if dirty_only else updates
        for session_id, signature in signatures.items():
            signature_changed = self.signatures.get(session_id) != signature
            if not signature_changed and (
                (dirty_sessions is None or session_id not in dirty_sessions)
                and session_id not in checkpoint_sessions
            ):
                continue
            for table in ("sessions", "members", "tutorials", "events"):
                if (
                    table == "tutorials"
                    and not signature_changed
                    and session_id not in checkpoint_sessions
                ):
                    continue
                old = {
                    tuple(row[key] for key in KEYS[table]): row
                    for row in self.durable[table]
                }
                for row in self.rows(table, session_id):
                    key = tuple(row[value] for value in KEYS[table])
                    if old.get(key) != row:
                        self.pending[(table, key)] = row
                    old[key] = row
                self.durable[table] = list(old.values())
        self.signatures = signatures
        if self.pending and (
            self.due is None or signatures != getattr(self, "captured_signatures", None)
        ):
            self.captured_signatures = dict(signatures)
            self.durable["meta"] = self.rows("meta")
            for row in self.durable["meta"]:
                self.pending[("meta", (row["key"],))] = row
            if self.due is None:
                self.due = now + 5
        self.observed_changes = self.db.total_changes

    @staticmethod
    def runtime_capacity():
        from .content import DATA

        return DATA["gameplay"]["rules"]["social"]["realm_capacity"]

    def request(self, message: RuntimeMessage, prepared_login=None) -> RuntimeResponse:
        with self.service._lock:
            if (
                self.db.total_changes != self.observed_changes
                and not self.service.dirty_sessions
                and not self.service.persistent_social_changed
            ):
                self.capture()
            raw = (
                json.dumps(message.get("body")).encode()
                if message.get("body") is not None
                else b""
            )
            path, _, query = message["path"].partition("?")
            environment = {
                "PATH_INFO": path,
                "QUERY_STRING": query,
                "REQUEST_METHOD": message.get("method", "GET"),
                "HTTP_HOST": message["host"],
                "REMOTE_ADDR": message["peer"],
                "wsgi.url_scheme": message.get("scheme", "https"),
                "wsgi.input": io.BytesIO(raw),
                "CONTENT_TYPE": "application/json",
                "CONTENT_LENGTH": str(len(raw)),
            }
            for key, value in message.get("headers", {}).items():
                environment["HTTP_" + key.upper().replace("-", "_")] = value
            environment["rpg.prepared_login"] = prepared_login
            result = {}

            def start(status, headers):
                result.update(status=int(status.split()[0]), headers=dict(headers))

            body = b"".join(self.app(environment, start))
            result["body"] = (
                json.loads(body)
                if result["headers"]["Content-Type"].startswith("application/json")
                else body.decode()
            )
            result["headers"]["X-RPG-Runtime"] = "memory"
            if (
                self.environment.get("RPG_RESET_TEST_PLAYERS") == "1"
                and self.db.execute(
                    "SELECT 1 FROM meta WHERE key='test_players_reset_accounts_v1' AND value='done'"
                ).fetchone()
            ):
                result["headers"]["X-RPG-Legacy-Tests-Reset"] = "1"
            self.capture(dirty_only=True)
            if path == "/api/state" and result["status"] == 200:
                result["headers"]["X-RPG-Save-Pending"] = "1" if self.pending else "0"
                result["headers"]["X-RPG-Save-Count"] = str(self.save_count)
            return result

    def tick(self):
        if (
            self.db.total_changes != self.observed_changes
            and not self.service.dirty_sessions
            and not self.service.persistent_social_changed
        ):
            self.capture()
        self.service.tick()
        self.capture(dirty_only=True)

    def snapshot(self):
        return json.dumps(self.durable, separators=(",", ":"))

    def restore_simulation_snapshot(self, payload):
        from .simulation_snapshot import decode_snapshot

        envelope = decode_snapshot(payload)
        session_id = envelope["session_id"]
        state = envelope["state"]
        session = state.get("session")
        members = state.get("members")
        party = state.get("party")
        world_life = state.get("world_life")
        if (
            not isinstance(session, dict)
            or session.get("id") != session_id
            or session.get("revision") != envelope["revision"]
            or not isinstance(members, list)
            or not isinstance(party, dict)
            or not isinstance(world_life, list)
        ):
            raise ValueError("État de snapshot incomplet")
        rng_state = party.get("_simulation_rng")
        if rng_state is not None:
            from .simulation_rng import SimulationRNG

            SimulationRNG.from_state(rng_state, session_id)
        spawn_sequence = party.get("spawn_sequence", 0)
        if type(spawn_sequence) is not int or spawn_sequence < 0:
            raise ValueError("Compteur de génération du snapshot invalide")
        snapshot_members = sorted(
            member.get("player_id")
            for member in members
            if isinstance(member, dict) and isinstance(member.get("player_id"), str)
        )
        if len(snapshot_members) != len(members):
            raise ValueError("Liste de membres invalide")
        world_rows = {}
        for row in world_life:
            if (
                not isinstance(row, dict)
                or not isinstance(row.get("key"), str)
                or not row["key"].startswith("world_life:")
                or not isinstance(row.get("value"), str)
                or row["key"] in world_rows
            ):
                raise ValueError("État du monde persistant invalide")
            world_rows[row["key"]] = row["value"]
        with self.service._transaction():
            current = self.db.execute(
                "SELECT owner,revision FROM sessions WHERE id=?", (session_id,)
            ).fetchone()
            if current is None:
                raise KeyError(session_id)
            if current["owner"] != session.get("owner"):
                raise ValueError("Le propriétaire de session ne correspond pas")
            if current["revision"] > envelope["revision"]:
                raise ValueError("Le snapshot est plus ancien que la session courante")
            current_game_time = self.db.execute(
                "SELECT value FROM meta WHERE key='last_game'"
            ).fetchone()
            if (
                current_game_time is not None
                and float(current_game_time["value"]) > envelope["game_time"]
            ):
                raise ValueError(
                    "Le snapshot est plus ancien que l'horloge de simulation"
                )
            current_members = sorted(
                row["player_id"]
                for row in self.db.execute(
                    "SELECT player_id FROM members WHERE session_id=?",
                    (session_id,),
                )
            )
            if current_members != snapshot_members:
                raise ValueError("Les membres de session ne correspondent pas")
            current_world_life = {
                row["key"]: row["value"]
                for row in self.db.execute(
                    "SELECT key,value FROM meta WHERE substr(key,1,11)='world_life:'"
                )
            }
            if current_world_life != world_rows:
                raise ValueError("Le monde persistant a changé depuis le snapshot")
            if (
                self.db.execute(
                    "SELECT 1 FROM tutorials WHERE session_id=?", (session_id,)
                ).fetchone()
                is None
            ):
                raise ValueError("L'agrégat d'aventure est absent")
            self.db.execute(
                "UPDATE sessions SET state=?,deadline=?,revision=?,winner=? WHERE id=?",
                (
                    session["state"],
                    session["deadline"],
                    envelope["revision"],
                    session["winner"],
                    session_id,
                ),
            )
            self.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (json.dumps(party), session_id),
            )
            self.db.execute(
                "INSERT INTO meta(key,value) VALUES('epoch_wall',?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(time.time()),),
            )
            self.db.execute(
                "INSERT INTO meta(key,value) VALUES('epoch_game',?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(envelope["game_time"]),),
            )
            self.db.execute(
                "INSERT INTO meta(key,value) VALUES('last_game',?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(envelope["game_time"]),),
            )
            self.service.dirty_sessions.add(session_id)
        restore_clock = getattr(self.service.clock, "restore", None)
        if callable(restore_clock):
            restore_clock(envelope["game_time"])
        self.service._last_game = envelope["game_time"]
        self.signatures.pop(session_id, None)
        self.capture()
        return envelope["revision"]

    def simulation_snapshot(self, session_id):
        session = self.db.execute(
            "SELECT * FROM sessions WHERE id=?", (session_id,)
        ).fetchone()
        tutorial_row = self.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
        ).fetchone()
        if session is None or tutorial_row is None:
            raise KeyError(session_id)
        members = [
            dict(row)
            for row in self.db.execute(
                "SELECT * FROM members WHERE session_id=? ORDER BY player_id",
                (session_id,),
            )
        ]
        world_life = [
            dict(row)
            for row in self.db.execute(
                "SELECT key,value FROM meta WHERE substr(key,1,11)='world_life:' ORDER BY key"
            )
        ]
        from .simulation_snapshot import encode_snapshot

        state = {
            "session": dict(session),
            "members": members,
            "party": json.loads(tutorial_row["data"]),
            "world_life": world_life,
        }
        return encode_snapshot(
            session_id,
            session["revision"],
            self.service._now(persist=False),
            state,
        )

    def pending_batch(self) -> PendingBatch:
        return deepcopy(self.pending)

    def persist(self, fence: int, batch: PendingBatch) -> None:
        if database_backend(self.environment) == "d1":
            D1Client(self.environment).persist_checkpoint(fence, batch)
            return
        connection = TursoConnection(
            self.environment["TURSO_DATABASE_URL"], self.environment["TURSO_AUTH_TOKEN"]
        )
        try:
            if not self.schema_ready:
                initialize(connection)
                self.schema_ready = True
            current = connection.execute_many(
                [
                    ("BEGIN IMMEDIATE", ()),
                    ("SELECT value FROM meta WHERE key='runtime_fence'", ()),
                ]
            )[-1].fetchone()
            if current and int(current[0]) > fence:
                raise RuntimeError("Moteur remplacé")
            statements = [
                (
                    "INSERT INTO meta VALUES('runtime_fence',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (str(fence),),
                )
            ]
            for table in TABLES:
                for (target, key), row in batch.items():
                    if (
                        target != table
                        or table == "meta"
                        and row
                        and row["key"] == "runtime_fence"
                    ):
                        continue
                    if row is None:
                        where = " AND ".join(f"{column}=?" for column in KEYS[table])
                        statements.append((f"DELETE FROM {table} WHERE {where}", key))
                        continue
                    columns = list(row)
                    updates = ",".join(
                        f"{column}=excluded.{column}"
                        for column in columns
                        if column not in KEYS[table]
                    )
                    statements.append(
                        (
                            f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)}) ON CONFLICT({','.join(KEYS[table])}) DO UPDATE SET {updates}",
                            tuple(row.values()),
                        )
                    )
            statements.append(("COMMIT", ()))
            connection.execute_many(statements)
        finally:
            connection.close()

    def saved(self, batch: PendingBatch) -> None:
        for key, value in batch.items():
            if key in self.pending and self.pending[key] == value:
                del self.pending[key]
        self.due = time.monotonic() + 5 if self.pending else None
        self.save_count += 1
        self.last_save_error = False

    def close(self):
        RemoteGameService.close(self.service)
