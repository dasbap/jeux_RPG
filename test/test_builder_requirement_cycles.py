from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import content


def catalogue(target="audit_quest"):
    data = deepcopy(content.DEFAULTS)
    data["quests"].append(
        {
            "id": "audit_quest",
            "name": "Audit",
            "description": "Audit des prérequis",
            "npc": "mira",
            "kind": "kill",
            "target": "goblin",
            "count": 1,
            "reward_xp": 0,
            "requirements": {"achievements": ["audit_success"]},
        }
    )
    achievement = {
        "id": "audit_success",
        "name": "Audit",
        "title": "Auditeur",
        "condition": "quests",
        "threshold": 1,
    }
    if target is not None:
        achievement["target"] = target
    data["achievements"].append(achievement)
    return data


def test_builder_rejects_quest_requiring_its_own_completion_achievement():
    with pytest.raises(ValueError, match="Cycle"):
        content.validate_content(catalogue())


def test_builder_rejects_a_cycle_through_another_quest_and_achievement():
    data = catalogue("audit_second")
    data["quests"].append(
        {
            **data["quests"][-1],
            "id": "audit_second",
            "requirements": {"quests": ["audit_quest"]},
        }
    )
    with pytest.raises(ValueError, match="Cycle"):
        content.validate_content(data)


def test_independent_quest_achievement_and_general_counter_remain_valid():
    independent = catalogue(content.DEFAULTS["quests"][0]["id"])
    assert content.validate_content(independent)
    assert content.validate_content(catalogue(None))
