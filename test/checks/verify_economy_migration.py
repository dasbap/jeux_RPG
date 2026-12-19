"""Open a save made with the pre-economy catalogue, without touching user saves."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main(baseline="a0303c3"):
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="rpg-old-economy-") as directory:
        temporary = Path(directory)
        for name in ("world", "content", "classes", "mobs", "encounters"):
            data = subprocess.check_output(
                ["git", "show", f"{baseline}:jeuxRPG/maps/{name}.json"], cwd=root
            )
            (temporary / (name + ".json")).write_bytes(data)
        saved_path = temporary / "before.sqlite3"
        code = """
import json,sys,uuid
from pathlib import Path
from jeuxRPG.multiplayer.browser_solo import SoloGame
from jeuxRPG.multiplayer import content,narrative
game=SoloGame()
account=game.choose({'action':'create','name':'Ancienne monnaie','class_name':'Knight'})
session=game.service.command(account['token'],uuid.uuid4().hex,'tutorial')['session']
room,player=session['id'],session['me']
party=json.loads(game.db.execute('SELECT data FROM tutorials WHERE session_id=?',(room,)).fetchone()[0])
party['gold'][player]=2345
party['inventory'][player]['peau']=7
quest=content.DATA['quests'][0]
narrative.state(party,player)['quests'][quest['id']]={'status':'completed','progress':quest['count'],'completions':1}
game.db.execute('UPDATE tutorials SET data=? WHERE session_id=?',(json.dumps(party),room))
Path(sys.argv[1]).write_bytes(game.save());game.close()
"""
        subprocess.run(
            [sys.executable, "-c", code, str(saved_path)],
            cwd=root,
            env={
                **os.environ,
                "RPG_MAPS_FILE": str(temporary),
                "RPG_CONTENT_FILE": str(temporary / "content.json"),
                "RPG_CLASSES_FILE": str(temporary / "classes.json"),
            },
            check=True,
            capture_output=True,
            text=True,
        )
        os.environ["RPG_MAPS_FILE"] = str(root / "jeuxRPG/maps")
        from jeuxRPG.multiplayer.browser_solo import SoloGame

        game = SoloGame(saved_path.read_bytes())
        try:
            state = game.service.state(game.selected_token())["session"]["tutorial"]
            player = state["players"][0]
            assert player["gold"] == 2345 and player["inventory"]["peau"] == 7
            assert player["coins"] == {"gold": 1, "silver": 17, "bronze": 5}
            assert len(player["market"]) == 177
            assert state["quest_journal"][0]["status"] == "completed"
            assert state["quest_journal"][0]["reward_bronze"] > 0
            assert (
                game.service.state(game.selected_token())["session"]["tutorial"][
                    "players"
                ][0]["gold"]
                == 2345
            )
        finally:
            game.close()
    print(
        json.dumps(
            {
                "passed": True,
                "baseline": baseline,
                "bronze_preserved": 2345,
                "materials_preserved": 7,
                "no_retroactive_quest_payment": True,
                "new_market": 177,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", default="a0303c3")
    main(parser.parse_args().baseline)
