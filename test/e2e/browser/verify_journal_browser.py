"""Exercise the real journal UI with a temporary game, without preparing a client."""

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
    from jeuxRPG.multiplayer import cartography, content, fields, forge, narrative
    from jeuxRPG.multiplayer.local_state import PresenceRegistry
    from jeuxRPG.multiplayer.server import RPGServer
    from jeuxRPG.multiplayer.service import GameService

    with tempfile.TemporaryDirectory(prefix="rpg-journal-") as temporary:
        directory = Path(temporary)
        service = GameService(
            directory / "game.sqlite3",
            log_directory=str(directory / "logs"),
            presence_registry=PresenceRegistry(),
        )
        server = None
        try:
            account = service.account_login(
                "JournalLocalTest", secrets.token_urlsafe(24), signup=True
            )
            service.account_character(
                account["token"], "create", name="Aelys", class_name="Knight"
            )
            session = service.command(
                account["token"], uuid.uuid4().hex, "tutorial", field_mode=True
            )["session"]
            player = session["me"]
            party = json.loads(
                service.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
                ).fetchone()[0]
            )
            map_id, site = next(
                (key, site)
                for key, definition in fields.MAPS.items()
                for site in definition.get("sites", [])
                if site["id"] == "marchand_rosee"
            )
            fields.enter(party, map_id, site["position"], service.clock.now())
            party["seen_mobs"] = ["goblin", "orc", "dragon_whelp"]
            party["visited"] = ["clearing", "rosee", "forest", "brume"]
            for explored_map in party["visited"]:
                cartography.explore(party, explored_map)
            cartography.learn(party, player, ["lisiere"], "journal-ui-test")
            party["gold"][player] = 500
            party["stored_equipment"][player] = {
                recipe: forge.piece(recipe, 2)
                for recipe in ("casque", "veste", "bottes")
            }
            materials = sorted(
                {item for recipe in forge.RECIPES.values() for item in recipe["cost"]}
            )[:7]
            party["inventory"][player] = {
                item: index + 3 for index, item in enumerate(materials)
            }
            states = narrative.state(party, player)["quests"]
            for index, quest in enumerate(content.DATA["quests"][:4]):
                states[quest["id"]] = {
                    "status": "active",
                    "progress": 0 if index else quest["count"],
                }
            service.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (json.dumps(party), session["id"]),
            )
            server = RPGServer(
                ("127.0.0.1", 0), service, log_directory=str(directory / "logs")
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                result = subprocess.run(
                    ["node", str(Path(__file__).with_suffix(".cjs"))],
                    input=json.dumps(
                        {
                            "url": f"http://127.0.0.1:{server.server_port}",
                            "token": account["token"],
                        }
                    ),
                    text=True,
                    encoding="utf-8",
                    capture_output=True,
                    timeout=300,
                    cwd=root,
                )
            except subprocess.TimeoutExpired as error:
                stdout = error.stdout or ""
                stderr = error.stderr or ""
                if isinstance(stdout, bytes):
                    stdout = stdout.decode("utf-8", errors="replace")
                if isinstance(stderr, bytes):
                    stderr = stderr.decode("utf-8", errors="replace")
                if stdout:
                    print(stdout, end="")
                if stderr:
                    print(stderr, file=_sys.stderr, end="")
                raise RuntimeError(
                    "Le test navigateur du journal dépasse le délai de 300 secondes"
                ) from error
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
