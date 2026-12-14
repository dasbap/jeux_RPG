import json
import sqlite3
import uuid
from copy import deepcopy

import pytest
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


@pytest.fixture
def bank_game(request):
    return request.getfixturevalue("game")


def test_bank_command_rolls_back_state_revision_events_and_receipt_on_failure(
    bank_game, monkeypatch
):
    maps = deepcopy(fields.MAPS)
    next(site for site in maps["rosee"]["sites"] if site["id"] == "forge")["bank"] = (
        True
    )
    monkeypatch.setattr(fields, "MAPS", maps)
    player = bank_game.register("BanquierRollback", "Knight")
    token, identity = player["token"], player["player"]["id"]
    session = bank_game.command(token, uuid.uuid4().hex, "tutorial")["session"]
    party = json.loads(
        bank_game.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
        ).fetchone()[0]
    )
    party.update(position="forge", battle=None, mobs=[], mob=None, transit=None)
    party["gold"][identity] = 100
    bank_game.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?",
        (json.dumps(party), session["id"]),
    )
    before_party = bank_game.db.execute(
        "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
    ).fetchone()[0]
    before_revision = bank_game.db.execute(
        "SELECT revision FROM sessions WHERE id=?", (session["id"],)
    ).fetchone()[0]
    before_events = bank_game.db.execute(
        "SELECT COUNT(*) FROM events WHERE session_id=?", (session["id"],)
    ).fetchone()[0]
    receipt = uuid.uuid4().hex
    bank_game.db.execute(
        "CREATE TRIGGER reject_bank_receipt BEFORE INSERT ON receipts "
        "BEGIN SELECT RAISE(ABORT, 'forced bank receipt failure'); END"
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

    with pytest.raises(sqlite3.IntegrityError, match="forced bank receipt failure"):
        bank_game.command(token, receipt, "bank", **params)

    after_party = bank_game.db.execute(
        "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
    ).fetchone()[0]
    after_revision = bank_game.db.execute(
        "SELECT revision FROM sessions WHERE id=?", (session["id"],)
    ).fetchone()[0]
    after_events = bank_game.db.execute(
        "SELECT COUNT(*) FROM events WHERE session_id=?", (session["id"],)
    ).fetchone()[0]
    assert after_party == before_party
    assert after_revision == before_revision
    assert after_events == before_events
    assert (
        bank_game.db.execute(
            "SELECT COUNT(*) FROM receipts WHERE player_id=? AND request_id=?",
            (identity, receipt),
        ).fetchone()[0]
        == 0
    )
