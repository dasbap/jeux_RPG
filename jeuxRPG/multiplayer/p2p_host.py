import json
import sqlite3

from .local_state import PresenceRegistry
from .service import GameError, GameService


class P2PHostRuntime:
    def __init__(self, clock=None):
        self.db = sqlite3.connect(
            ":memory:",
            isolation_level=None,
            check_same_thread=False,
        )
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.service = GameService(
            connection=self.db,
            clock=clock,
            log_directory="-",
            presence_registry=PresenceRegistry(),
            living_world=False,
        )
        self.clients = {}

    def register(self, client_id, name, class_name):
        if (
            not isinstance(client_id, str)
            or not 1 <= len(client_id) <= 128
            or client_id in self.clients
        ):
            raise GameError("invalid_client", "Identifiant de client local invalide.")
        result = self.service.register(name, class_name)
        self.clients[client_id] = result["token"]
        return {"player": result["player"]}

    def command(self, client_id, request_id, action, params):
        token = self.clients.get(client_id)
        if token is None:
            raise GameError("unauthorized", "Client local non enregistré.", 401)
        if not isinstance(params, dict):
            raise GameError("invalid_command", "Paramètres de commande invalides.")
        return self.service.command(token, request_id, action, **params)

    def state(self, client_id, session_id=None):
        token = self.clients.get(client_id)
        if token is None:
            raise GameError("unauthorized", "Client local non enregistré.", 401)
        return self.service.state(token, session_id=session_id)

    def handle(self, message):
        try:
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
        self.service.close()
