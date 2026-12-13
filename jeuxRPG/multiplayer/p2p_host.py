import hmac
import json
import secrets
import sqlite3
import time

from .local_state import PresenceRegistry
from .service import GameError, GameService, digest

RESUME_TOKEN_TTL_SECONDS = 30 * 24 * 60 * 60


class P2PHostRuntime:
    def __init__(
        self,
        clock=None,
        database_path=":memory:",
        living_world=False,
        simulation_rules=None,
        random_source=None,
    ):
        self.db = sqlite3.connect(
            database_path,
            isolation_level=None,
            check_same_thread=False,
        )
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("PRAGMA synchronous=FULL")
        self.service = GameService(
            connection=self.db,
            clock=clock,
            log_directory="-",
            presence_registry=PresenceRegistry(),
            living_world=living_world,
            simulation_rules=simulation_rules,
            random_source=random_source,
        )
        self.db.execute(
            """
            CREATE TABLE IF NOT EXISTS p2p_clients (
                client_id TEXT PRIMARY KEY,
                player_id TEXT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
                resume_token_hash TEXT NOT NULL,
                expires_at REAL NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            )
            """
        )
        self.clients = {}
        self.closed = False

    @staticmethod
    def _valid_token(value):
        return (
            isinstance(value, str)
            and len(value) == 64
            and all(character in "0123456789abcdef" for character in value)
        )

    def _token(self, client_id):
        client = self.clients.get(client_id)
        if client is None:
            raise GameError("unauthorized", "Client local non enregistré.", 401)
        return client["token"]

    @staticmethod
    def _sanitize_projection(value):
        if not isinstance(value, dict):
            return value
        tutorial = value.get("tutorial")
        if isinstance(tutorial, dict):
            for key in (
                "bank_permission",
                "bank_accounts",
                "bank_permissions",
                "_simulation_rng",
                "npc_notes",
                "social_memory",
            ):
                tutorial.pop(key, None)
        for key in ("session", "state"):
            nested = value.get(key)
            if isinstance(nested, dict):
                P2PHostRuntime._sanitize_projection(nested)
        return value

    def register(self, client_id, name, class_name, resume_token):
        if not isinstance(client_id, str) or not 1 <= len(client_id) <= 128:
            raise GameError("invalid_client", "Identifiant de client local invalide.")
        if not self._valid_token(resume_token):
            raise GameError("invalid_client", "Jeton de reprise local invalide.")
        now = time.time()
        with self.service._transaction():
            if self.db.execute(
                "SELECT 1 FROM p2p_clients WHERE client_id=?", (client_id,)
            ).fetchone():
                raise GameError(
                    "invalid_client", "Identifiant de client local déjà utilisé."
                )
            result = self.service.register(name, class_name)
            self.db.execute(
                """
                INSERT INTO p2p_clients
                    (client_id, player_id, resume_token_hash, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    client_id,
                    result["player"]["id"],
                    digest(resume_token),
                    now + RESUME_TOKEN_TTL_SECONDS,
                    now,
                ),
            )
        self.clients[client_id] = {"token": result["token"]}
        return {"player": result["player"]}

    def resume(
        self,
        client_id,
        resume_token,
        next_resume_token,
        session_id=None,
    ):
        if (
            not isinstance(client_id, str)
            or not 1 <= len(client_id) <= 128
            or not self._valid_token(resume_token)
            or not self._valid_token(next_resume_token)
            or hmac.compare_digest(resume_token, next_resume_token)
        ):
            raise GameError("unauthorized", "Identifiants de reprise invalides.", 401)
        now = time.time()
        internal_token = secrets.token_urlsafe(32)
        with self.service._transaction():
            client = self.db.execute(
                """
                SELECT player_id, resume_token_hash, expires_at, revoked
                FROM p2p_clients WHERE client_id=?
                """,
                (client_id,),
            ).fetchone()
            if (
                client is None
                or client["revoked"]
                or client["expires_at"] <= now
                or not hmac.compare_digest(
                    client["resume_token_hash"], digest(resume_token)
                )
            ):
                raise GameError(
                    "unauthorized", "Jeton de reprise invalide ou expiré.", 401
                )
            updated = self.db.execute(
                "UPDATE players SET token_hash=? WHERE id=?",
                (digest(internal_token), client["player_id"]),
            )
            if updated.rowcount != 1:
                raise GameError(
                    "unauthorized", "Identité de reprise indisponible.", 401
                )
            self.db.execute(
                """
                UPDATE p2p_clients
                SET resume_token_hash=?, expires_at=?, revoked=0
                WHERE client_id=?
                """,
                (
                    digest(next_resume_token),
                    now + RESUME_TOKEN_TTL_SECONDS,
                    client_id,
                ),
            )
            state = self.service.state(internal_token, session_id=session_id)
        self.clients[client_id] = {"token": internal_token}
        return {
            "state": self._sanitize_projection(state),
            "resume_token": next_resume_token,
        }

    def revoke(self, client_id):
        with self.service._transaction():
            client = self.db.execute(
                "SELECT player_id FROM p2p_clients WHERE client_id=?",
                (client_id,),
            ).fetchone()
            if client is not None:
                self.db.execute(
                    "UPDATE players SET token_hash=? WHERE id=?",
                    (digest(secrets.token_urlsafe(32)), client["player_id"]),
                )
                self.db.execute(
                    "UPDATE p2p_clients SET revoked=1 WHERE client_id=?",
                    (client_id,),
                )
        self.clients.pop(client_id, None)

    def command(self, client_id, request_id, action, params):
        token = self._token(client_id)
        if not isinstance(params, dict):
            raise GameError("invalid_command", "Paramètres de commande invalides.")
        if action == "bank" or "bank_permission" in params:
            raise GameError(
                "server_authority_required",
                "Les permissions et opérations bancaires exigent le runtime serveur.",
                403,
            )
        result = self.service.command(token, request_id, action, **params)
        return self._sanitize_projection(result)

    def state(self, client_id, session_id=None):
        token = self._token(client_id)
        result = self.service.state(token, session_id=session_id)
        return self._sanitize_projection(result)

    def tick(self):
        with self.service._lock:
            if self.closed:
                raise GameError("host_closed", "L'hôte local est fermé.", 503)
            active = self.db.execute(
                "SELECT 1 FROM sessions WHERE state IN ('lobby', 'running') LIMIT 1"
            ).fetchone()
            if active is None:
                return False
            self.service.tick(prepare_views=False)
        return True

    def handle(self, message):
        try:
            if self.closed:
                raise GameError("host_closed", "L'hôte local est fermé.", 503)
            request = json.loads(message) if isinstance(message, str) else message
            if not isinstance(request, dict):
                raise GameError("invalid_request", "Requête locale invalide.")
            request_type = request.get("type")
            client_id = request.get("client_id")
            if request_type == "register":
                body = self.register(
                    client_id,
                    request.get("name"),
                    request.get("class_name"),
                    request.get("resume_token"),
                )
            elif request_type == "resume":
                body = self.resume(
                    client_id,
                    request.get("resume_token"),
                    request.get("next_resume_token"),
                    request.get("session_id"),
                )
            elif request_type == "command":
                body = self.command(
                    client_id,
                    request.get("request_id"),
                    request.get("action"),
                    request.get("params", {}),
                )
            elif request_type == "state":
                body = self.state(client_id, request.get("session_id"))
            elif request_type == "revoke":
                self.revoke(client_id)
                body = {"revoked": True}
            else:
                raise GameError("invalid_request", "Type de requête locale inconnu.")
            response = {"status": 200, "body": body}
        except GameError as error:
            response = {
                "status": error.status,
                "body": {"error": error.code, "message": str(error)},
            }
        except (sqlite3.DatabaseError, json.JSONDecodeError):
            response = {
                "status": 503,
                "body": {
                    "error": "host_storage_unavailable",
                    "message": "Les données de l'hôte local sont illisibles.",
                },
            }
        return json.dumps(response, ensure_ascii=False)

    def close(self):
        with self.service._lock:
            if self.closed:
                return
            self.closed = True
            self.clients.clear()
            self.service.close()
