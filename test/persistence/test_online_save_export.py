import base64
import json
import uuid

import pytest

from jeuxRPG.multiplayer.browser_solo import SoloGame
from jeuxRPG.multiplayer.service import GameError, GameService, digest


@pytest.fixture
def online(tmp_path):
    service = GameService(tmp_path / "online.sqlite3")
    users = []
    for name in ("Voyageur", "Compagnon"):
        account = service.account_login(name, "export-test-password", signup=True)
        roster = service.account_character(
            account["token"], "create", name=name, class_name="Knight"
        )
        users.append({**account, "id": roster["selected"]})
    first, second = users
    lobby = service.command(first["token"], uuid.uuid4().hex, "create")
    service.command(second["token"], uuid.uuid4().hex, "join", invite=lobby["invite"])
    result = service.command(
        first["token"], uuid.uuid4().hex, "tutorial", field_mode=True
    )
    room = result["session"]["id"]
    party = json.loads(
        service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (room,)
        ).fetchone()[0]
    )
    party["gold"][first["id"]] = 2345
    party["gold"][second["id"]] = 999999
    party["inventory"][first["id"]] = {"peau": 7}
    party["inventory"][second["id"]] = {"secret_other_player": 999}
    party["bags"] = {first["id"]: 2, second["id"]: 4}
    party["bank_accounts"] = {
        first["id"]: {
            "funds": 123,
            "branches": {"bank_rosee": {"materials": {"peau": 2}, "equipment": {}}},
        },
        second["id"]: {"funds": 9999, "branches": {}},
    }
    party["bank_permissions"] = {
        first["id"]: {
            "token": "online-only-permission",
            "expires_at": service.clock.now() + 30,
            "npc": "marchand_rosee",
            "item": "bag_upgrade",
            "quantity": 1,
            "unit_price": 200,
            "total": 200,
        }
    }
    party["known_equipment"] = {first["id"]: ["veste"], second["id"]: ["casque"]}
    party["bestiary_notes"] = {
        first["id"]: {"goblin": {"purchased": True, "abilities": ["Entaille"]}},
        second["id"]: {"orc": {"purchased": True, "abilities": []}},
    }
    party["narrative_state"] = {
        first["id"]: {
            "quests": {},
            "facts": ["own_fact"],
            "choices": {},
            "titles": [],
            "history": {},
            "conversation": None,
            "revision": 2,
        },
        second["id"]: {"private_other_player": True},
    }
    party["inns"] = {
        first["id"]: {
            "respawn": {"kind": "spawn", "map": "clearing", "position": [2, 2]},
            "rooms": {"test_inn": {"until": service.clock.now() + 604800}},
            "inn_reached": False,
        }
    }
    # Nested map snapshots can also contain the whole online group.
    party["fields"] = {
        "private_snapshot": {
            "saved_at": service.clock.now(),
            "battle": {"corpses": []},
            "players": {
                first["id"]: {"position": [2, 2]},
                second["id"]: {"private_other_player": True},
                "a" * 32: {"private_departed_player": True},
            },
        }
    }
    service.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?", (json.dumps(party), room)
    )
    yield service, first, second, room
    service.close()


