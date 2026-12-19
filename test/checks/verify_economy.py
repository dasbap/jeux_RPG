"""Exercise current bronze rewards, markets and a solo save without a build."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import json
import os
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ["RPG_MAPS_FILE"] = str(ROOT / "jeuxRPG/maps")


def read_party(game, room):
    return json.loads(
        game.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (room,)
        ).fetchone()[0]
    )


def write_party(game, room, party):
    game.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?", (json.dumps(party), room)
    )


def verify():
    from jeuxRPG.multiplayer import content, fields
    from jeuxRPG.multiplayer.browser_solo import SoloGame
    from jeuxRPG.multiplayer.service import GameError

    game = SoloGame()
    try:
        account = game.choose(
            {"action": "create", "name": "Commerce", "class_name": "Knight"}
        )
        token = account["token"]
        session = game.service.command(token, uuid.uuid4().hex, "tutorial")["session"]
        room, player = session["id"], session["me"]

        def command(action, **params):
            return game.service.command(
                token,
                uuid.uuid4().hex,
                action,
                session_id=room,
                revision=game.service.state(token)["session"]["revision"],
                **params,
            )

        def at(identifier):
            key, site = next(
                (key, site)
                for key, data in fields.MAPS.items()
                for site in data["sites"]
                if site["id"] == identifier
            )
            party = read_party(game, room)
            party.update(field_mode=True, step="complete", combat_step="complete")
            fields.enter(party, key, site["position"], game.service.clock.now())
            write_party(game, room, party)

        quest = content.DATA["quests"][0]
        at(quest["npc"])
        command("story", npc=quest["npc"], choice="open")
        command("story", npc=quest["npc"], choice="accept:" + quest["id"])
        party = read_party(game, room)
        initial = party["gold"][player]
        for _ in range(quest["count"]):
            content.quest_event(party, "kill", quest["target"], quest["zone"])
        write_party(game, room, party)
        receipt = uuid.uuid4().hex
        params = {
            "session_id": room,
            "revision": game.service.state(token)["session"]["revision"],
            "npc": quest["npc"],
            "choice": "claim:" + quest["id"],
        }
        game.service.command(token, receipt, "story", **params)
        game.service.command(token, receipt, "story", **params)
        assert (
            read_party(game, room)["gold"][player] == initial + quest["reward_bronze"]
        )

        at("marchand_brume")
        party = read_party(game, room)
        party["gold"][player] = 1990
        party["inventory"][player]["peau"] = 5
        write_party(game, room, party)
        prices = {p["id"]: p for p in content.DATA["economy"]}
        assert set(content.gameplay()["materials"]) <= prices.keys()
        command(
            "sell",
            npc="marchand_brume",
            item="peau",
            quantity=3,
            unit_price=prices["peau"]["sell"],
        )
        assert read_party(game, room)["gold"][player] == 2002
        command(
            "buy",
            npc="marchand_brume",
            item="peau",
            quantity=1,
            unit_price=prices["peau"]["buy"],
        )
        assert read_party(game, room)["gold"][player] == 1994
        try:
            command(
                "buy", npc="marchand_brume", item="peau", quantity=1, unit_price=9999
            )
        except GameError as error:
            assert error.code == "price_changed"
        else:
            raise AssertionError("A changed price must refuse payment.")
        assert read_party(game, room)["gold"][player] == 1994
        saved = game.save()
    finally:
        game.close()
    restored = SoloGame(saved)
    try:
        party = read_party(restored, room)
        assert party["gold"][player] == 1994 and party["inventory"][player]["peau"] == 3
        assert (
            party["narrative_state"][player]["quests"][quest["id"]]["status"]
            == "completed"
        )
    finally:
        restored.close()
    return {
        "passed": True,
        "materials": len(prices),
        "quest_reward_bronze": quest["reward_bronze"],
        "balance_bronze": 1994,
        "checks": [
            "personal quest payment",
            "duplicate request",
            "sell across gold boundary",
            "buy across gold boundary",
            "stale price refusal",
            "solo save/resume",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False))
