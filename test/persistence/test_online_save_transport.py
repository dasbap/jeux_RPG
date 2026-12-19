import base64
import json
import threading
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
import test_serverless
from fastapi.testclient import TestClient

from jeuxRPG.multiplayer.browser_solo import SoloGame
from jeuxRPG.multiplayer.realtime import Coordinator, create_app
from jeuxRPG.multiplayer.realtime_store import RuntimeStore
from jeuxRPG.multiplayer.server import RPGServer
from jeuxRPG.multiplayer.serverless import Application
from jeuxRPG.multiplayer.service import GameService


@pytest.fixture(params=["http", "wsgi", "asgi"])
def client(request, tmp_path):
    database = tmp_path / "transport.sqlite3"
    if request.param == "wsgi":
        app = Application(lambda: GameService(database), {})
        yield lambda path, body=None, token=None, method=None: test_serverless.request(
            app, path, method or ("POST" if body is not None else "GET"), body, token
        )
    elif request.param == "asgi":
        environment = {"RPG_RUNTIME_MODE": "single"}
        store = RuntimeStore(environment)
        with TestClient(
            create_app(environment, Coordinator(environment, store=store)),
            base_url="http://localhost",
        ) as browser:

            def call(path, body=None, token=None, method=None):
                response = browser.request(
                    method or ("POST" if body is not None else "GET"),
                    path,
                    json=body,
                    headers={"Authorization": "Bearer " + token} if token else {},
                )
                return {
                    "status": response.status_code,
                    "body": response.json(),
                    "headers": response.headers,
                }

            yield call
    else:
        service = GameService(database)
        server = RPGServer(("127.0.0.1", 0), service, log_directory=tmp_path / "logs")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def call(path, body=None, token=None, method=None):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            message = Request(
                f"http://127.0.0.1:{server.server_port}" + path,
                json.dumps(body).encode() if body is not None else None,
                headers,
                method=method or ("POST" if body is not None else "GET"),
            )
            try:
                response = urlopen(message, timeout=30)
            except HTTPError as error:
                response = error
            with response:
                return {
                    "status": response.status,
                    "body": json.load(response),
                    "headers": response.headers,
                }

        try:
            yield call
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
            service.close()


def test_online_download_and_reverse_import_denied(client):
    result = client("/api/account/export-solo")
    assert result["status"] == 401
    account = client(
        "/api/account/signup",
        {"username": "Exporteur", "password": "transport-export-password"},
    )["body"]
    token = account["token"]
    assert (
        client(
            "/api/account/character",
            {"action": "create", "name": "Exporteur", "class_name": "Knight"},
            token,
        )["status"]
        == 200
    )
    started = client(
        "/api/commands",
        {"request_id": uuid.uuid4().hex, "action": "tutorial", "params": {}},
        token,
    )
    assert started["status"] == 200
    exported = client("/api/account/export-solo", token=token)
    assert exported["status"] == 200
    assert (
        exported["headers"].get(
            "cache-control", exported["headers"].get("Cache-Control")
        )
        == "no-store"
    )
    solo = SoloGame(base64.b64decode(exported["body"]["data"]))
    try:
        local_token = solo.selected_token()
        assert solo.characters()["characters"][0]["name"] == "Exporteur"
        assert client("/api/state", token=local_token)["status"] == 401
    finally:
        solo.close()
    before = client("/api/state", token=token)["body"]["session"]["tutorial"][
        "players"
    ][0]
    assert client(
        "/api/account/import-solo", {"save": exported["body"]["data"]}, token
    )["status"] in (403, 404, 413)
    # Small forged states must also be refused by action validation, not only by size limits.
    payload = {"save": "local-save-fragment", "gold": 999999}
    for path in (
        "/api/account/import-solo",
        "/api/save/import",
        "/api/account/export-solo",
    ):
        response = client(path, payload, token)
        assert response["status"] in (400, 403, 404, 413)
    assert (
        client("/api/account/character", {"action": "import", **payload}, token)[
            "status"
        ]
        == 400
    )
    assert (
        client(
            "/api/commands",
            {
                "request_id": uuid.uuid4().hex,
                "action": "import_save",
                "params": payload,
            },
            token,
        )["status"]
        == 400
    )
    after = client("/api/state", token=token)["body"]["session"]["tutorial"]["players"][
        0
    ]
    assert after["gold"] == before["gold"]
    assert after["inventory"] == before["inventory"]
