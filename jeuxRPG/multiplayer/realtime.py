import asyncio
import hashlib
import json
import logging
import os
import time
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response

from .browser_solo_assets import client_csp
from .json_protocol import object_json
from .local_state import LocalRateLimiter
from .protocol_types import PendingBatch, RuntimeMessage, RuntimeResponse
from .realtime_store import RuntimeStore
from .runtime_configuration import (
    account_auth_required,
    runtime_environment,
    runtime_mode,
)
from .server import CLIENT_STATIC
from .serverless import Application, validate_request_origin
from .service import GameError

HIDDEN_REFRESH_SECONDS = 20


def _subscribe_state(coordinator):
    subscribers = getattr(coordinator, "state_subscribers", None)
    if subscribers is None:
        subscribers = set()
        coordinator.state_subscribers = subscribers
    updates = asyncio.Queue(maxsize=1)
    subscribers.add(updates)
    return updates


def _notify_state_subscribers(coordinator):
    notifier = getattr(coordinator, "notify_state_changed", None)
    if callable(notifier):
        notifier()
        return
    for subscriber in tuple(getattr(coordinator, "state_subscribers", ())):
        if subscriber.empty():
            subscriber.put_nowait(True)


class Coordinator:
    def __init__(self, environment, store=None):
        self.environment = environment
        self.store = store
        self.fence = 0
        self.tasks = []
        self.lock = asyncio.Lock()
        self.save_lock = asyncio.Lock()
        self.start_lock = asyncio.Lock()
        self.started = False
        self.saving = None
        self.connections = 0
        self.handshakes = 0
        self.auth_slots = asyncio.Semaphore(2)
        self.password_limiter = LocalRateLimiter()
        self.save_failures = 0
        self.checkpoint_rejections = 0
        self.owner_recoveries = 0
        self.owner_pending_drops = 0
        self.state_subscribers = set()

    def notify_state_changed(self):
        for subscriber in tuple(self.state_subscribers):
            if subscriber.empty():
                subscriber.put_nowait(True)

    def owner(self):
        return self.store is not None

    async def start(self):
        async with self.start_lock:
            if self.started:
                return
            if self.store is None:
                self.store = await self.memory_call(RuntimeStore, self.environment)
            self.tasks.append(asyncio.create_task(self.ticker()))
            self.started = True

    async def memory_call(self, function, *args):
        task = asyncio.create_task(asyncio.to_thread(function, *args))
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            with suppress(Exception):
                await task
            raise

    async def execute(self, message: RuntimeMessage) -> RuntimeResponse:
        prepared = None
        store = None
        body = message.get("body")
        login = message.get("method") == "POST" and message.get("path") in (
            "/api/account/login",
            "/api/account/signup",
        )
        if login and isinstance(body, dict) and set(body) == {"username", "password"}:
            from .service import GameError

            async with self.auth_slots:
                async with self.lock:
                    if self.owner() and not getattr(self, "draining", False):
                        store = self.store
                if store is not None:
                    accepted = await self.memory_call(
                        self.password_limiter.accept,
                        ("password_work", message.get("peer", "unknown")),
                        10,
                    )
                    if not accepted:
                        return {
                            "status": 429,
                            "headers": {},
                            "body": {
                                "error": "rate_limit",
                                "message": "Trop de connexions. Réessayez dans une minute.",
                            },
                        }
                    try:
                        prepared = await self.memory_call(
                            store.service.prepare_account_login,
                            body["username"],
                            body["password"],
                            message["path"].endswith("signup"),
                        )
                    except GameError as error:
                        return {
                            "status": error.status,
                            "headers": {},
                            "body": {"error": error.code, "message": str(error)},
                        }
        async with self.lock:
            if (
                not self.owner()
                or getattr(self, "draining", False)
                or store is not None
                and self.store is not store
            ):
                return {
                    "status": 503,
                    "headers": {},
                    "body": {
                        "error": "unavailable",
                        "message": "Reconnexion du moteur en cours.",
                    },
                }
            result = await self.memory_call(self.store.request, message, prepared)
            result["headers"].update(
                {
                    "X-RPG-Save-Failures": str(self.save_failures),
                    "X-RPG-Checkpoint-Rejections": str(self.checkpoint_rejections),
                    "X-RPG-Owner-Recoveries": str(self.owner_recoveries),
                    "X-RPG-Owner-Pending-Drops": str(self.owner_pending_drops),
                }
            )
            if (
                message.get("method") == "POST"
                and message.get("path") == "/api/commands"
                and result["status"] < 300
            ):
                self.notify_state_changed()
            return result

    async def rpc(self, message: RuntimeMessage) -> RuntimeResponse:
        await self.start()
        return await self.execute(message)

    async def save(self, store, fence):
        async with self.save_lock:
            batch = store.pending_batch()
            if not batch:
                return
            await self.write_checkpoint(store, batch, fence)

    async def write_checkpoint(
        self, store: RuntimeStore, batch: PendingBatch, fence: int
    ) -> None:
        try:
            await asyncio.to_thread(store.persist, fence, batch)
            store.saved(batch)
        except Exception:
            self.save_failures += 1
            store.last_save_error = bool(store.pending)
            store.due = time.monotonic() + 5 if store.pending else None
            logging.getLogger(__name__).warning(
                "Sauvegarde différée ; changements conservés pour nouvelle tentative"
            )

    async def ticker(self):
        while True:
            await asyncio.sleep(0.2)
            if not self.owner():
                continue
            try:
                async with self.lock:
                    if not self.owner() or getattr(self, "draining", False):
                        continue
                    await self.memory_call(self.store.tick)
                    self.notify_state_changed()
                    if (
                        self.store.due is not None
                        and self.store.due <= time.monotonic()
                        and (self.saving is None or self.saving.done())
                    ):
                        self.saving = asyncio.create_task(
                            self.save(self.store, self.fence)
                        )
            except Exception:
                logging.getLogger(__name__).warning(
                    "Simulation interrompue ; nouvelle tentative au prochain tick"
                )

    async def close(self):
        tasks = self.tasks
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task
        if self.saving is not None:
            with suppress(Exception):
                await self.saving
        async with self.lock:
            if self.store:
                self.store.close()
                self.store = None
        self.started = False

    async def flush(self):
        if self.saving is not None and not self.saving.done():
            await self.saving
        async with self.lock:
            if not self.owner() or not self.store.pending:
                return
            store, fence = self.store, self.fence
        await self.save(store, fence)

    async def release(self):
        return


