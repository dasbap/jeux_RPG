import argparse
import json
import logging
import socket
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit

from .browser_solo_assets import client_csp, engine_archive
from .client_assets import JOURNAL_ASSETS
from .command_queue import CommandQueue
from .local_state import LocalRateLimiter as RateLimiter
from .network_log import create_logger, write
from .observability import health, metrics, ready
from .p2p_signaling import P2PSignalingStore
from .service import GameError, GameService, digest
from .state_bundles import encode

CLIENT_MODULES = (
    "audio.js",
    "tutorial_guide.js",
    "models_3d_data.js",
    "models_3d.js",
    "scene_3d.js",
    "free_controls.js",
    "motion_client.js",
    "sprites.js",
    "app_core.js",
    "app_world.js",
    "journal_ui.js",
    "app_skills.js",
    "app_tutorial.js",
    "app_battle.js",
    "app_camera.js",
    "app_social.js",
    "app.js",
    "app_bootstrap.js",
    "app_session.js",
    "app_modes.js",
)
CLIENT_STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/journal.css": ("journal.css", "text/css; charset=utf-8"),
    **{
        f"/{name}": (name, "image/png" if name.endswith(".png") else "image/svg+xml")
        for name in JOURNAL_ASSETS
    },
    "/map_artwork.js": ("map_artwork.js", "text/javascript; charset=utf-8"),
    "/mobile_controls.js": ("mobile_controls.js", "text/javascript; charset=utf-8"),
    "/realtime.js": ("realtime.js", "text/javascript; charset=utf-8"),
    "/solo_transport.js": ("solo_transport.js", "text/javascript; charset=utf-8"),
    "/solo_worker.js": ("solo_worker.js", "text/javascript; charset=utf-8"),
    "/p2p_host_worker.js": ("p2p_host_worker.js", "text/javascript; charset=utf-8"),
    "/p2p_transport.js": ("p2p_transport.js", "text/javascript; charset=utf-8"),
    "/solo-engine.zip": ("solo-engine.zip", "application/zip"),
    **{f"/{name}": (name, "text/javascript; charset=utf-8") for name in CLIENT_MODULES},
}


class RPGServer(ThreadingHTTPServer):
    """Serveur HTTP du jeu, avec boucle de simulation et ressources client."""

    daemon_threads = False
    block_on_close = True
    request_queue_size = 128

    def __init__(self, address, service, public_origin=None, log_directory=".logs"):
        """Configure le service, les contrôles réseau et le cycle de simulation.

        public_origin, lorsqu'il est fourni, doit être une origine HTTPS sans
        identifiants, requête ni fragment ; seul le chemin vide ou `/` est accepté.
        L'initialisation crée le socket HTTP, configure les composants réseau et
        démarre le thread de simulation.

        Raises:
            ValueError: Si l'origine publique ne respecte pas ce format.
        """
        self.network_log = create_logger(log_directory)
        service.configure_chat_log(log_directory)
        self.service = service
        self.p2p_signaling = P2PSignalingStore(service.db)
        self.limiter = RateLimiter(clock=lambda: time.monotonic())
        self._slots = threading.BoundedSemaphore(128)
        super().__init__(address, Handler)
        port = self.server_address[1]
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
        if public_origin:
            parsed = urlsplit(public_origin)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path not in ("", "/")
                or parsed.query
                or parsed.fragment
            ):
                self.server_close()
                raise ValueError(
                    "L'origine publique doit être une URL HTTPS sans chemin"
                )
            self.hosts.add(parsed.netloc)
            self.origins.add(f"https://{parsed.netloc}")
        self.last_tick_seconds = 0.0
        self._stop = threading.Event()
        self._ticker = threading.Thread(target=self._tick, daemon=True)
        self._ticker.start()
        self.commands = CommandQueue(service)

    def _tick(self):
        """Exécute périodiquement les étapes autoritaires de la simulation."""
        while not self._stop.wait(0.1):
            started = perf_counter()
            try:
                tick_delta = self.service.prepare_tick()
                candidates = self.service.tick_authoritative(tick_delta=tick_delta)
                self.service.prepare_views(candidates)
                self.last_tick_seconds = perf_counter() - started
            except Exception:
                logging.getLogger(__name__).exception(
                    "Erreur de simulation : le serveur reste accessible, nouvel essai dans une seconde."
                )
                if self._stop.wait(1):
                    return

    def server_close(self):
        """Demande l'arrêt du ticker et attend sa fin pendant au plus cinq secondes.

        Ferme ensuite le serveur HTTP, le limiteur, la file de commandes, le
        broker P2P et les handlers du journal réseau.
        """
        if hasattr(self, "_stop"):
            self._stop.set()
            self._ticker.join(timeout=5)
        super().server_close()
        if hasattr(self.limiter, "close"):
            self.limiter.close()
        if hasattr(self, "commands"):
            self.commands.close()
        if hasattr(self, "p2p_signaling"):
            self.p2p_signaling.close()
        for handler in self.network_log.handlers:
            handler.close()

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            write(
                self.network_log,
                "CONNECTION_REJECTED",
                reason="capacity",
                peer=client_address[0],
            )
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


