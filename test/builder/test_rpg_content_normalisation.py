from copy import deepcopy

from jeuxRPG.multiplayer.controller_project import Project
from scripts.normalise_rpg_content import normalise


def mechanics(quests):
    return [
        {
            key: value
            for key, value in quest.items()
            if key not in {"description", "dialogue", "journal_note"}
        }
        for quest in quests
    ]


def test_normalisation_preserves_objectives_rewards_and_directed_map_links():
    project = Project("projects/authored")
    before = mechanics(deepcopy(project.content["quests"]))
    terrain = {
        key: {
            field: deepcopy(data.get(field))
            for field in ("blocked", "cover", "water", "paths", "exits")
        }
        for key, data in project.maps.items()
    }
    normalise(project)
    assert mechanics(project.content["quests"]) == before
    assert all(quest["journal_note"] for quest in project.content["quests"])
    assert terrain == {
        key: {field: data.get(field) for field in terrain[key]}
        for key, data in project.maps.items()
    }


def test_reapplying_authors_keeps_notes_and_npc_topic_identifiers_stable():
    project = Project("projects/authored")
    project.content["quests"][0]["journal_note"] = (
        "Ma note personnelle conservée par le Builder."
    )
    normalise(project)
    expected = deepcopy(project.content)
    normalise(project)
    assert project.content == expected
    assert (
        project.content["quests"][0]["journal_note"]
        == "Ma note personnelle conservée par le Builder."
    )