def _socket_origin_allowed(websocket, environment):
    host = websocket.headers.get("host", "")
    origin = websocket.headers.get("origin")
    scheme = (
        "https"
        if environment.get("VERCEL")
        else websocket.url.scheme.replace("ws", "http", 1)
    )
    allowed = {
        value
        for value in (
            environment.get("VERCEL_URL"),
            environment.get("VERCEL_PROJECT_PRODUCTION_URL"),
            environment.get("VERCEL_BRANCH_URL"),
            environment.get("RPG_PUBLIC_ORIGIN", "").removeprefix("https://"),
        )
        if value
    }
    if not environment.get("VERCEL"):
        allowed.add(
            host
            if host.startswith(("localhost:", "127.0.0.1:"))
            or host in ("testserver", "localhost", "127.0.0.1")
            else ""
        )
    return host in allowed and origin == scheme + "://" + host


async def _authenticate_socket(websocket, coordinator, trusted):
    raw = await asyncio.wait_for(websocket.receive_text(), 10)
    if len(raw.encode()) > 4096:
        await websocket.close(code=1009)
        return
    item = object_json(raw)
    headers = item.get("headers", {})
    if (
        item.get("type") != "authenticate"
        or not isinstance(headers, dict)
        or set(headers) != {"Authorization"}
        or not isinstance(headers["Authorization"], str)
    ):
        await websocket.close(code=1008)
        return
    identity = await coordinator.rpc(
        trusted(websocket, "/api/account/me", "GET", headers=headers)
    )
    if identity["status"] != 200:
        await websocket.close(code=1008)
        return
    authenticated = headers["Authorization"]
    await websocket.send_json({"type": "authenticated"})
    return authenticated


@dataclass
class SubscriptionState:
    subscription: dict | None = None
    paused: bool = False
    hidden_refresh_at: float = field(
        default_factory=lambda: time.monotonic() + HIDDEN_REFRESH_SECONDS
    )


