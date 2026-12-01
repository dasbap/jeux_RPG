import asyncio
import io
import json
import os
import time
import uuid
import zipfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from websockets.asyncio.client import connect


def deployment_headers(headers=None):
    result = dict(headers or {})
    bypass = os.environ.get("VERCEL_AUTOMATION_BYPASS_SECRET")
    if bypass:
        result["x-vercel-protection-bypass"] = bypass
    return result


def deployment_request(url, data=None, headers=None):
    return Request(url, data=data, headers=deployment_headers(headers))


def deployment_error_code(error):
    try:
        payload = json.loads(error.read(4096))
    except (ValueError, UnicodeError):
        return "unknown"
    code = payload.get("error") if isinstance(payload, dict) else None
    return (
        code
        if code
        in (
            "invalid_host",
            "invalid_origin",
            "unauthorized",
            "unavailable",
            "rate_limited",
        )
        else "unknown"
    )


async def verify_realtime(base, catalogue, token):
    async with connect(
        base.replace("https://", "wss://") + "/api/ws",
        origin=base,
        additional_headers=deployment_headers(),
        open_timeout=30,
    ) as socket:
        await socket.send(
            json.dumps(
                {
                    "type": "authenticate",
                    "headers": {"Authorization": "Bearer " + token},
                }
            )
        )
        if (
            json.loads(await asyncio.wait_for(socket.recv(), 15)).get("type")
            != "authenticated"
        ):
            raise RuntimeError("Authentification WebSocket refusée")
        sequence = 0

        async def rpc(path, body=None, token=None):
            nonlocal sequence
            sequence += 1
            identifier = str(sequence)
            await socket.send(
                json.dumps(
                    {
                        "id": identifier,
                        "path": path,
                        "method": "POST" if body else "GET",
                        "body": body,
                        "headers": {"authorization": "Bearer " + token}
                        if token
                        else {},
                    }
                )
            )
            while True:
                result = json.loads(await asyncio.wait_for(socket.recv(), 30))
                if result.get("id") == identifier:
                    return result["result"]

        tutorial = await rpc(
            "/api/commands",
            {"request_id": uuid.uuid4().hex, "action": "tutorial", "params": {}},
            token,
        )
        if tutorial["status"] != 200:
            raise RuntimeError("Tutoriel WebSocket refusé")
        for _ in range(4):
            state = await rpc("/api/state", token=token)
            timing = state["headers"].get("Server-Timing", "")
            runtime = state["headers"].get("X-RPG-Runtime")
            expected_trips = (
                state["headers"].get("X-RPG-D1-Trips", "0")
                if runtime == "d1-transaction"
                else "0"
            )
            if (
                state["status"] != 200
                or runtime not in ("memory", "d1-transaction")
                or f'trips;desc="{expected_trips}"' not in timing
            ):
                raise RuntimeError("Etat du moteur ou persistance inattendus")
        for _attempt in range(12):
            await asyncio.sleep(1)
            state = await rpc("/api/state", token=token)
            if state["headers"].get("X-RPG-Save-Pending") == "0":
                break
        if state["headers"].get("X-RPG-Save-Pending") != "0":
            raise RuntimeError("Sauvegarde initiale du tutoriel non terminée")
        print("WebSocket, tutoriel et sauvegarde du moteur verifies.")


