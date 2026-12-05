import json
import uuid

import pytest

from jeuxRPG.multiplayer import content, economy, tutorial
from jeuxRPG.multiplayer.service import GameError, GameService


class Clock:
    ratio = 3

    def __init__(self):
        self.value = 0

    def now(self):
        return self.value


def account(game, name):
    data = game.account_login(name, "a-long-test-password", signup=True)
    selected = game.account_character(
        data["token"], "create", name=name, class_name="Knight"
    )
    return {**data, "player_id": selected["selected"]}


def start(game, user):
    return game.command(user["token"], uuid.uuid4().hex, "tutorial")["session"]["id"]


def set_party(game, room, player, *, item=0, gold=100, position="rosee"):
    party = json.loads(
        game.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (room,)
        ).fetchone()[0]
    )
    party.update(
        position=position, battle=None, mobs=[], mob=None, transit=None, journey=[]
    )
    party.setdefault("inventory", {})[player] = {"peau": item}
    party.setdefault("gold", {})[player] = gold
    game.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?", (json.dumps(party), room)
    )
    game.record_party_locations(party)
    return party


def team(game, owner, member):
    game.social_action(
        owner["token"], "team_invite", {"username": member["account"]["username"]}
    )
    invite = game.social_view(member["token"])["invitations"][0]["id"]
    game.social_action(member["token"], "team_accept", {"invite_id": invite})


def test_merchant_buy_sell_is_conservative(monkeypatch):
    party = tutorial.new_party(
        [{"id": "p", "name": "Marchandage", "class_name": "Knight"}]
    )
    monkeypatch.setattr(
        content,
        "WORLD",
        {**content.WORLD, "starting_gold": 100, "trade_max_quantity": 99},
    )
    monkeypatch.setattr(
        content,
        "DATA",
        {
            **content.DATA,
            "economy": [{"id": "peau", "name": "Peau", "buy": 8, "sell": 4}],
        },
    )
    economy.migrate(party)
    merchant = {"id": "shop", "name": "Marchand", "merchant": True}
    assert economy.execute(party, "p", merchant, "buy", "peau", 2, GameError) == [
        "Achat : 2 Peau pour 16 bronze."
    ]
    assert party["gold"]["p"] == 84
    assert party["inventory"]["p"]["peau"] == 2
    assert economy.execute(party, "p", merchant, "sell", "peau", 1, GameError) == [
        "Vente : 1 Peau pour 4 bronze."
    ]
    assert party["gold"]["p"] == 88
    assert party["inventory"]["p"]["peau"] == 1


def test_merchant_rejects_invalid_or_unaffordable_transactions(monkeypatch):
    monkeypatch.setattr(
        content, "WORLD", {**content.WORLD, "starting_gold": 3, "trade_max_quantity": 2}
    )
    party = tutorial.new_party(
        [{"id": "p", "name": "Marchandage", "class_name": "Knight"}]
    )
    monkeypatch.setattr(
        content,
        "DATA",
        {
            **content.DATA,
            "economy": [{"id": "peau", "name": "Peau", "buy": 8, "sell": 4}],
        },
    )
    economy.migrate(party)
    merchant = {"id": "shop", "name": "Marchand", "merchant": True}
    before = json.dumps(party, sort_keys=True)
    with pytest.raises(GameError) as failure:
        economy.execute(party, "p", merchant, "buy", "peau", 1, GameError)
    assert failure.value.code == "missing_gold"
    assert json.dumps(party, sort_keys=True) == before
    with pytest.raises(GameError) as failure:
        economy.execute(party, "p", merchant, "buy", "peau", 3, GameError)
    assert failure.value.code == "invalid_quantity"


def test_trade_between_nearby_allies_updates_two_saves_once(tmp_path):
    game = GameService(tmp_path / "trade.sqlite3", Clock(), random_source=lambda: 0.5)
    try:
        alice, bob = account(game, "TradeAlice"), account(game, "TradeBob")
        aroom, broom = start(game, alice), start(game, bob)
        team(game, alice, bob)
        set_party(game, aroom, alice["player_id"], item=5, gold=100)
        set_party(game, broom, bob["player_id"], item=0, gold=10)
        game.state(alice["token"])
        game.state(bob["token"])
        revision = game.state(alice["token"])["session"]["revision"]
        request_id = uuid.uuid4().hex
        params = {
            "session_id": aroom,
            "revision": revision,
            "target_player": bob["player_id"],
            "item": "peau",
            "quantity": 2,
            "gold": 25,
        }
        first = game.command(alice["token"], request_id, "trade", **params)
        second = game.command(alice["token"], request_id, "trade", **params)
        assert first == second
        source = json.loads(
            game.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (aroom,)
            ).fetchone()[0]
        )
        target = json.loads(
            game.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (broom,)
            ).fetchone()[0]
        )
        assert source["inventory"][alice["player_id"]]["peau"] == 3
        assert target["inventory"][bob["player_id"]]["peau"] == 2
        assert source["gold"][alice["player_id"]] == 75
        assert target["gold"][bob["player_id"]] == 35
    finally:
        game.close()


