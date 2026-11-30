from copy import deepcopy

import pytest
import test_narrative
from test_narrative import choose, party, visit

from jeuxRPG.multiplayer import content, narrative, tutorial
from jeuxRPG.multiplayer.service import GameError

story = test_narrative.story


def test_personal_quest_pays_bronze_once_only_to_the_claimant(story):
    quest = content.DATA["quests"][0]
    quest["reward_bronze"] = 45
    p = party(("p", "q"))
    visit(p, quest["npc"])
    choose(p, quest["npc"], "accept:" + quest["id"])
    for _ in range(quest["count"]):
        content.quest_event(p, "kill", quest["target"], quest["zone"])
    before = dict(p["gold"])
    choose(p, quest["npc"], "claim:" + quest["id"])
    assert p["gold"]["p"] == before["p"] + 45
    assert p["gold"]["q"] == before["q"]
    with pytest.raises(GameError):
        choose(p, quest["npc"], "claim:" + quest["id"])
    assert p["gold"]["p"] == before["p"] + 45


@pytest.mark.parametrize("section", ["quests", "endgame"])
@pytest.mark.parametrize("invalid", [-1, True, 1.5, "20", 1_000_000_001])
def test_builder_rejects_invalid_bronze_rewards(section, invalid):
    data = deepcopy(content.DEFAULTS)
    data[section][0]["reward_bronze"] = invalid
    with pytest.raises(ValueError):
        content.validate_content(data)


def test_repeatable_remembered_kills_require_new_work_before_another_payment(story):
    quest = content.DATA["quests"][0]
    quest.update(reward_bronze=20, repeatable=True, remember=True)
    p = party()
    visit(p, quest["npc"])
    choose(p, quest["npc"], "accept:" + quest["id"])
    for _ in range(quest["count"] * 3):
        content.quest_event(p, "kill", quest["target"], quest["zone"])
    choose(p, quest["npc"], "claim:" + quest["id"])
    balance = p["gold"]["p"]
    choose(p, quest["npc"], "accept:" + quest["id"])
    with pytest.raises(GameError):
        choose(p, quest["npc"], "claim:" + quest["id"])
    assert p["gold"]["p"] == balance
    for _ in range(quest["count"]):
        content.quest_event(p, "kill", quest["target"], quest["zone"])
    choose(p, quest["npc"], "claim:" + quest["id"])
    assert p["gold"]["p"] == balance + 20


def test_repeatable_crafting_does_not_reuse_previously_owned_equipment(story):
    quest = content.DATA["quests"][0]
    quest.update(kind="craft", target="casque", count=1, zone="", repeatable=True)
    p = party()
    saved = {"status": "active", "progress": 0, "completions": 1}
    personal = narrative.state(p, "p")
    personal["equipment_history"]["casque"] = {"count": 5, "level": 3}
    personal["quests"][quest["id"]] = saved
    assert narrative.progress(p, "p", quest, saved) == 0
    narrative.event(p, "craft", "casque", player="p")
    assert narrative.progress(p, "p", quest, saved) == 1


def test_permanent_story_facts_cannot_be_reused_for_repeatable_rewards(story):
    quest = next(q for q in story.content["quests"] if q["kind"] == "story")
    quest.update(repeatable=True, reward_bronze=20)
    with pytest.raises(ValueError):
        content.validate_content(story.content)


def test_legacy_shared_quest_pays_each_member_once(monkeypatch):
    data = deepcopy(content.DEFAULTS)
    quest = data["quests"][0]
    quest["reward_bronze"] = 35
    monkeypatch.setattr(content, "DATA", data)
    p = tutorial.new_party(
        [{"id": key, "name": key, "class_name": "Knight"} for key in ("p", "q")]
    )
    p["custom_quests"] = {quest["id"]: {"status": "active", "progress": quest["count"]}}
    before = dict(p["gold"])
    content.quest_dialogue(p, quest["npc"])
    assert p["gold"] == {key: value + 35 for key, value in before.items()}
    content.quest_dialogue(p, quest["npc"])
    assert p["gold"] == {key: value + 35 for key, value in before.items()}


def test_legacy_contract_pays_bronze_without_repaying_old_completed_rewards(
    monkeypatch,
):
    data = deepcopy(content.DEFAULTS)
    contract = data["endgame"][0]
    contract.update(min_level=1, repeatable=False, reward_bronze=2005)
    monkeypatch.setattr(content, "DATA", data)
    p = tutorial.new_party([{"id": "p", "name": "p", "class_name": "Knight"}])
    p.update(step="complete", battle=None, transit=None)
    p["endgame"] = {contract["id"]: {"progress": contract["count"]}}
    before = p["gold"]["p"]
    content.claim_endgame(p, contract["id"], GameError)
    assert p["gold"]["p"] == before + 2005
    with pytest.raises(GameError):
        content.claim_endgame(p, contract["id"], GameError)
    assert p["gold"]["p"] == before + 2005
