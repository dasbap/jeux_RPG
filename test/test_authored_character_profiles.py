from copy import deepcopy

from jeuxRPG.multiplayer.controller_project import Project
from scripts.author_character_profiles import author


def test_class_profiles_and_renown_are_editable_and_idempotent():
    project = Project("projects/authored")
    maps = deepcopy(project.maps)
    author(project)
    playable = [m for m in project.content["templates"]["classes"] if m["playable"]]
    assert all(m["description"].strip() for m in playable)
    assert all(quest["reward_renown"] >= 1 for quest in project.content["quests"])
    playable[0]["description"] = "Une description personnalisée."
    project.content["quests"][0]["reward_renown"] = 0
    before = deepcopy(project.content)
    author(project)
    assert project.content == before and project.maps == maps