def test_trade_rejects_non_allies_and_distance_without_mutation(tmp_path):
    game = GameService(tmp_path / "trade.sqlite3", Clock(), random_source=lambda: 0.5)
    try:
        alice, bob = account(game, "FarAlice"), account(game, "FarBob")
        aroom, broom = start(game, alice), start(game, bob)
        set_party(game, aroom, alice["player_id"], item=5, gold=100, position="rosee")
        set_party(game, broom, bob["player_id"], item=0, gold=10, position="brume")
        game.state(alice["token"])
        game.state(bob["token"])
        revision = game.state(alice["token"])["session"]["revision"]
        params = {
            "session_id": aroom,
            "revision": revision,
            "target_player": bob["player_id"],
            "item": "peau",
            "quantity": 1,
            "gold": 0,
        }
        before = game.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (aroom,)
        ).fetchone()[0]
        with pytest.raises(GameError) as failure:
            game.command(alice["token"], uuid.uuid4().hex, "trade", **params)
        assert failure.value.code == "trade_forbidden"
        team(game, alice, bob)
        with pytest.raises(GameError) as failure:
            game.command(alice["token"], uuid.uuid4().hex, "trade", **params)
        assert failure.value.code == "trade_distance"
        assert (
            game.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (aroom,)
            ).fetchone()[0]
            == before
        )
    finally:
        game.close()


@pytest.mark.parametrize("amount,balance", [(25, 100), (2000, 2005)])
@pytest.mark.parametrize("physical", [False, True])
def test_trade_in_one_shared_save_conserves_money_and_materials(
    tmp_path, amount, balance, physical
):
    game = GameService(tmp_path / "shared.sqlite3", Clock(), random_source=lambda: 0.5)
    try:
        alice, bob = account(game, "SharedAlice"), account(game, "SharedBob")
        team(game, alice, bob)
        created = game.command(alice["token"], uuid.uuid4().hex, "create")
        room = created["session"]
        game.command(bob["token"], uuid.uuid4().hex, "join", invite=created["invite"])
        session = game.command(alice["token"], uuid.uuid4().hex, "tutorial")["session"]
        data = set_party(game, room["id"], alice["player_id"], item=5, gold=balance)
        data["inventory"][bob["player_id"]] = {"peau": 0}
        data["gold"][bob["player_id"]] = 10
        if physical:
            from jeuxRPG.multiplayer import fields, tactics

            definition = fields.MAPS["rosee"]
            position = next(
                [x, y]
                for x in range(1, definition["width"] - 1)
                for y in range(1, definition["height"] - 1)
                if tactics.walkable(definition, [x, y])
            )
            fields.enter(data, "rosee", position, game.clock.now())
            data["battle"]["players"][bob["player_id"]]["position"] = data["battle"][
                "players"
            ][alice["player_id"]]["position"][:]
        game.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(data), room["id"]),
        )
        game.record_party_locations(data)
        request = uuid.uuid4().hex
        params = {
            "session_id": room["id"],
            "revision": session["revision"],
            "target_player": bob["player_id"],
            "item": "peau",
            "quantity": 2,
            "gold": amount,
        }
        game.command(alice["token"], request, "trade", **params)
        game.command(alice["token"], request, "trade", **params)
        saved = json.loads(
            game.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (room["id"],)
            ).fetchone()[0]
        )
        assert saved["gold"] == {
            alice["player_id"]: balance - amount,
            bob["player_id"]: 10 + amount,
        }
        assert saved["inventory"][alice["player_id"]]["peau"] == 3
        assert saved["inventory"][bob["player_id"]]["peau"] == 2
    finally:
        game.close()


def test_a_changed_merchant_quote_refuses_without_changing_inventory_or_money():
    data = tutorial.new_party([{"id": "p", "name": "Client", "class_name": "Knight"}])
    before = json.dumps(data, sort_keys=True)
    with pytest.raises(GameError):
        economy.execute(
            data, "p", {"merchant": True}, "buy", "peau", 1, GameError, unit_price=9999
        )
    assert json.dumps(data, sort_keys=True) == before


