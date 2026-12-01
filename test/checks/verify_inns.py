"""Exercise real inn API, browser and SQLite persistence without a client build."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import json
import os
import secrets
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[2]
    os.environ["RPG_MAPS_FILE"] = str(root / "jeuxRPG/maps")
    from jeuxRPG.multiplayer import fields, inns, tutorial
    from jeuxRPG.multiplayer.local_state import PresenceRegistry
    from jeuxRPG.multiplayer.server import RPGServer
    from jeuxRPG.multiplayer.service import GameService

    with tempfile.TemporaryDirectory(prefix="rpg-inn-") as directory:
        service = GameService(
            Path(directory) / "test.sqlite3",
            presence_registry=PresenceRegistry(),
            log_directory=str(Path(directory) / "logs"),
        )
        server = None
        try:
            account = service.account_login(
                "InnLocalTest", secrets.token_urlsafe(24), signup=True
            )
            service.account_character(
                account["token"], "create", name="Voyageur", class_name="Knight"
            )
            session = service.command(account["token"], uuid.uuid4().hex, "tutorial")[
                "session"
            ]
            player = session["me"]
            party = tutorial.new_party(
                [{"id": player, "name": "Voyageur", "class_name": "Knight"}]
            )
            inn = inns.catalogue()["inn_rosee"]
            party["field_mode"] = True
            fields.enter(party, inn["map"], inn["position"], service.clock.now())
            party["gold"][player] = 2000
            service.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (json.dumps(party), session["id"]),
            )
            server = RPGServer(
                ("127.0.0.1", 0), service, log_directory=str(Path(directory) / "logs")
            )
            threading.Thread(target=server.serve_forever, daemon=True).start()
            result = subprocess.run(
                ["node", str(root / "test/e2e/browser/verify_inns_browser.cjs")],
                input=json.dumps(
                    {
                        "url": f"http://127.0.0.1:{server.server_address[1]}",
                        "token": account["token"],
                    }
                ),
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=100,
            )
            print(result.stdout)
            if result.returncode:
                raise RuntimeError(result.stderr)
            saved = json.loads(
                service.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
                ).fetchone()[0]
            )
            assert saved["gold"][player] == 20
            point = saved["inns"][player]["respawn"]
            assert point["inn"] == inn["id"]
            expiry = saved["inns"][player]["rooms"][inn["id"]]["until"]
            assert expiry > service.clock.now()
            # Defeat elsewhere must return to the inn even after room expiry.
            fields.enter(saved, "clearing", [1, 10], service.clock.now())
            assert inns.return_after_defeat(saved, expiry + 1)
            assert saved["field_map"] == inn["map"]
            assert saved["battle"]["players"][player]["position"] == inn["position"]
            print(
                "Inn API, exact gold change, seven-day room, reload and respawn verified."
            )
        finally:
            if server:
                server.shutdown()
                server.server_close()
            service.close()


if __name__ == "__main__":
    main()
