"""Complete every Brume port quest through the existing engine commands."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import argparse
import json
import os
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ["RPG_MAPS_FILE"] = str(ROOT / "jeuxRPG/maps")
os.environ.pop("RPG_CONTENT_FILE", None)

from jeuxRPG.multiplayer import (  # noqa: E402
    content,
    fields,
    narrative,
    tutorial,
    world,
)
from jeuxRPG.multiplayer.service import GameError  # noqa: E402
from scripts.brume_quest_catalog import QUESTS  # noqa: E402


def choose(party, npc, choice):
    return tutorial.execute(
        party, "p", "story", {"npc": npc, "choice": choice}, 100, GameError, lambda: 1
    )


def visit(party, npc):
    key, site = next(
        (key, s)
        for key, data in fields.MAPS.items()
        for s in data["sites"]
        if s["id"] == npc
    )
    fields.enter(party, key, site["position"], 100)
    tutorial.execute(party, "p", "talk", {"npc": npc}, 100, GameError, lambda: 1)


def refused(party, npc, choice, code):
    try:
        choose(party, npc, choice)
    except GameError as error:
        assert error.code == code, (error.code, code)
    else:
        raise AssertionError(f"Expected refusal: {choice}")


def verify():
    party = tutorial.new_party(
        [
            {"id": "p", "name": "Marin", "class_name": "Archer"},
            {"id": "q", "name": "Compagnon", "class_name": "Mage"},
        ]
    )
    party.update(
        field_mode=True,
        step="complete",
        visited=sorted(set(fields.MAPS) | set(world.PLACES)),
    )
    snapshots = {}
    visit(party, "oriel")
    refused(party, "oriel", "accept:brume_balises_large", "quest_locked")
    snapshots["oriel"] = tutorial.view(party, "p", 100)
    visit(party, "elyne")
    snapshots["elyne"] = tutorial.view(party, "p", 100)
    for definition in QUESTS:
        key, npc = definition["id"], definition["npc"]
        visit(party, npc)
        choose(party, npc, "accept:" + key)
        snapshots.setdefault("offers", tutorial.view(party, "p", 100))
        refused(party, npc, "claim:" + key, "quest_incomplete")
        saved = narrative.state(party, "p")["quests"][key]
        if definition["kind"] == "kill":
            # Same species, wrong map: no credit, even inside the same region.
            fields.enter(party, "brume_marais", [8, 5], 100)
            content.quest_event(
                party, "kill", definition["target"], "zone_brume", player="p"
            )
            assert saved["progress"] == 0
            data = fields.MAPS[definition["map"]]
            placements = [
                s for s in data["spawners"] if s["mob_id"] == definition["target"]
            ]
            assert sum(s.get("count", 1) for s in placements) >= definition["count"]
            fields.enter(party, definition["map"], placements[0]["position"], 100)
            for _ in range(definition["count"]):
                content.quest_event(
                    party, "kill", definition["target"], definition["zone"], player="p"
                )
        else:
            for fact in definition["objectives"]:
                clue = content.DATA["narrative"]["facts"][fact]
                visit(party, clue["npc"])
                topic = (
                    "rapport_littoral"
                    if fact == "brume_rapport_littoral"
                    else "relever"
                )
                choose(party, clue["npc"], "topic:" + topic)
                snapshots.setdefault("inspection", tutorial.view(party, "p", 100))
        assert narrative.progress(party, "p", definition, saved) == definition["count"]
        # Completed objectives do not unlock successors until the quest is handed in.
        for next_quest in QUESTS:
            if key in next_quest.get("requirements", {}).get("quests", []):
                assert narrative.requirements(party, "p", next_quest)
        visit(party, npc)
        choose(party, npc, "claim:" + key)
        assert narrative.completed(party, "p", key)
        before = deepcopy(party["characters"])
        refused(party, npc, "claim:" + key, "quest_incomplete")
        assert before == party["characters"]
        # Same JSON representation as the persistence boundary keeps personal progress.
        party = json.loads(json.dumps(party))
        assert narrative.completed(party, "p", key)
        assert not narrative.state(party, "q")["quests"]
    snapshots["completed"] = tutorial.view(party, "p", 100)
    assert {"Éclaireur des Marées", "Veilleur du Littoral"} <= set(
        narrative.state(party, "p")["titles"]
    )
    print(
        "Brume: 8 quests completed; map restrictions, prerequisites, personal progress, persistence and duplicate rewards verified."
    )
    return snapshots


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    snapshots = verify()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(snapshots, ensure_ascii=False), encoding="utf-8"
        )