async def _push_socket_state(state, websocket, coordinator, send, updates):
    while True:
        if state.paused:
            while not updates.empty():
                updates.get_nowait()
            wait = max(0, state.hidden_refresh_at - time.monotonic())
        else:
            wait = 0.25 if coordinator.owner() else 0.15
        with suppress(TimeoutError):
            await asyncio.wait_for(updates.get(), timeout=wait)
        if state.subscription is None:
            continue
        if state.paused and time.monotonic() < state.hidden_refresh_at:
            continue
        try:
            result = await coordinator.rpc(state.subscription)
        except (TimeoutError, RuntimeError, OSError):
            with suppress(RuntimeError, WebSocketDisconnect):
                await websocket.close(code=1012)
            return
        if result["status"] in (401, 403):
            await websocket.close(code=1008)
            return
        if state.paused:
            state.hidden_refresh_at = time.monotonic() + HIDDEN_REFRESH_SECONDS
            continue
        await send(
            {
                "type": "state",
                "subscription": state.subscription["subscription"],
                "result": result,
            }
        )
        if result["body"].get("bundle_protocol") == 1:
            state.subscription["headers"]["x-rpg-bundle-hashes"] = json.dumps(
                result["body"]["hashes"]
            )


def _set_socket_visibility(state, active, updates):
    state.paused = not active
    state.hidden_refresh_at = time.monotonic() + HIDDEN_REFRESH_SECONDS
    if not state.paused and updates.empty():
        updates.put_nowait(True)


async def _socket_connection(websocket, coordinator, environment, trusted):
    if not _socket_origin_allowed(websocket, environment):
        await websocket.close(code=1008)
        return
    if (
        coordinator.connections >= RuntimeStore.runtime_capacity()
        or coordinator.handshakes >= 16
    ):
        await websocket.close(code=1013)
        return
    coordinator.handshakes += 1
    authenticated = None
    try:
        await websocket.accept()
        if account_auth_required(environment):
            authenticated = await _authenticate_socket(websocket, coordinator, trusted)
            if authenticated is None:
                return
        if coordinator.connections >= RuntimeStore.runtime_capacity():
            await websocket.close(code=1013)
            return
    except (WebSocketDisconnect, TimeoutError, ValueError, RuntimeError):
        with suppress(RuntimeError, WebSocketDisconnect):
            await websocket.close(code=1008)
        return
    finally:
        coordinator.handshakes -= 1
    coordinator.connections += 1
    send_lock = asyncio.Lock()
    state = SubscriptionState()
    updates = _subscribe_state(coordinator)

    async def send(value):
        async with send_lock:
            await websocket.send_json(value)

    pusher = asyncio.create_task(
        _push_socket_state(state, websocket, coordinator, send, updates)
    )
    started = time.monotonic()
    window, count = started, 0
    try:
        while time.monotonic() - started < 280:
            raw = await asyncio.wait_for(websocket.receive_text(), 30)
            if len(raw.encode()) > 65536:
                await websocket.close(code=1009)
                return
            if time.monotonic() - window > 1:
                window, count = time.monotonic(), 0
            count += 1
            if count > 20:
                await websocket.close(code=1008)
                return
            item = object_json(raw)
            if item.get("type") == "visibility" and type(item.get("active")) is bool:
                _set_socket_visibility(state, item["active"], updates)
                await send({"type": "visibility", "active": not state.paused})
                continue
            if item.get("type") == "ping":
                await send({"type": "pong"})
                continue
            path = item.get("path", "")
            headers = item.get("headers", {})
            if (
                not isinstance(path, str)
                or len(path) > 256
                or not path.startswith("/api/")
                or path.startswith("/api/admin/")
                or path == "/api/ws"
                or not isinstance(headers, dict)
                or any(
                    not isinstance(k, str)
                    or len(k) > 64
                    or not isinstance(v, str)
                    or len(v) > 8192
                    for k, v in headers.items()
                )
            ):
                await websocket.close(code=1008)
                return
            if (
                item.get("method", "GET") not in ("GET", "POST")
                or authenticated
                and headers.get("Authorization", headers.get("authorization"))
                != authenticated
            ):
                await websocket.close(code=1008)
                return
            request = trusted(
                websocket,
                path,
                item.get("method", "GET"),
                item.get("body"),
                headers,
            )
            result = await coordinator.rpc(request)
            await send({"id": item.get("id"), "result": result})
            if path == "/api/state" and result["status"] == 200:
                state.subscription = {
                    **request,
                    "subscription": item.get("id"),
                    "headers": {
                        **request["headers"],
                        "x-rpg-bundles": "1",
                        "x-rpg-bundle-hashes": "",
                    },
                }
                if updates.empty():
                    updates.put_nowait(True)
    except (WebSocketDisconnect, TimeoutError, ValueError, RuntimeError):
        pass
    finally:
        pusher.cancel()
        with suppress(
            asyncio.CancelledError, WebSocketDisconnect, RuntimeError, TimeoutError
        ):
            await pusher
        coordinator.connections -= 1
        coordinator.state_subscribers.discard(updates)
        if coordinator.connections == 0:
            await coordinator.flush()
            await coordinator.release()
        with suppress(RuntimeError, WebSocketDisconnect):
            await websocket.close(code=1012)


