import json
import sqlite3
import time
from urllib.parse import urlsplit

from .catalogue import catalogue
from .command_journal_persistence import SQLiteCommandJournalStore
from .local_state import PresenceRegistry
from .schema import initialize as initialize_schema
from .service import GameError, GameService

MAX_SAVE_BYTES = 32 * 1024 * 1024
# Older clients could retain large freelists in otherwise small local saves.
MAX_RECOVERY_BYTES = 256 * 1024 * 1024


class SoloGame:
    def __init__(self, saved=None):
        self.db = sqlite3.connect(
            ":memory:", isolation_level=None, check_same_thread=False
        )
        self.db.row_factory = sqlite3.Row
        self.command_journal_store = SQLiteCommandJournalStore(self.db)
        try:
            self._initialize(saved)
        except BaseException:
            self.db.close()
            raise

    def _initialize(self, saved):
        if saved is not None:
            if not 0 < len(saved) <= MAX_RECOVERY_BYTES:
                raise ValueError("Taille de sauvegarde solo invalide (maximum 32 Mo).")
            self.db.deserialize(bytes(saved))
            if self.db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("Sauvegarde solo endommagée.")
            tables = {
                row[0] for row in self.db.execute("SELECT name FROM sqlite_master")
            }
            if not {"browser_characters", "browser_settings", "players"} <= tables:
                raise ValueError("Ce fichier n'est pas une sauvegarde solo.")
            if self.db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("Relations de sauvegarde solo invalides.")
            initialize_schema(self.db)
            self._compact()
            if self._database_bytes() > MAX_SAVE_BYTES:
                raise ValueError(
                    "Sauvegarde trop volumineuse après compactage (maximum 32 Mo)."
                )
        self.service = GameService(
            connection=self.db,
            log_directory="-",
            presence_registry=PresenceRegistry(),
            living_world=True,
            compact_receipts=True,
            command_journal_store=self.command_journal_store,
            allow_unlisted_world_catalog=True,
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS browser_characters(player_id TEXT PRIMARY KEY, token TEXT NOT NULL)"
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS browser_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )

    def selected_token(self):
        row = self.db.execute(
            "SELECT value FROM browser_settings WHERE key='selected'"
        ).fetchone()
        return row[0] if row else ""

    def characters(self):
        rows = self.db.execute(
            "SELECT p.id,p.name,p.class_name,c.token FROM browser_characters c JOIN players p ON p.id=c.player_id ORDER BY p.name,p.id"
        ).fetchall()
        token = self.selected_token()
        selected = next((row["id"] for row in rows if row["token"] == token), None)
        return {
            "account": {"id": "browser-solo", "username": "Solo sur cet appareil"},
            "characters": [
                {"id": row["id"], "name": row["name"], "class_name": row["class_name"]}
                for row in rows
            ],
            "selected": selected,
            "token": token,
        }

    def choose(self, body):
        action = body.get("action")
        if action == "create":
            if self.db.execute(
                "SELECT 1 FROM browser_characters c JOIN players p ON p.id=c.player_id WHERE p.class_name=?",
                (body.get("class_name"),),
            ).fetchone():
                raise GameError(
                    "character_exists",
                    "Vous avez déjà un personnage solo de cette classe.",
                )
            result = self.service.register(body.get("name"), body.get("class_name"))
            token = result["token"]
            self.db.execute(
                "INSERT INTO browser_characters VALUES(?,?)",
                (result["player"]["id"], token),
            )
        elif action == "select":
            row = self.db.execute(
                "SELECT token FROM browser_characters WHERE player_id=?",
                (body.get("player_id"),),
            ).fetchone()
            if row is None:
                raise GameError("not_found", "Personnage solo introuvable.", 404)
            token = row[0]
        elif action == "delete":
            player_id = body.get("player_id")
            row = self.db.execute(
                "SELECT token FROM browser_characters WHERE player_id=?",
                (player_id,),
            ).fetchone()
            if row is None:
                raise GameError("not_found", "Personnage solo introuvable.", 404)
            deleted_token = row[0]
            selected_token = self.selected_token()
            session_ids = [
                item[0]
                for item in self.db.execute(
                    "SELECT id FROM sessions WHERE owner=? UNION SELECT session_id FROM members WHERE player_id=?",
                    (player_id, player_id),
                )
            ]
            self.db.execute("BEGIN IMMEDIATE")
            try:
                for session_id in session_ids:
                    self.db.execute(
                        "DELETE FROM events WHERE session_id=?", (session_id,)
                    )
                    self.db.execute(
                        "DELETE FROM tutorials WHERE session_id=?", (session_id,)
                    )
                    self.db.execute(
                        "DELETE FROM members WHERE session_id=?", (session_id,)
                    )
                    self.db.execute("DELETE FROM sessions WHERE id=?", (session_id,))
                    self.service.dirty_sessions.discard(session_id)
                    self.service.checkpoint_sessions.discard(session_id)
                    self.service.rallies.pop(session_id, None)
                for table in (
                    "receipts",
                    "presence",
                    "chat_streams",
                    "chat",
                    "account_status",
                    "admin_audit",
                ):
                    self.db.execute(
                        f"DELETE FROM {table} WHERE player_id=?", (player_id,)
                    )
                self.db.execute(
                    "DELETE FROM browser_characters WHERE player_id=?", (player_id,)
                )
                self.db.execute("DELETE FROM players WHERE id=?", (player_id,))
                if selected_token == deleted_token:
                    self.db.execute("DELETE FROM browser_settings WHERE key='selected'")
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.service.location_cache.pop(player_id, None)
            return self.characters()
        else:
            raise GameError("invalid_action", "Choix de personnage invalide.")
        self.db.execute(
            "INSERT INTO browser_settings VALUES('selected',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (token,),
        )
        return self.characters()

    def dispatch(self, path, body=None, token=""):
        path = urlsplit(path).path
        if path == "/api/classes":
            return catalogue()
        if path == "/api/account/me":
            return self.characters()
        if path == "/api/account/character":
            return self.choose(body or {})
        if path == "/api/account/logout":
            self.db.execute("DELETE FROM browser_settings WHERE key='selected'")
            return {"ok": True}
        if not token or token != self.selected_token():
            raise GameError("unauthorized", "Choisissez votre personnage solo.", 401)
        player = self.service._authenticate(token)
        active = self.service._active(player["id"])
        if active:
            self.service.tick(active["id"])
        if path == "/api/state":
            return self.service.state(token)
        if path.startswith("/api/sessions/"):
            return self.service.state(token, session_id=path.rsplit("/", 1)[-1])[
                "session"
            ]
        if path == "/api/commands":
            body = body or {}
            if body.get("action") in ("create", "join", "start", "attack"):
                raise GameError(
                    "online_required", "Cette action est disponible en mode en ligne."
                )
            result = self.service.command(
                token,
                body.get("request_id"),
                body.get("action"),
                **body.get("params", {}),
            )
            if result.get("session", {}).get("acknowledged"):
                # A replay must not repeat the command. Rehydrate its public view
                # from the current authoritative state rather than persisting it.
                result = {
                    **result,
                    "session": self.service.state(
                        token, session_id=result["session"]["id"]
                    ),
                }
            return result
        raise GameError(
            "online_required", "Cette fonction est disponible en mode en ligne.", 404
        )

    def request(self, message):
        try:
            payload = self.dispatch(
                message["path"], message.get("body"), message.get("token", "")
            )
            return json.dumps({"status": 200, "body": payload}, ensure_ascii=False)
        except GameError as error:
            return json.dumps(
                {
                    "status": error.status,
                    "body": {"error": error.code, "message": str(error)},
                },
                ensure_ascii=False,
            )

    def _database_bytes(self):
        pages = self.db.execute("PRAGMA page_count").fetchone()[0]
        page_size = self.db.execute("PRAGMA page_size").fetchone()[0]
        return pages * page_size

    def _compact(self):
        self.command_journal_store.prune_expired(time.time())
        self.command_journal_store.compact_solo_receipts()
        free = self.db.execute("PRAGMA freelist_count").fetchone()[0]
        pages = self.db.execute("PRAGMA page_count").fetchone()[0]
        if free and (
            self._database_bytes() > MAX_SAVE_BYTES or free >= 256 and free * 4 >= pages
        ):
            self.db.execute("VACUUM")

    def save(self):
        self._compact()
        return self.db.serialize()

    def close(self):
        self.service.close()
