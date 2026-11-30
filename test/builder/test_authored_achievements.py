"""Production achievement scopes must agree with their advertised species."""

import json
from pathlib import Path

import pytest
from test_tactics import party

from jeuxRPG.multiplayer import achievements

CATALOGUE = json.loads(
    (Path(__file__).resolve().parents[2] / "projects/authored/content.json").read_text(
        encoding="utf-8"
    )
)["content"]["achievements"]


def test_goblin_title_is_never_awarded_for_unrelated_creatures():
    goals = [goal for goal in CATALOGUE if "gobelin" in goal["title"].lower()]
    assert goals
    data = party()
    for _ in range(100):
        achievements.event(data, "kills", "rat_des_champs")
    for goal in goals:
        assert goal.get("target"), goal
        assert achievements.progress(data, goal) == 0
        assert not achievements.unlocked(data, goal)


def test_new_species_and_activity_goals_are_present():
    assert len(CATALOGUE) >= 33
    assert (
        len(
            {
                goal["target"]
                for goal in CATALOGUE
                if goal.get("target") and goal["condition"] == "kills"
            }
        )
        >= 7
    )
    assert {"discover", "quests", "craft"} <= {goal["condition"] for goal in CATALOGUE}


@pytest.mark.parametrize(
    "target",
    [
        "rat_des_champs",
        "loup_gris",
        "scarabee_des_pres",
        "slime_bleu",
        "garde_gobelin",
        "golem_de_pierre",
        "goblin",
    ],
)
def test_species_progress_does_not_leak_to_other_species(target):
    data = party()
    goals = [
        goal
        for goal in CATALOGUE
        if goal.get("target") == target and goal["condition"] == "kills"
    ]
    assert goals
    achievements.event(data, "kills", "unrelated_species")
    assert all(achievements.progress(data, goal) == 0 for goal in goals)
    achievements.event(data, "kills", target)
    assert all(achievements.progress(data, goal) == 1 for goal in goals)


def test_legacy_aggregate_is_not_assigned_to_every_species():
    data = party()
    data["achievements"] = {"kills": 500, "unlocked": ["kills_50"]}
    general = next(goal for goal in CATALOGUE if goal["id"] == "kills_50")
    assert achievements.unlocked(data, general)
    for goal in CATALOGUE:
        if goal["condition"] == "kills" and goal.get("target"):
            assert achievements.progress(data, goal) == 0
            assert not achievements.unlocked(data, goal)
