import json
import uuid
from copy import deepcopy

from test_tutorial import game  # noqa: F401

from jeuxRPG.multiplayer import fields


def test_bank_deposit_is_authenticated_persisted_and_replay_safe(game, monkeypatch):  # noqa: F811
    maps = deepcopy(fields.MAPS)
    next(site for site in maps["rosee"]["sites"] if site["id"] == "forge")["bank"] = (
        True
    )
    monkeypatch.setattr(fields, "MAPS", maps)
    player = game.register("BanquierTest", "Knight")
    token, identity = player["token"], player["player"]["id"]
    session = game.command(token, uuid.uuid4().hex, "tutorial")["session"]
    party = json.loads(
        game.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
        ).fetchone()[0]
    )
    party.update(position="forge", battle=None, mobs=[], mob=None, transit=None)
    party["gold"][identity] = 100
    game.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?",
        (json.dumps(party), session["id"]),
    )
    params = {
        "session_id": session["id"],
        "revision": session["revision"],
        "npc": "forge",
        "operation": "deposit_money",
        "item": "",
        "quantity": 40,
        "branch": "",
        "unit_price": 0,
    }
    receipt = uuid.uuid4().hex
    game.command(token, receipt, "bank", **params)
    game.command(token, receipt, "bank", **params)
    view = game.state(token)["session"]["tutorial"]
    assert view["bank"]["funds"] == 40
    assert "bank_accounts" not in view and "bank_permissions" not in view
    assert (
        next(actor for actor in view["players"] if actor["id"] == identity)["gold"]
        == 60
    )