def test_dead_customer_cannot_buy_or_sell():
    data = tutorial.new_party([{"id": "p", "name": "Client", "class_name": "Knight"}])
    data["characters"]["p"]["stats"]["hp"]["current"] = 0
    data["inventory"]["p"]["peau"] = 1
    before = json.dumps(data, sort_keys=True)
    for action in ("buy", "sell"):
        with pytest.raises(GameError):
            economy.execute(data, "p", {"merchant": True}, action, "peau", 1, GameError)
        assert json.dumps(data, sort_keys=True) == before


def test_configured_merchant_conserves_stock_and_budget():
    party = tutorial.new_party([{"id": "p", "name": "Client", "class_name": "Knight"}])
    price = economy.prices()["peau"]
    party["gold"]["p"] = price["buy"]
    party["_merchant_ledger"] = {}
    merchant = {
        "id": "shop",
        "merchant": True,
        "merchant_economy": {"gold": 0, "stock": {"peau": 1}},
    }
    economy.execute(party, "p", merchant, "buy", "peau", 1, GameError)
    account = party["_merchant_ledger"]["shop"]
    assert account == {"gold": price["buy"], "stock": {"peau": 0}}
    assert party["gold"]["p"] == 0
    economy.execute(party, "p", merchant, "sell", "peau", 1, GameError)
    account = party["_merchant_ledger"]["shop"]
    assert account["gold"] == price["buy"] - price["sell"]
    assert account["stock"]["peau"] == 1
    assert party["gold"]["p"] == price["sell"]


def test_configured_merchant_refuses_empty_stock_and_wallet():
    party = tutorial.new_party([{"id": "p", "name": "Client", "class_name": "Knight"}])
    party["gold"]["p"] = 100000
    party["inventory"]["p"]["peau"] = 1
    party["_merchant_ledger"] = {}
    merchant = {
        "id": "shop",
        "merchant": True,
        "merchant_economy": {"gold": 0, "stock": {}},
    }
    before = json.dumps(party, sort_keys=True)
    for action, code in (("buy", "merchant_stock"), ("sell", "merchant_funds")):
        with pytest.raises(GameError) as failure:
            economy.execute(party, "p", merchant, action, "peau", 1, GameError)
        assert failure.value.code == code
        assert json.dumps(party, sort_keys=True) == before


def test_trade_rolls_back_both_saves_when_target_persistence_fails(tmp_path):
    import sqlite3

    game = GameService(
        tmp_path / "trade-rollback.sqlite3", Clock(), random_source=lambda: 0.5
    )
    try:
        alice, bob = account(game, "RollbackAlice"), account(game, "RollbackBob")
        aroom, broom = start(game, alice), start(game, bob)
        team(game, alice, bob)
        set_party(game, aroom, alice["player_id"], item=5, gold=100)
        set_party(game, broom, bob["player_id"], item=0, gold=10)
        game.state(alice["token"])
        game.state(bob["token"])
        revision = game.state(alice["token"])["session"]["revision"]
        before = {
            room: game.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (room,)
            ).fetchone()[0]
            for room in (aroom, broom)
        }
        revisions = {
            room: game.db.execute(
                "SELECT revision FROM sessions WHERE id=?", (room,)
            ).fetchone()[0]
            for room in (aroom, broom)
        }
        game.db.execute(
            "CREATE TRIGGER reject_target_trade BEFORE UPDATE OF data ON tutorials "
            f"WHEN OLD.session_id='{broom}' "
            "BEGIN SELECT RAISE(ABORT, 'target save failed'); END"
        )
        params = {
            "session_id": aroom,
            "revision": revision,
            "target_player": bob["player_id"],
            "item": "peau",
            "quantity": 2,
            "gold": 25,
        }

        with pytest.raises(sqlite3.IntegrityError, match="target save failed"):
            game.command(alice["token"], uuid.uuid4().hex, "trade", **params)

        after = {
            room: game.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (room,)
            ).fetchone()[0]
            for room in (aroom, broom)
        }
        after_revisions = {
            room: game.db.execute(
                "SELECT revision FROM sessions WHERE id=?", (room,)
            ).fetchone()[0]
            for room in (aroom, broom)
        }
        assert after == before
        assert after_revisions == revisions
    finally:
        game.close()
