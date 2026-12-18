"""Verify authored advice through real solo commands, save/reopen and UI fixtures."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import json
import uuid
from pathlib import Path

from jeuxRPG.multiplayer import fields
from jeuxRPG.multiplayer.browser_solo import SoloGame
from scripts.author_directions import ADVICE


def verify():
    game = SoloGame()
    fixtures = {}
    try:
        account = game.choose(
            {"action": "create", "name": "Voyageur", "class_name": "Knight"}
        )
        token = account["token"]
        session = game.service.command(token, uuid.uuid4().hex, "tutorial")["session"]
        for npc, topic, _, _, _ in ADVICE:
            party = json.loads(
                game.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
                ).fetchone()[0]
            )
            key, site = next(
                (key, site)
                for key, data in fields.MAPS.items()
                for site in data["sites"]
                if site["id"] == npc
            )
            party.update(field_mode=True, step="complete", combat_step="complete")
            fields.enter(party, key, site["position"], game.service.clock.now())
            game.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (json.dumps(party), session["id"]),
            )
            params = {
                "session_id": session["id"],
                "revision": session["revision"],
                "npc": npc,
            }
            opened = game.service.command(
                token, uuid.uuid4().hex, "story", choice="open", **params
            )["session"]
            result = game.service.command(
                token, uuid.uuid4().hex, "story", choice="topic:" + topic, **params
            )["session"]
            assert result["tutorial"]["narrative"]["conversation"]["text"]
            assert result["tutorial"]["quest_journal"] == []
            session = result
            if (npc, topic) in (
                ("mira", "routes"),
                ("oriel", "phare"),
                ("elyne", "descente_ravin"),
            ):
                fixtures[npc] = {
                    "open": opened["tutorial"],
                    "answer": result["tutorial"],
                    "topic": topic,
                }
        expected = session["tutorial"]["narrative"]["conversation"]["text"]
        saved = game.save()
    finally:
        game.close()
    restored = SoloGame(saved)
    try:
        session = restored.service.state(restored.selected_token())["session"]
        assert session["tutorial"]["narrative"]["conversation"]["text"] == expected
    finally:
        restored.close()
    return fixtures


if __name__ == "__main__":
    fixtures = verify()
    destination = Path(__file__).resolve().parents[2] / ".data/directions.json"
    destination.write_text(json.dumps(fixtures, ensure_ascii=False), encoding="utf-8")
    print(
        "Directions : tous les sujets ouverts par l’API solo ; aucun contrat accepté ; conversation conservée après sauvegarde/reprise."
    )
