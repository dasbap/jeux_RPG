"""Verify local municipal consultations through the source client, without a build."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[3]))


import json
import os
import secrets
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[3]
    os.environ["RPG_MAPS_FILE"] = str(root / "jeuxRPG/maps")
    from jeuxRPG.multiplayer import fields
    from jeuxRPG.multiplayer.local_state import PresenceRegistry
    from jeuxRPG.multiplayer.server import RPGServer
    from jeuxRPG.multiplayer.service import GameService

    with tempfile.TemporaryDirectory(prefix="rpg-municipal-") as temporary:
        logs = str(Path(temporary) / "logs")
        service = GameService(
            Path(temporary) / "game.sqlite3",
            presence_registry=PresenceRegistry(),
            living_world=True,
            log_directory=logs,
        )
        server = None
        try:
            cases = []
            for index, (kind, map_id) in enumerate(
                (
                    ("street", "rosee_prairies"),
                    ("administration", "rosee"),
                    ("warehouse", "brume"),
                )
            ):
                account = service.account_login(
                    "MunicipalTest" + str(index), secrets.token_urlsafe(24), signup=True
                )
                service.account_character(
                    account["token"], "create", name="Aelys", class_name="Knight"
                )
                session = service.command(
                    account["token"], uuid.uuid4().hex, "tutorial", field_mode=True
                )["session"]
                party = json.loads(
                    service.db.execute(
                        "SELECT data FROM tutorials WHERE session_id=?",
                        (session["id"],),
                    ).fetchone()[0]
                )
                position = (
                    [2, 2]
                    if kind == "street"
                    else next(
                        site["position"]
                        for site in fields.MAPS[map_id]["sites"]
                        if site.get("municipal_service") == kind
                    )
                )
                fields.enter(party, map_id, position, service.clock.now())
                service.db.execute(
                    "UPDATE tutorials SET data=? WHERE session_id=?",
                    (json.dumps(party), session["id"]),
                )
                cases.append({"kind": kind, "token": account["token"]})
            server = RPGServer(("127.0.0.1", 0), service, log_directory=logs)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            result = subprocess.run(
                ["node", str(Path(__file__).with_suffix(".cjs"))],
                input=json.dumps(
                    {"url": f"http://127.0.0.1:{server.server_port}", "cases": cases}
                ),
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=150,
                cwd=root,
            )
            print(result.stdout)
            if result.returncode:
                raise RuntimeError(result.stderr)
        finally:
            if server:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()
            service.close()


if __name__ == "__main__":
    main()
