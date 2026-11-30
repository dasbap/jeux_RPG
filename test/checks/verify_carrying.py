"""Exercise commands and save/resume with the current source catalogue."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import json
import os
import uuid
from pathlib import Path

os.environ["RPG_MAPS_FILE"] = str(Path(__file__).resolve().parents[2] / "jeuxRPG/maps")


def verify():
    from jeuxRPG.multiplayer import (
        achievements,
        banks,
        bestiary_notes,
        carrying,
        fields,
    )
    from jeuxRPG.multiplayer.browser_solo import SoloGame
    from jeuxRPG.multiplayer.service import GameError

    game = SoloGame()
    try:
        account = game.choose(
            {"action": "create", "name": "Porteur", "class_name": "Knight"}
        )
        token = account["token"]
        session = game.service.command(
            token, uuid.uuid4().hex, "tutorial", field_mode=True
        )["session"]
        room, player = session["id"], session["me"]

        def read():
            return json.loads(
                game.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?", (room,)
                ).fetchone()[0]
            )

        def write(party):
            game.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (json.dumps(party), room),
            )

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
            map_id, location = next(
                (map_id, site)
                for map_id, definition in fields.MAPS.items()
                for site in definition.get("sites", [])
                if site["id"] == identifier
            )
            party = read()
            fields.enter(party, map_id, location["position"], game.service.clock.now())
            write(party)

        def bank(operation, quantity, item="", branch="", price=0, npc=None):
            current = npc or banks.nearby(read(), player)[0]
            return command(
                "bank",
                npc=current,
                operation=operation,
                item=item,
                quantity=quantity,
                branch=branch,
                unit_price=price,
            )

        key, site = next(
            (key, site)
            for key, data in fields.MAPS.items()
            for site in data["sites"]
            if site["id"] == "marchand_rosee"
        )
        party = read()
        fields.enter(party, key, site["position"], game.service.clock.now())
        party["inventory"][player] = {"bois": 80}
        party["gold"][player] = 1000
        write(party)
        assert carrying.view(party, player)["used_slots"] == 40
        try:
            command("buy", npc=site["id"], item="bois", quantity=1, unit_price=16)
        except GameError as error:
            assert error.code == "inventory_full"
        else:
            raise AssertionError("A full bag must refuse an extra stack.")
        assert read()["gold"][player] == 1000
        command("discard", item="bois", quantity=60)
        assert carrying.speed_factor(read(), player) == 0
        command("discard", item="bois", quantity=10)
        assert carrying.speed_factor(read(), player) == 1
        at("bank_rosee")
        bank("deposit_money", 600)
        bank("deposit", 2, "bois")
        at(site["id"])
        bank("authorize", 1, "bag_upgrade", price=200, npc=site["id"])
        token_once = game.service.state(token)["session"]["tutorial"][
            "bank_permission"
        ]["token"]
        command(
            "bag_upgrade", npc=site["id"], unit_price=200, bank_permission=token_once
        )
        party = read()
        assert carrying.capacity(party, player) == 50 and party["gold"][player] == 400
        assert banks.account(party, player)["funds"] == 400
        assert banks.permission(party, player, game.service.clock.now()) is None
        at("bank_brume")
        fee = banks.rules()["transfer_base_bronze"] + 2 * banks.transfer_rate(
            "bank_rosee", "bank_brume"
        )
        bank("transport", 2, "bois", "bank_rosee", fee)
        bank("withdraw", 2, "bois")
        at("guild_records_brume")
        lore_price = bestiary_notes.lore_price("goblin")
        knowledge_before = bestiary_notes.knowledge(read(), player, "goblin")
        command(
            "lore", npc="guild_records_brume", species="goblin", unit_price=lore_price
        )
        knowledge_after = bestiary_notes.knowledge(read(), player, "goblin")
        assert (
            knowledge_after["purchased"]
            and knowledge_after["kills"] == knowledge_before["kills"]
            and knowledge_after["level"] == knowledge_before["level"]
        )
        party = read()
        achievements.event(party, "kills", "goblin")
        write(party)
        command("discard", item="bois", quantity=1)
        party = read()
        xp = party["characters"][player]["exp"]
        assert xp >= 20 and party["achievements"]["xp_rewards"]
        knowledge_saved = bestiary_notes.knowledge(party, player, "goblin")
        saved = game.save()
    finally:
        game.close()
    restored = SoloGame(saved)
    try:
        party = json.loads(
            restored.db.execute("SELECT data FROM tutorials").fetchone()[0]
        )
        assert carrying.capacity(party, player) == 50
        assert party["inventory"][player] == {"bois": 9}
        assert party["gold"][player] == 400 - fee - lore_price
        assert banks.account(party, player)["funds"] == 400
        assert bestiary_notes.knowledge(party, player, "goblin")["purchased"]
        assert bestiary_notes.knowledge(party, player, "goblin") == knowledge_saved
        assert achievements.settle(party) == []
        assert party["characters"][player]["exp"] == xp
    finally:
        restored.close()
    return {
        "passed": True,
        "capacity": 50,
        "rewardsOnce": True,
        "saveResume": True,
        "bankPaymentOnce": True,
        "bankTransport": True,
        "bestiaryPurchase": True,
        "build": False,
    }


if __name__ == "__main__":
    print(json.dumps(verify()))
