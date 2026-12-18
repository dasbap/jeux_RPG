import hmac
import json
import secrets
import time

from .local_state import PresenceRegistry
from .p2p_host_persistence import (
    P2PHostPersistencePort,
    SQLiteDatabaseError,
    SQLiteP2PHostStore,
    open_p2p_host_database,
)
from .service import GameError, GameService, digest
from .simulation_persistence import SQLiteSimulationStore

RESUME_TOKEN_TTL_SECONDS = 30 * 24 * 60 * 60


class P2PHostRuntime:
    def __init__(
        self,
        clock=None,
        database_path=":memory:",
        living_world=False,
        simulation_rules=None,
        random_source=None,
        client_store: P2PHostPersistencePort | None = None,
    ):
        self.db = open_p2p_host_database(database_path)
        self.service = GameService(
            connection=self.db,
            simulation_store=SQLiteSimulationStore(self.db, strict_validation=True),
            clock=clock,
            log_directory="-",
            presence_registry=PresenceRegistry(),
            living_world=living_world,
            simulation_rules=simulation_rules,
            random_source=random_source,
        )
        self.service.simulation_store.ensure_schema()
        self.client_store = (
            client_store if client_store is not None else SQLiteP2PHostStore(self.db)
        )
        self.client_store.ensure_schema()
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
        with self.service._lock:
            cached = self.clients.get(client_id)
            if cached is None:
                raise GameError("unauthorized", "Client local non enregistré.", 401)
            client = self.client_store.find(client_id)
            if (
                client is None
                or client["revoked"]
                or client["expires_at"] <= time.time()
            ):
                self.clients.pop(client_id, None)
                raise GameError("unauthorized", "Client local révoqué ou expiré.", 401)
            return cached["token"]

    @staticmethod
    def _sanitize_projection(value):
        private_fields = {
            "bank_permission",
            "bank_accounts",
            "bank_permissions",
            "_simulation_rng",
            "npc_notes",
            "social_memory",
        }
        if isinstance(value, dict):
            return {
                key: P2PHostRuntime._sanitize_projection(nested)
                for key, nested in value.items()
                if key not in private_fields
            }
        if isinstance(value, list):
            return [P2PHostRuntime._sanitize_projection(nested) for nested in value]
        return value

    def register(self, client_id, name, class_name, resume_token):
        if not isinstance(client_id, str) or not 1 <= len(client_id) <= 128:
            raise GameError("invalid_client", "Identifiant de client local invalide.")
        if not self._valid_token(resume_token):
            raise GameError("invalid_client", "Jeton de reprise local invalide.")
        now = time.time()
        with self.service._transaction():
            if self.client_store.find(client_id) is not None:
                raise GameError(
                    "invalid_client", "Identifiant de client local déjà utilisé."
                )
            result = self.service.register(name, class_name)
            self.client_store.create(
                client_id,
                result["player"]["id"],
                digest(resume_token),
                now + RESUME_TOKEN_TTL_SECONDS,
                now,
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
            client = self.client_store.find(client_id)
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
            if not self.client_store.update_player_token(
                client["player_id"], digest(internal_token)
            ):
                raise GameError(
                    "unauthorized", "Identité de reprise indisponible.", 401
                )
            if not self.client_store.rotate(
                client_id,
                client["resume_token_hash"],
                digest(next_resume_token),
                now + RESUME_TOKEN_TTL_SECONDS,
            ):
                raise GameError(
                    "unauthorized", "Identité de reprise indisponible.", 401
                )
            state = self.service.state(internal_token, session_id=session_id)
        self.clients[client_id] = {"token": internal_token}
        return {
            "state": self._sanitize_projection(state),
            "resume_token": next_resume_token,
        }

    def revoke(self, client_id):
        with self.service._transaction():
            self.client_store.revoke(
                client_id,
                digest(secrets.token_urlsafe(32)),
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
        try:
            result = self.service.command(token, request_id, action, **params)
        except GameError as error:
            if error.code == "unauthorized":
                with self.service._lock:
                    self.clients.pop(client_id, None)
            raise
        return self._sanitize_projection(result)

    def state(self, client_id, session_id=None):
        token = self._token(client_id)
        try:
            result = self.service.state(token, session_id=session_id)
        except GameError as error:
            if error.code == "unauthorized":
                with self.service._lock:
                    self.clients.pop(client_id, None)
            raise
        return self._sanitize_projection(result)

    def tick(self):
        with self.service._lock:
            if self.closed:
                raise GameError("host_closed", "L'hôte local est fermé.", 503)
            if not self.service.simulation_store.has_active_sessions():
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
        except (SQLiteDatabaseError, json.JSONDecodeError, ValueError):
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
