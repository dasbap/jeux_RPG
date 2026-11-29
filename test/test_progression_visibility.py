from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import content, tutorial


@pytest.mark.parametrize(
    "level, visible, hidden", [(4, 5, 10), (5, 10, 20), (14, None, 20), (15, 20, None)]
)
def test_future_skills_stop_at_five_levels_above_the_character(level, visible, hidden):
    party = tutorial.new_party([{"id": "p", "name": "Aelys", "class_name": "Knight"}])
    party["characters"]["p"]["level"] = level
    actor = tutorial.view(party, "p", 0)["players"][0]
    future = actor["upcoming_skills"]
    assert all(level < skill["level"] <= level + 5 for skill in future)
    if visible is not None:
        assert any(skill["level"] == visible for skill in future)
    if hidden is not None:
        assert not any(skill["level"] == hidden for skill in future)
    assert actor["skills"], "Hiding future skills must preserve acquired skills"


def test_character_profile_uses_authored_class_description_and_personal_known_deeds(
    monkeypatch,
):
    data = deepcopy(content.DATA)
    model = next(
        model for model in data["templates"]["classes"] if model["id"] == "Knight"
    )
    model["description"] = "Je protège mes compagnons derrière mon bouclier."
    data["quests"][0]["reward_renown"] = 3
    monkeypatch.setattr(content, "DATA", data)
    party = tutorial.new_party(
        [{"id": p, "name": p, "class_name": "Knight"} for p in ("p", "q")]
    )
    party["narrative_state"] = {p: {"quests": {}} for p in ("p", "q")}
    party["characters"]["p"]["stats"]["force"]["max"] = 10000
    before = tutorial.view(party, "p", 0)["players"]
    assert before[0]["class_description"] == model["description"]
    assert before[0]["reputation"]["points"] == 0, "Strength is not a known exploit"
    party["narrative_state"]["p"]["quests"][data["quests"][0]["id"]] = {
        "status": "completed",
        "progress": 1,
    }
    actors = tutorial.view(party, "p", 0)["players"]
    assert actors[0]["reputation"]["points"] == 3
    assert actors[1]["reputation"]["points"] == 0


def test_renamed_quest_counts_a_known_service_once(monkeypatch):
    from jeuxRPG.multiplayer import reputation

    data = deepcopy(content.DATA)
    quest = data["quests"][0]
    quest.update(previous_ids=["older_service"], reward_renown=4)
    monkeypatch.setattr(content, "DATA", data)
    party = {
        "narrative_state": {
            "p": {
                "quests": {
                    key: {"status": "completed"}
                    for key in [quest["id"], "older_service"]
                }
            }
        }
    }
    assert reputation.view(party, "p")["points"] == 4
    assert len(reputation.view(party, "p")["known_services"]) == 1
