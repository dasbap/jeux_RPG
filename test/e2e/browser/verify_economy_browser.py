"""Real HTTP commerce with isolated accounts and a browser; never a client build."""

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
    from jeuxRPG.multiplayer import content, fields, narrative, tutorial
    from jeuxRPG.multiplayer.local_state import PresenceRegistry
    from jeuxRPG.multiplayer.server import RPGServer
    from jeuxRPG.multiplayer.service import GameService

    with tempfile.TemporaryDirectory(prefix="rpg-economy-") as directory:
        service = GameService(
            Path(directory) / "test.sqlite3",
            presence_registry=PresenceRegistry(),
            log_directory=str(Path(directory) / "logs"),
        )
        server = None
        try:
            account = service.account_login(
                "EconomyLocalTest", secrets.token_urlsafe(24), signup=True
            )
            service.account_character(
                account["token"], "create", name="Marchandage", class_name="Knight"
            )
            session = service.command(account["token"], uuid.uuid4().hex, "tutorial")[
                "session"
            ]
            player = session["me"]
            party = tutorial.new_party(
                [{"id": player, "name": "Marchandage", "class_name": "Knight"}]
            )
            key, site = next(
                (key, site)
                for key, data in fields.MAPS.items()
                for site in data["sites"]
                if site["id"] == "marchand_brume"
            )
            party.update(field_mode=True, step="complete", combat_step="complete")
            fields.enter(party, key, site["position"], service.clock.now())
            party["gold"][player] = 1990
            party["inventory"][player]["peau"] = 5
            quest = content.DATA["quests"][0]
            narrative.state(party, player)["quests"][quest["id"]] = {
                "status": "completed",
                "progress": quest["count"],
                "completions": 1,
            }
            service.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (json.dumps(party), session["id"]),
            )
            server = RPGServer(
                ("127.0.0.1", 0), service, log_directory=str(Path(directory) / "logs")
            )
            threading.Thread(target=server.serve_forever, daemon=True).start()
            result = subprocess.run(
                ["node", str(root / "test/e2e/browser/verify_economy_browser.cjs")],
                input=json.dumps(
                    {
                        "url": f"http://127.0.0.1:{server.server_address[1]}",
                        "token": account["token"],
                        "quest": quest["id"],
                        "reward": quest["reward_bronze"],
                        "materials": len(content.DATA["economy"]),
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
            assert (
                saved["gold"][player] == 1994
                and saved["inventory"][player]["peau"] == 3
            )
            print(
                "Commerce API : quantités, conversions argent/or, sauvegarde et ancien contrat non repayé vérifiés."
            )
        finally:
            if server:
                server.shutdown()
                server.server_close()
            service.close()


if __name__ == "__main__":
    main()
