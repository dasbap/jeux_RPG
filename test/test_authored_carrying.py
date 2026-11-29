from copy import deepcopy

import pytest

from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.gameplay_catalog import validate_rules
from scripts.author_carrying import author


def test_author_sizes_are_editable_idempotent_and_keep_world_mechanics():
    project = Project("projects/authored")
    maps, quests = deepcopy(project.maps), deepcopy(project.content["quests"])
    author(project)
    gameplay = project.content["gameplay"]
    assert gameplay["rules"]["inventory"]["bag_slots"] == 40
    assert gameplay["materials"]["bois"]["stack_limit"] == 2
    assert gameplay["materials"]["minerai_fer"]["weight_grams"] == 945
    assert gameplay["materials"]["plante"]["stack_limit"] == 15
    gameplay["materials"]["bois"]["weight_grams"] = 1400
    before = deepcopy(project.content)
    author(project)
    assert project.content == before
    assert project.maps == maps and project.content["quests"] == quests


def test_builder_rejects_stop_load_at_or_below_slowdown():
    project = Project("projects/authored")
    author(project)
    rules = project.content["gameplay"]["rules"]
    for factor in (0, 1):
        rules["inventory"]["stop_load_factor"] = factor
        with pytest.raises(ValueError):
            validate_rules(rules)
