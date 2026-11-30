"""Download over real HTTP, import in the Pyodide worker and reopen offline."""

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
    from jeuxRPG.multiplayer import narrative
    from jeuxRPG.multiplayer.server import RPGServer
    from jeuxRPG.multiplayer.service import GameService

    with tempfile.TemporaryDirectory(prefix="rpg-online-export-") as directory:
        service = GameService(
            Path(directory) / "online.sqlite3", log_directory=Path(directory) / "logs"
        )
        server = None
        try:
            account = service.account_login(
                "ExportLocalTest", secrets.token_urlsafe(24), signup=True
            )
            service.account_character(
                account["token"], "create", name="Aurore", class_name="Knight"
            )
            session = service.command(
                account["token"], uuid.uuid4().hex, "tutorial", field_mode=True
            )["session"]
            room, player = session["id"], session["me"]
            party = json.loads(
                service.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?", (room,)
                ).fetchone()[0]
            )
            party["gold"][player] = 2345
            party["inventory"][player] = {"peau": 7}
            narrative.state(party, player)["facts"].append("export_browser_proof")
            service.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (json.dumps(party), room),
            )
            server = RPGServer(
                ("127.0.0.1", 0), service, log_directory=Path(directory) / "logs"
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            result = subprocess.run(
                ["node", str(root / "test/e2e/browser/verify_online_save_browser.cjs")],
                input=json.dumps(
                    {
                        "url": f"http://127.0.0.1:{server.server_port}",
                        "token": account["token"],
                        "download": str(Path(directory) / "copy.sqlite3"),
                    }
                ),
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=150,
            )
            print(result.stdout)
            if result.returncode:
                raise RuntimeError(result.stderr)
            saved = json.loads(
                service.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?", (room,)
                ).fetchone()[0]
            )
            assert saved["gold"][player] == 2345
            assert saved["inventory"][player] == {"peau": 7}
        finally:
            if server:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()
            service.close()


if __name__ == "__main__":
    main()