def test_export_is_personal_independent_and_reopens_as_solo(online):
    service, first, second, room = online
    before = service.db.execute(
        "SELECT data FROM tutorials WHERE session_id=?", (room,)
    ).fetchone()[0]
    exported = service.export_solo(first["token"])
    saved = base64.b64decode(exported["data"], validate=True)
    assert exported["filename"].endswith(".sqlite3")
    solo = SoloGame(saved)
    try:
        roster = solo.characters()
        local = roster["selected"]
        assert len(roster["characters"]) == 1
        assert local not in (first["id"], second["id"])
        assert roster["token"] not in (first["token"], second["token"])
        for table in (
            "accounts",
            "account_sessions",
            "account_characters",
            "chat",
            "receipts",
        ):
            assert solo.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
        assert solo.db.execute("SELECT COUNT(*) FROM players").fetchone()[0] == 1
        data = solo.db.execute("SELECT data FROM tutorials").fetchone()[0]
        party = json.loads(data)
        assert party["gold"] == {local: 2345}
        assert party["inventory"] == {local: {"peau": 7}}
        assert party["bags"] == {local: 2}
        assert party["bank_accounts"] == {
            local: {
                "funds": 123,
                "branches": {"bank_rosee": {"materials": {"peau": 2}, "equipment": {}}},
            }
        }
        assert party["known_equipment"] == {local: ["veste"]}
        assert party["bestiary_notes"] == {
            local: {"goblin": {"purchased": True, "abilities": ["Entaille"]}}
        }
        assert "bank_permissions" not in party
        assert party["narrative_state"][local]["facts"] == ["own_fact"]
        assert (
            party["inns"][local]["rooms"]["test_inn"]["until"]
            > solo.service.clock.now()
        )
        assert set(party["battle"]["players"]) == {local}
        assert set(party["fields"]["private_snapshot"]["players"]) == {local}
        assert first["id"] not in data and second["id"] not in data
        assert "private_other_player" not in data and "secret_other_player" not in data
        assert "private_departed_player" not in data
        assert first["token"].encode() not in saved
        assert digest(first["token"]).encode() not in saved
        state = solo.dispatch("/api/state", token=roster["token"])
        assert state["session"]["tutorial"]["players"][0]["gold"] == 2345
        assert not solo.service._tick_errors
        solo.db.execute(
            "UPDATE tutorials SET data=?", (json.dumps({**party, "gold": {local: 1}}),)
        )
        reopened = SoloGame(solo.save())
        try:
            assert json.loads(
                reopened.db.execute("SELECT data FROM tutorials").fetchone()[0]
            )["gold"] == {local: 1}
        finally:
            reopened.close()
        with pytest.raises(GameError, match="Identit"):
            service.state(roster["token"])
    finally:
        solo.close()
    assert (
        service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (room,)
        ).fetchone()[0]
        == before
    )


def test_export_requires_authenticated_selected_account_character(online):
    service, first, _, _ = online
    for token in ("", "forged" * 10, service.register("Legacy", "Mage")["token"]):
        with pytest.raises(GameError) as error:
            service.export_solo(token)
        assert error.value.status == 401
    fresh = service.account_login("NoCharacter", "export-test-password", signup=True)
    with pytest.raises(GameError) as error:
        service.export_solo(fresh["token"])
    assert error.value.code == "character_required"
    service.account_character(first["token"], "create", name="Autre", class_name="Mage")
    solo = SoloGame(base64.b64decode(service.export_solo(first["token"])["data"]))
    try:
        assert solo.characters()["characters"][0]["name"] == "Autre"
        assert not solo.db.execute("SELECT 1 FROM tutorials").fetchone()
    finally:
        solo.close()


def test_export_preserves_game_time_for_night_and_expiring_rooms(online):
    service, first, _, _ = online
    service.clock._game += 86400 * 100
    before = service.clock.now()
    solo = SoloGame(base64.b64decode(service.export_solo(first["token"])["data"]))
    try:
        assert before <= solo.service.clock.now() < before + 30
    finally:
        solo.close()


def test_export_detaches_foreign_targets_and_preserves_character_progress(online):
    service, first, second, room = online
    party = json.loads(
        service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (room,)
        ).fetchone()[0]
    )
    own = party["characters"][first["id"]]
    own["exp"] = 42
    for mob in party["mobs"]:
        mob["target"] = second["id"]
        mob["known_dead"] = [second["id"], first["id"]]
    equipment = party.get("equipment", {}).get(first["id"], {})
    service.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?", (json.dumps(party), room)
    )
    solo = SoloGame(base64.b64decode(service.export_solo(first["token"])["data"]))
    try:
        local = solo.characters()["selected"]
        copied = json.loads(solo.db.execute("SELECT data FROM tutorials").fetchone()[0])
        assert copied["characters"][local] == {**own, "id": local}
        assert copied.get("equipment", {}).get(local, {}) == equipment
        for mob in copied["mobs"]:
            assert mob["target"] is None
            assert mob["known_dead"] == [local]
        solo.dispatch("/api/state", token=solo.selected_token())
        assert not solo.service._tick_errors
    finally:
        solo.close()