def _register_socket(app, coordinator, environment, trusted):
    @app.websocket("/api/ws")
    async def socket(websocket: WebSocket):
        await _socket_connection(websocket, coordinator, environment, trusted)


def relay_request_origin(environment, host, headers):
    if not environment.get("VERCEL"):
        return host, headers
    public = environment.get("RPG_PUBLIC_ORIGIN", "")
    canonical = (
        urlsplit(public).netloc
        if public
        else environment.get("VERCEL_PROJECT_PRODUCTION_URL")
    )
    if not canonical:
        return host, headers
    return canonical, {
        **headers,
        **({"origin": "https://" + canonical} if "origin" in headers else {}),
    }


async def request_origin_error(request, error):
    return JSONResponse(
        {"error": error.code, "message": str(error)}, status_code=error.status
    )


def _trusted_request(connection, path, method, body, headers, environment):
    incoming = dict(connection.headers)
    forwarded = {
        key.lower(): value
        for key, value in (headers or incoming).items()
        if key.lower()
        in (
            "authorization",
            "x-rpg-chat-connection",
            "x-rpg-command-ack",
            "x-rpg-bundles",
            "x-rpg-bundle-hashes",
        )
    }
    for key in ("origin", "sec-fetch-site", "sec-fetch-mode", "sec-fetch-dest"):
        if key in incoming:
            forwarded[key] = incoming[key]
    host, forwarded = relay_request_origin(
        environment, incoming.get("host", ""), forwarded
    )
    return {
        "path": path,
        "method": method,
        "body": body,
        "headers": forwarded,
        "host": host,
        "peer": connection.client.host if connection.client else "unknown",
        "scheme": "https"
        if environment.get("VERCEL")
        else connection.url.scheme.replace("ws", "http", 1),
    }


def _static_response(request, path, result, content):
    if result["status"] == 200:
        web = Path(__file__).parent / "web"
        if path in ("", "admin"):
            assets = {
                value[0]
                for value in CLIENT_STATIC.values()
                if value[0].endswith((".js", ".css"))
            }
            assets.update({"admin.js", "admin.css"})
            for asset in sorted(assets):
                digest = hashlib.sha256((web / asset).read_bytes()).hexdigest()[:16]
                content = content.replace(
                    ('"/' + asset + '"').encode(),
                    ('"/' + asset + "?v=" + digest + '"').encode(),
                )
            result["headers"]["Content-Length"] = str(len(content))
            result["headers"]["Cache-Control"] = "no-cache"
        else:
            digest = hashlib.sha256(content).hexdigest()[:16]
            result["headers"]["Cache-Control"] = (
                "public, max-age=31536000, immutable"
                if request.query_params.get("v") == digest
                else "public, max-age=0, must-revalidate"
            )
            result["headers"]["ETag"] = '"' + digest + '"'
            if request.headers.get("if-none-match") == result["headers"]["ETag"]:
                result["headers"].pop("Content-Length", None)
                return Response(status_code=304, headers=result["headers"])
    return Response(content, status_code=result["status"], headers=result["headers"])


def build_coordinator(environment):
    if runtime_mode(environment) == "d1":
        from .d1_runtime import D1Coordinator

        return D1Coordinator(environment)
    if runtime_mode(environment) == "single":
        from .single_runtime import SingleCoordinator

        return SingleCoordinator(environment)
    return Coordinator(environment)


