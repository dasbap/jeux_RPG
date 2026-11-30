import json
import uuid
from copy import deepcopy

from jeuxRPG.multiplayer import achievements, content, tutorial
from jeuxRPG.multiplayer.service import GameService


def configure(monkeypatch):
    data = deepcopy(content.DATA)
    data["achievements"] = [
        {
            "id": "first_goblin",
            "name": "Premier gobelin",
            "title": "Débutant",
            "condition": "kills",
            "target": "goblin",
            "threshold": 1,
            "reward_xp": 20,
        }
    ]
    monkeypatch.setattr(content, "DATA", data)
    return data["achievements"][0]


def test_reward_is_per_character_once_and_reading_a_sheet_never_pays(monkeypatch):
    definition = configure(monkeypatch)
    party = tutorial.new_party(
        [{"id": p, "name": p, "class_name": "Knight"} for p in ("p", "q")]
    )
    achievements.event(party, "kills", "goblin")
    achievements.view(party)
    assert [c["exp"] for c in party["characters"].values()] == [0, 0]
    assert achievements.settle(party)
    assert [c["exp"] for c in party["characters"].values()] == [20, 20]
    assert achievements.settle(party) == []
    restored = json.loads(json.dumps(party))
    assert achievements.settle(restored) == []
    definition.update(id="renamed_goblin", previous_ids=["first_goblin"])
    assert achievements.settle(restored) == []
    assert [c["exp"] for c in restored["characters"].values()] == [20, 20]


def test_command_persists_reward_and_replaying_receipt_does_not_pay_again(
    monkeypatch, tmp_path
):
    configure(monkeypatch)
    service = GameService(tmp_path / "rewards.sqlite3", log_directory="-")
    try:
        player = service.register("RewardTest", "Knight")
        token, player_id = player["token"], player["player"]["id"]
        session = service.command(token, uuid.uuid4().hex, "tutorial")["session"]
        party = json.loads(
            service.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
            ).fetchone()[0]
        )
        party.update(
            position="mira",
            battle=None,
            mobs=[],
            mob=None,
            transit=None,
            field_mode=False,
        )
        party.pop("field_map", None)
        achievements.event(party, "kills", "goblin")
        service.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session["id"]),
        )
        request = uuid.uuid4().hex
        for command_id in (request, request, uuid.uuid4().hex):
            service.command(
                token,
                command_id,
                "talk",
                session_id=session["id"],
                revision=0,
                npc="mira",
            )
        saved = json.loads(
            service.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
            ).fetchone()[0]
        )
        assert saved["characters"][player_id]["exp"] == 20
        assert achievements.settle(saved) == []
    finally:
        service.close()