class Handler(BaseHTTPRequestHandler):
    """Traite les requêtes HTTP du client web et des transports de jeu."""

    protocol_version = "HTTP/1.1"
    server_version = "RPG"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(5)
        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def log_message(self, format, *args):
        if "timed out" in format:
            write(
                self.server.network_log,
                "HANDSHAKE_FAILED",
                reason="socket_timeout",
                peer=self.client_address[0],
            )

    def log_error(self, format, *args):
        write(
            self.server.network_log,
            "HANDSHAKE_FAILED",
            reason="http_protocol",
            peer=self.client_address[0],
        )

    def _respond(self, status, payload, content_type="application/json; charset=utf-8"):
        """Sérialise la réponse et applique les en-têtes HTTP de sécurité."""
        body = (
            json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
            if isinstance(payload, (dict, list))
            else payload
        )
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Request-ID", getattr(self, "_request_id", ""))
        self.send_header(
            "Server-Timing",
            f"app;dur={(time.monotonic() - getattr(self, '_network_started', time.monotonic())) * 1000:.2f}",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            client_csp(self.path),
        )
        if status == 429:
            self.send_header("Retry-After", "60")
        self.end_headers()
        self.wfile.write(body)
        if not getattr(self, "_network_combat", False):
            write(
                self.server.network_log,
                "HTTP_RESPONSE",
                request_id=getattr(self, "_request_id", ""),
                route=getattr(self, "_network_route", "unknown"),
                status=status,
                bytes=len(body),
                milliseconds=int(
                    (
                        time.monotonic()
                        - getattr(self, "_network_started", time.monotonic())
                    )
                    * 1000
                ),
            )

    def _guard(self):
        """Applique les contrôles d'origine, d'hôte et de limitation réseau.

        Raises:
            GameError: Si l'hôte ou l'origine est refusé, ou si la limite réseau
                est atteinte.
        """
        hosts = self.headers.get_all("Host", [])
        if len(hosts) != 1 or hosts[0] not in self.server.hosts:
            raise GameError("invalid_host", "Hôte non autorisé.", 403)
        origins = self.headers.get_all("Origin", [])
        if len(origins) > 1 or origins and origins[0] not in self.server.origins:
            raise GameError("invalid_origin", "Origine non autorisée.", 403)
        if not self.server.limiter.accept(("ip", self.client_address[0]), 10000):
            raise GameError(
                "rate_limit", "Trop de requêtes. Réessayez dans une minute.", 429
            )

    def _token(self):
        headers = self.headers.get_all("Authorization", [])
        if len(headers) != 1 or not headers[0].startswith("Bearer "):
            raise GameError("unauthorized", "Connexion requise.", 401)
        return headers[0][7:]

    def _body(self, max_length=4096):
        """Lit un corps JSON et vérifie son type MIME et sa taille maximale.

        Raises:
            GameError: Si le type MIME, la taille ou le JSON reçu est invalide.
        """
        if (
            self.headers.get("Content-Type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            raise GameError(
                "invalid_content_type", "Le corps doit être au format JSON.", 415
            )
        lengths = self.headers.get_all("Content-Length", [])
        if (
            len(lengths) != 1
            or not lengths[0].isdigit()
            or self.headers.get("Transfer-Encoding")
        ):
            raise GameError("invalid_length", "Taille de requête invalide.")
        length = int(lengths[0])
        if not 1 <= length <= max_length:
            raise GameError("too_large", "Requête trop volumineuse.", 413)
        from .json_protocol import object_json

        try:
            body = object_json(self.rfile.read(length))
        except (ValueError, UnicodeError, RecursionError):
            raise GameError("invalid_json", "JSON invalide.") from None
        if not isinstance(body, dict):
            raise GameError("invalid_json", "Un objet JSON est attendu.")
        return body

    def do_GET(self):
        """Route une requête GET vers le contrôleur de ressources ou d'API."""
        self._dispatch(False)

    def do_POST(self):
        """Route une requête POST vers le traitement de commande correspondant."""
        self._dispatch(True)

    def _dispatch_get(self, path):
        static = CLIENT_STATIC
        if path in static:
            name, mime = static[path]
            payload = (
                engine_archive()
                if name == "solo-engine.zip"
                else (Path(__file__).parent / "web" / name).read_bytes()
            )
            if name == "index.html":
                from html import escape

                from .content import DATA

                labels = {
                    item["id"]: item["name"]
                    for item in [
                        *DATA.get("templates", {}).get("classes", []),
                        *DATA.get("classes", []),
                    ]
                }
                options = "".join(
                    '<option value="'
                    + escape(identifier, quote=True)
                    + '">'
                    + escape(labels.get(identifier, identifier))
                    + "</option>"
                    for identifier in self.server.service.classes
                )
                payload = payload.replace(b"{{CLASS_OPTIONS}}", options.encode("utf-8"))
            self._respond(200, payload, mime)
        elif path == "/api/classes":
            from .content import DATA

            names = {
                item["id"]: item["name"]
                for item in [
                    *DATA.get("templates", {}).get("classes", []),
                    *DATA.get("classes", []),
                ]
            }
            self._respond(
                200,
                [
                    {"id": identifier, "name": names.get(identifier, identifier)}
                    for identifier in self.server.service.classes
                ],
            )
        elif path == "/api/account/me":
            self._respond(200, self.server.service.account_view(self._token()))
        elif path == "/api/account/sessions":
            self._respond(200, self.server.service.account_sessions(self._token()))
        elif path == "/api/account/export-solo":
            if not self.server.limiter.accept(
                ("export-solo", digest(self._token())), 6
            ):
                raise GameError(
                    "rate_limit", "Trop de téléchargements de sauvegarde.", 429
                )
            self._respond(200, self.server.service.export_solo(self._token()))
        elif path == "/api/social":
            self._respond(200, self.server.service.social_view(self._token()))
        elif path == "/api/state":
            token = self._token()
            if not self.server.limiter.accept(("state", digest(token)), 300):
                raise GameError("rate_limit", "Trop de requêtes d’état.", 429)
            state = self.server.service.state(
                token,
                prepared=self.headers.get("X-RPG-Bundles") == "1",
                chat_connection=self.headers.get("X-RPG-Chat-Connection"),
            )
            if self.headers.get("X-RPG-Bundles") == "1":
                state = encode(state, self.headers.get("X-RPG-Bundle-Hashes", ""))
            self._respond(200, state)
        elif path.startswith("/api/sessions/"):
            self._respond(
                200,
                self.server.service.state(
                    self._token(), path.removeprefix("/api/sessions/")
                ),
            )
        else:
            raise GameError("not_found", "Ressource introuvable.", 404)

    def _dispatch(self, post):
        self._network_started = time.monotonic()
        self._request_id = uuid.uuid4().hex
        self._network_combat = False
        self._network_route = "unknown"
        self._network_action = "none"
        try:
            self._guard()
            parsed = urlsplit(self.path)
            if parsed.query or parsed.fragment:
                raise GameError("invalid_path", "URL invalide.", 404)
            path = parsed.path
            self._network_route = (
                path
                if path in CLIENT_STATIC
                or path in ("/api/register", "/api/state", "/api/commands")
                else "session"
                if path.startswith("/api/sessions/")
                else "unknown"
            )
            deferred_command = (
                post
                and path == "/api/commands"
                and self.headers.get("X-RPG-Command-Ack") == "1"
            )
            if deferred_command:
                self._network_combat = True
            if (
                path.startswith("/api/")
                and path not in ("/api/register", "/api/classes")
                and not path.startswith("/api/account/")
                and not deferred_command
            ):
                token = self._token()
                with self.server.service._lock:
                    player = self.server.service._authenticate(token)
                    session = self.server.service._active(player["id"])
                    if session:
                        row = self.server.service.db.execute(
                            "SELECT data FROM tutorials WHERE session_id=?",
                            (session["id"],),
                        ).fetchone()
                        self._network_combat = bool(
                            row and json.loads(row[0]).get("battle")
                        ) or bool(not row and session["state"] == "running")
            self._network_combat = self._network_combat
            if not self._network_combat:
                write(
                    self.server.network_log,
                    "CONNECTION",
                    peer=self.client_address[0],
                    method="POST" if post else "GET",
                    route=self._network_route,
                )
            if not post and path == "/health":
                self._respond(200, health())
                return
            if not post and path == "/ready":
                self._respond(200, ready(self.server.service))
                return
            if not post and path == "/metrics":
                self._respond(
                    200,
                    metrics(self.server.service, self.server.last_tick_seconds).encode(
                        "utf-8"
                    ),
                    "text/plain; version=0.0.4; charset=utf-8",
                )
                return
            if not post:
                self._dispatch_get(path)
                return
            body = self._body(
                32768
                if path in ("/api/p2p/signal/send", "/api/p2p/signal/poll")
                else 4096
            )
            self._dispatch_post(path, body, deferred_command)
        except GameError as error:
            self.close_connection = True
            if not self._network_combat or error.status in (401, 403):
                write(
                    self.server.network_log,
                    "REQUEST_REJECTED",
                    reason=error.code,
                    status=error.status,
                    action=self._network_action,
                    peer=self.client_address[0],
                )
            self._respond(error.status, {"error": error.code, "message": str(error)})
        except (ConnectionError, TimeoutError):
            if not self._network_combat:
                write(
                    self.server.network_log,
                    "CONNECTION_FAILED",
                    reason="disconnected_or_timeout",
                    action=self._network_action,
                    peer=self.client_address[0],
                )
            self.close_connection = True
        except Exception:
            if not self._network_combat:
                write(
                    self.server.network_log,
                    "REQUEST_FAILED",
                    reason="internal_error",
                    action=self._network_action,
                    peer=self.client_address[0],
                )
            self._respond(
                500,
                {
                    "error": "internal_error",
                    "message": "Erreur interne. La commande n'a pas été confirmée.",
                },
            )

    def _dispatch_post(self, path, body, deferred_command):
        if path in ("/api/account/signup", "/api/account/login"):
            self._dispatch_account_login(path, body)
        elif path == "/api/account/character":
            if "action" not in body:
                raise GameError("invalid_command", "Action requise.")
            self._respond(
                200, self.server.service.account_character(self._token(), **body)
            )
        elif path in ("/api/account/logout", "/api/account/logout-all"):
            self._dispatch_logout(path, body)
        elif path == "/api/account/password":
            if set(body) != {"current_password", "new_password"}:
                raise GameError(
                    "invalid_command", "Paramètres de mot de passe invalides."
                )
            token = self._token()
            if not self.server.limiter.accept(("account-security", digest(token)), 10):
                raise GameError(
                    "rate_limit",
                    "Trop de tentatives. Réessayez dans une minute.",
                    429,
                )
            self._respond(
                200,
                self.server.service.account_change_password(
                    token, body["current_password"], body["new_password"]
                ),
            )
        elif path == "/api/account/logout-all":
            if body:
                raise GameError("invalid_command", "Paramètres invalides.")
            self._respond(200, self.server.service.account_logout_all(self._token()))
        elif path == "/api/social":
            if set(body) != {"action", "params"} or not self.server.limiter.accept(
                ("social", digest(self._token())), 30
            ):
                raise GameError("rate_limit", "Trop d’actions sociales.", 429)
            self._respond(
                200,
                self.server.service.social_action(
                    self._token(), body["action"], body["params"]
                ),
            )
        elif path == "/api/register":
            if not self.server.service.legacy_auth:
                raise GameError(
                    "account_required", "Créez un compte avec un mot de passe.", 410
                )
            if set(body) != {"name", "class_name"}:
                raise GameError("invalid_command", "Paramètres invalides.")
            if not self.server.limiter.accept(("register", self.client_address[0]), 10):
                raise GameError("rate_limit", "Trop de créations de personnages.", 429)
            self._respond(
                201, self.server.service.register(body["name"], body["class_name"])
            )
        elif path == "/api/chat":
            if set(body) != {"channel", "message", "session_id"}:
                raise GameError("invalid_chat", "Paramètres de chat invalides.")
            self._respond(
                200,
                self.server.service.send_chat(
                    self._token(),
                    body["channel"],
                    body["message"],
                    body["session_id"],
                    self.headers.get("X-RPG-Chat-Connection"),
                ),
            )
        elif path in ("/api/p2p/signal/send", "/api/p2p/signal/poll"):
            self._dispatch_p2p_signal(body, poll=path.endswith("/poll"))
        elif path == "/api/commands":
            self._dispatch_commands(body, deferred_command)
        else:
            raise GameError("not_found", "Ressource introuvable.", 404)

    def _dispatch_account_login(self, path, body):
        if set(body) != {"username", "password"}:
            raise GameError("invalid_command", "Paramètres de connexion invalides.")
        if not self.server.limiter.accept(("login", self.client_address[0]), 10):
            raise GameError(
                "rate_limit",
                "Trop de tentatives. Réessayez dans une minute.",
                429,
            )
        self._respond(
            201 if path.endswith("signup") else 200,
            self.server.service.account_login(
                body["username"],
                body["password"],
                signup=path.endswith("signup"),
                _prepared=getattr(self, "prepared_login", None),
            ),
        )

    def _dispatch_logout(self, path, body):
        if body:
            raise GameError("invalid_command", "Paramètres invalides.")
        token = self._token()
        if path.endswith("/logout-all"):
            result = self.server.service.account_logout_all(token)
        else:
            result = self.server.service.account_logout(token)
        self._respond(200, result)

    def _dispatch_p2p_signal(self, body, poll):
        token = self._token()
        player = self.server.service._authenticate(token)
        expected = {"session_id"} if poll else {"session_id", "to_player_id", "message"}
        if set(body) != expected or not isinstance(body.get("session_id"), str):
            raise GameError("invalid_signal", "Paramètres de signalisation invalides.")
        session_id = body["session_id"]
        with self.server.service._lock:
            self.server.service._session(player, session_id)
            if poll:
                if not self.server.limiter.accept(("p2p-poll", digest(token)), 180):
                    raise GameError(
                        "rate_limit", "Trop de lectures de signalisation.", 429
                    )
                with self.server.service._transaction():
                    messages = self.server.p2p_signaling.poll(session_id, player["id"])
                self._respond(200, {"messages": messages})
                return
            recipient = body["to_player_id"]
            if not isinstance(recipient, str) or recipient == player["id"]:
                raise GameError("invalid_signal", "Destinataire invalide.")
            member = self.server.service.db.execute(
                "SELECT 1 FROM members WHERE session_id=? AND player_id=?",
                (session_id, recipient),
            ).fetchone()
            if member is None:
                raise GameError(
                    "not_found", "Destinataire absent de cette session.", 404
                )
            if not self.server.limiter.accept(("p2p-send", digest(token)), 120):
                raise GameError("rate_limit", "Trop de messages de signalisation.", 429)
            try:
                with self.server.service._transaction():
                    self.server.p2p_signaling.publish(
                        session_id, player["id"], recipient, body["message"]
                    )
            except (TypeError, ValueError, OverflowError) as error:
                raise GameError("invalid_signal", str(error)) from None
        self._respond(202, {"queued": True})

    def _dispatch_commands(self, body, deferred_command):
        token = self._token()
        if not self.server.limiter.accept(("command", digest(token)), 60):
            raise GameError("rate_limit", "Trop de commandes.", 429)
        if (
            set(body) != {"request_id", "action", "params"}
            or not isinstance(body["params"], dict)
            or set(body["params"]) & {"token", "request_id", "action", "_compact"}
        ):
            raise GameError("invalid_command", "Paramètres invalides.")
        self._network_action = (
            body["action"] if isinstance(body["action"], str) else "invalid"
        )
        tactical = self._network_action in (
            "strike",
            "skill",
            "walk",
            "move_axis",
            "battle_move",
            "hide",
            "harvest",
            "leave_battle",
            "control_units",
            "unit_order",
            "unit_skill",
            "attack",
        )
        if deferred_command and not tactical:
            with self.server.service._lock:
                player = self.server.service._authenticate(token)
                session = self.server.service._active(player["id"])
                row = (
                    self.server.service.db.execute(
                        "SELECT data FROM tutorials WHERE session_id=?",
                        (session["id"],),
                    ).fetchone()
                    if session
                    else None
                )
                self._network_combat = bool(
                    row and json.loads(row[0]).get("battle")
                ) or bool(session and not row and session["state"] == "running")
        self._network_combat = self._network_combat or tactical
        self._network_combat = self._network_combat
        if not self._network_combat:
            write(
                self.server.network_log,
                "ACTION_REQUESTED",
                action=self._network_action,
                peer=self.client_address[0],
            )
        compact = self.headers.get(
            "X-RPG-Command-Ack"
        ) == "1" and self._network_action in {
            "explore",
            "strike",
            "skill",
            "rest",
            "travel",
            "move",
            "talk",
            "craft",
            "upgrade",
            "walk",
            "move_axis",
            "battle_move",
            "hide",
            "harvest",
            "leave_battle",
            "control_units",
            "unit_order",
            "unit_skill",
        }
        result = self.server.commands.execute(
            token,
            body["request_id"],
            body["action"],
            body["params"],
            compact=compact,
        )
        if self.headers.get("X-RPG-Bundles") == "1" and not compact:
            result = encode(result, self.headers.get("X-RPG-Bundle-Hashes", ""))
        self._respond(200, result)
        if not self._network_combat:
            write(
                self.server.network_log,
                "ACTION_COMPLETED",
                action=self._network_action,
                milliseconds=int((time.monotonic() - self._network_started) * 1000),
            )


def main():
    """Construit le service et démarre le serveur multijoueur."""
    parser = argparse.ArgumentParser(
        description="RPG multijoueur : tutoriel de la clairière à Brume"
    )
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--log-directory", default=".logs")
    parser.add_argument("--database", default=".data/multiplayer.sqlite3")
    parser.add_argument(
        "--public-origin",
        help="Origine HTTPS du proxy, par exemple https://rpg.example.com",
    )
    args = parser.parse_args()
    service = GameService(args.database, log_directory=args.log_directory)
    server = RPGServer(
        ("127.0.0.1", args.port), service, args.public_origin, args.log_directory
    )
    print(f"RPG multijoueur : http://127.0.0.1:{server.server_address[1]}", flush=True)
    try:
        server.serve_forever(poll_interval=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        service.close()


if __name__ == "__main__":
    main()
