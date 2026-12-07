import hmac
import json
import sqlite3

from .local_state import PresenceRegistry
from .service import GameError, GameService


class P2PHostRuntime:
    def __init__(self, clock=None, database_path=":memory:"):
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
            living_world=False,
        )
        self.clients = {}
        self.closed = False

    def _token(self, client_id):
        client = self.clients.get(client_id)
        if client is None:
            raise GameError("unauthorized", "Client local non enregistré.", 401)
        return client["token"]

    def register(self, client_id, name, class_name, resume_token):
        if (
            not isinstance(client_id, str)
            or not 1 <= len(client_id) <= 128
            or client_id in self.clients
        ):
            raise GameError("invalid_client", "Identifiant de client local invalide.")
        if (
            not isinstance(resume_token, str)
            or len(resume_token) != 64
            or any(character not in "0123456789abcdef" for character in resume_token)
        ):
            raise GameError("invalid_client", "Jeton de reprise local invalide.")
        result = self.service.register(name, class_name)
        self.clients[client_id] = {
            "token": result["token"],
            "resume_token": resume_token,
        }
        return {"player": result["player"]}

    def resume(self, client_id, resume_token, session_id=None):
        if not isinstance(client_id, str) or not 1 <= len(client_id) <= 128:
            raise GameError(
                "unauthorized", "Identifiant de reprise local invalide.", 401
            )
        if (
            not isinstance(resume_token, str)
            or len(resume_token) != 64
            or any(character not in "0123456789abcdef" for character in resume_token)
        ):
            raise GameError("unauthorized", "Jeton de reprise local invalide.", 401)
        client = self.clients.get(client_id)
        if client is None or not hmac.compare_digest(
            client["resume_token"], resume_token
        ):
            raise GameError("unauthorized", "Jeton de reprise local invalide.", 401)
        return {"state": self.state(client_id, session_id)}

    def command(self, client_id, request_id, action, params):
        token = self._token(client_id)
        if not isinstance(params, dict):
            raise GameError("invalid_command", "Paramètres de commande invalides.")
        return self.service.command(token, request_id, action, **params)

    def state(self, client_id, session_id=None):
        token = self._token(client_id)
        return self.service.state(token, session_id=session_id)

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
            else:
                raise GameError("invalid_request", "Type de requête locale inconnu.")
            response = {"status": 200, "body": body}
        except GameError as error:
            response = {
                "status": error.status,
                "body": {"error": error.code, "message": str(error)},
            }
        return json.dumps(response, ensure_ascii=False)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.clients.clear()
        self.service.close()