def deployment_base(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or not parsed.hostname.endswith("-dasbaps-projects.vercel.app")
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise SystemExit("URL de déploiement inattendue")
    return url.rstrip("/")


def verify_release(base, expected_release):
    try:
        with urlopen(deployment_request(base + "/health"), timeout=30) as response:
            if response.headers.get_content_type() != "application/json":
                raise SystemExit(
                    "Healthcheck non JSON : vérifier Deployment Protection et le secret GitHub VERCEL_AUTOMATION_BYPASS_SECRET."
                )
            try:
                payload = json.load(response)
            except (ValueError, UnicodeError):
                raise SystemExit(
                    "Healthcheck JSON invalide ; promotion refusée."
                ) from None
    except HTTPError as error:
        if error.code in (401, 403):
            raise SystemExit(
                f"Healthcheck HTTP {error.code} : vérifier Deployment Protection et le secret GitHub VERCEL_AUTOMATION_BYPASS_SECRET."
            ) from None
        raise SystemExit(
            f"Healthcheck HTTP {error.code} ; promotion refusée."
        ) from None
    if not isinstance(payload, dict) or payload.get("release") != expected_release:
        raise SystemExit("Le déploiement ne correspond pas au commit attendu")
    expected_backend = os.environ.get("RPG_EXPECTED_DATABASE_BACKEND")
    if expected_backend and payload.get("database_backend") != expected_backend:
        raise SystemExit("Le déploiement ne correspond pas au stockage attendu")


def main():
    base = deployment_base(
        Path("deployment-url.txt").read_text().strip().splitlines()[-1]
    )
    expected_release = os.environ.get("RPG_EXPECTED_RELEASE")
    if expected_release:
        verify_release(base, expected_release)
    solo_only = os.environ.get("RPG_RELEASE_MODE") == "solo"
    for route, expected in (
        ("/", 200),
        ("/app_core.js", 200),
        ("/app_world.js", 200),
        ("/app_skills.js", 200),
        ("/app_tutorial.js", 200),
        ("/app_battle.js", 200),
        ("/app_camera.js", 200),
        ("/app_social.js", 200),
        ("/app.js", 200),
        ("/app_bootstrap.js", 200),
        ("/app_session.js", 200),
        ("/app_modes.js", 200),
        ("/solo_transport.js", 200),
        ("/solo_worker.js", 200),
        ("/solo-engine.zip", 200),
        ("/mobile_controls.js", 200),
        ("/admin", 200),
        ("/admin.js", 200),
        ("/api/classes", 200),
        ("/api/admin/accounts", 503 if solo_only else 401),
    ):
        status = None
        error_code = "unknown"
        for attempt in range(3):
            try:
                headers = {"Origin": base}
                if route in ("/", "/admin"):
                    headers.update(
                        {
                            "Sec-Fetch-Site": "cross-site",
                            "Sec-Fetch-Mode": "navigate",
                            "Sec-Fetch-Dest": "document",
                            "Referer": "https://vercel.com/",
                        }
                    )
                with urlopen(
                    deployment_request(base + route, headers=headers), timeout=30
                ) as response:
                    status = response.status
                    body = response.read(2 * 1024 * 1024)
                    if route == "/solo-engine.zip":
                        with zipfile.ZipFile(io.BytesIO(body)) as archive:
                            if (
                                "jeuxRPG/multiplayer/browser_solo.py"
                                not in archive.namelist()
                            ):
                                raise SystemExit("Moteur solo absent du déploiement")
                    if (
                        route == "/solo_worker.js"
                        and "wasm-unsafe-eval"
                        not in response.headers.get("Content-Security-Policy", "")
                    ):
                        raise SystemExit(
                            "Compilation WebAssembly solo interdite par la CSP"
                        )
                    if route == "/api/classes":
                        if "application/json" not in response.headers.get(
                            "Content-Type", ""
                        ):
                            raise SystemExit(
                                "API de classes inaccessible : réponse non JSON"
                            )
                        catalogue = json.loads(body)
                        if not isinstance(catalogue, list) or not catalogue:
                            raise SystemExit("Catalogue de classes invalide")
            except HTTPError as error:
                status = error.code
                error_code = deployment_error_code(error)
            except (URLError, TimeoutError):
                status = None
            if status == expected:
                break
            if attempt < 2:
                time.sleep(5)
        if status != expected:
            raise SystemExit(
                f"Vérification échouée : {route}, HTTP {status}, attendu {expected}, code {error_code}"
            )
        print(f"Route vérifiée : {route}, HTTP {status}")
    if solo_only:
        print(
            "Version, interface, moteur solo et indisponibilité du mode en ligne vérifiés. Publication solo uniquement."
        )
        return
    username = "verify_" + uuid.uuid4().hex[:12]
    password = uuid.uuid4().hex + uuid.uuid4().hex
    registration = json.dumps({"username": username, "password": password}).encode()
    with urlopen(
        deployment_request(
            base + "/api/account/signup",
            data=registration,
            headers={"Content-Type": "application/json", "Origin": base},
        ),
        timeout=30,
    ) as response:
        if response.status != 201:
            raise SystemExit("Inscription en production refusée")
        account = json.load(response)
    character = json.dumps(
        {"action": "create", "name": "Vérification", "class_name": catalogue[0]["id"]}
    ).encode()
    with urlopen(
        deployment_request(
            base + "/api/account/character",
            data=character,
            headers={
                "Authorization": "Bearer " + account["token"],
                "Content-Type": "application/json",
                "Origin": base,
            },
        ),
        timeout=30,
    ) as response:
        selected = json.load(response)
        if not selected.get("selected"):
            raise SystemExit("Création de personnage refusée")
    with urlopen(
        deployment_request(
            base + "/api/state",
            headers={"Authorization": "Bearer " + account["token"], "Origin": base},
        ),
        timeout=30,
    ) as response:
        state = json.load(response)
        if response.status != 200 or not state.get("player"):
            raise SystemExit("Reprise du compte en production refusée")
    print(
        "Comptes par mot de passe et personnage vérifiés, sans afficher les identifiants secrets."
    )
    print("Jeu et panneau admin disponibles ; accès admin anonyme refusé.")
    asyncio.run(verify_realtime(base, catalogue, account["token"]))


if __name__ == "__main__":
    main()