async def _runtime_ready(coordinator, mode):
    if mode == "d1":
        try:
            return await coordinator.ready()
        except Exception:
            return False
    return (
        coordinator.owner()
        and not getattr(coordinator, "draining", False)
        and not coordinator.store.last_save_error
    )


def _runtime_health(environment):
    from .storage_configuration import database_backend

    result = {"status": "ok", "database_backend": database_backend(environment)}
    if runtime_mode(environment) == "d1":
        result["runtime"] = "d1-transaction"
    if environment.get("RPG_RELEASE_SHA"):
        result["release"] = environment["RPG_RELEASE_SHA"]
    return result


def create_app(environment=None, coordinator=None):
    environment = runtime_environment(
        os.environ if environment is None else environment
    )
    mode = runtime_mode(environment)
    coordinator = coordinator or build_coordinator(environment)
    static = Application(environment=environment)

    @asynccontextmanager
    async def lifespan(app):
        if mode == "single":
            await coordinator.start()
        try:
            yield
        finally:
            await coordinator.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.coordinator = coordinator
    app.add_exception_handler(GameError, request_origin_error)

    @app.middleware("http")
    async def response_security(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Content-Security-Policy",
            client_csp(request.url.path),
        )
        if environment.get("VERCEL"):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response

    def trusted(connection, path, method, body=None, headers=None):
        return _trusted_request(connection, path, method, body, headers, environment)

    @app.get("/health")
    async def healthcheck():
        return JSONResponse(_runtime_health(environment))

    _register_socket(app, coordinator, environment, trusted)

    @app.get("/ready")
    async def readiness():
        available = await _runtime_ready(coordinator, mode)
        return JSONResponse(
            {"status": "ready" if available else "unavailable"},
            status_code=200 if available else 503,
        )

    @app.api_route("/{path:path}", methods=["GET", "POST"])
    async def http(request: Request, path: str):
        if path == "api/classes":
            from .catalogue import catalogue

            return JSONResponse(catalogue())
        if path.startswith("api/"):
            validate_request_origin(
                environment,
                {
                    "wsgi.url_scheme": request.url.scheme,
                    **{
                        "HTTP_" + key.upper().replace("-", "_"): value
                        for key, value in request.headers.items()
                    },
                },
                "/" + path,
                request.method,
            )
            try:
                raw = await request.body()
                if len(raw) > 65536:
                    return JSONResponse(
                        {"error": "too_large", "message": "Requête trop volumineuse."},
                        status_code=413,
                    )
                message = trusted(
                    request,
                    "/" + path + ("?" + request.url.query if request.url.query else ""),
                    request.method,
                    object_json(raw) if raw else None,
                )
                result = await coordinator.rpc(message)
                if (
                    request.method == "POST"
                    and result["status"] < 300
                    and coordinator.owner()
                    and not coordinator.connections
                ):
                    await coordinator.flush()
                if coordinator.owner() and not coordinator.connections:
                    await coordinator.release()
                headers = {
                    key: value
                    for key, value in result["headers"].items()
                    if key.lower() != "content-length"
                }
                return JSONResponse(
                    result["body"], status_code=result["status"], headers=headers
                )
            except (ValueError, UnicodeError, RecursionError):
                return JSONResponse(
                    {"error": "invalid_json", "message": "JSON invalide."},
                    status_code=400,
                )
            except Exception:
                return JSONResponse(
                    {
                        "error": "unavailable",
                        "message": "Moteur temps réel indisponible.",
                    },
                    status_code=503,
                )
        static_paths = {key.removeprefix("/") for key in CLIENT_STATIC}
        static_paths.update({"admin", "admin.js", "admin.css"})
        if path not in static_paths:
            return Response(status_code=404)
        result = {}

        def start(status, headers):
            result.update(status=int(status.split()[0]), headers=dict(headers))

        environment_wsgi = {
            "PATH_INFO": "/" + path,
            "REQUEST_METHOD": request.method,
            "HTTP_HOST": request.headers.get("host", ""),
            "wsgi.url_scheme": "https"
            if environment.get("VERCEL")
            else request.url.scheme,
        }
        for key, value in request.headers.items():
            environment_wsgi["HTTP_" + key.upper().replace("-", "_")] = value
        content = b"".join(static(environment_wsgi, start))
        return _static_response(request, path, result, content)

    return app
