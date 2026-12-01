import json
from copy import deepcopy

from jeuxRPG.multiplayer import fatigue, progression, religion, tutorial
from jeuxRPG.multiplayer.controller_gameplay import change, references
from jeuxRPG.multiplayer.controller_project import Project


def enable_fatigue(monkeypatch):
    monkeypatch.setattr(
        fatigue, "settings", lambda: dict(fatigue.DEFAULT_RULES, enabled=True)
    )


def test_faith_is_not_refilled_on_level_up_or_recovery(monkeypatch):
    enable_fatigue(monkeypatch)
    actor = tutorial.create_character(
        {"id": "p", "name": "Prêtre", "class_name": "Priest"}
    )
    faith = next(energy for energy in actor.energie if type(energy).__name__ == "Foie")
    assert faith.current_value == 0
    faith.current_value = 2
    actor.gain_exp(progression.required(actor.level))
    assert actor.level == 2
    assert faith.current_value == 2
    tutorial.recover(actor)
    assert faith.current_value == 2


def test_knight_recovers_faith_capacity_but_not_current_faith(monkeypatch):
    enable_fatigue(monkeypatch)
    actor = tutorial.create_character(
        {"id": "p", "name": "Chevalier", "class_name": "Knight"}
    )
    actor.gain_exp(sum(progression.required(level) for level in range(1, 20)))
    assert actor.level == 20
    faith = next(energy for energy in actor.energie if type(energy).__name__ == "Foie")
    assert faith.value > 0
    assert faith.current_value == 0


def test_personal_religion_is_preserved_in_character_serialization(monkeypatch):
    enable_fatigue(monkeypatch)
    actor = tutorial.create_character(
        {"id": "p", "name": "Prêtre", "class_name": "Priest"}
    )
    packed = tutorial.pack(actor)
    personal = {
        "membership": "a",
        "service": "b",
        "role": "Émissaire",
        "capacity_bonus": 2,
    }
    packed["religion"] = deepcopy(personal)
    restored = tutorial.unpack(json.loads(json.dumps(packed)))
    assert tutorial.pack(restored)["religion"] == personal
    restored._religion["role"] = "Prêtre"
    assert packed["religion"] == personal


def test_builder_catalogues_can_be_saved_and_reopened(tmp_path):
    project = Project(tmp_path / "religion")
    change(
        project,
        "deities",
        "test_divinite",
        {"name": "Divinité de test", "description": "Domaine de test"},
        new=True,
    )
    church = {
        "name": "Église de test",
        "description": "Culte de test",
        "deity": "test_divinite",
        "prayer_multiplier": 2.0,
        "allegiance_multiplier": 3.0,
        "member_capacity_bonus": 10,
        "service_capacity_bonus": 20,
        "renown": 4,
        "renown_capacity_factor": 0.5,
    }
    change(project, "churches", "test_eglise", church, new=True)
    map_id, site = next(
        (key, point["id"])
        for key, definition in project.maps.items()
        for point in definition.get("sites", [])
        if not point.get("owner")
    )
    change(
        project,
        "worship_sites",
        "test_culte",
        {"name": "Lieu de test", "church": "test_eglise", "map": map_id, "site": site},
        new=True,
    )
    assert references(project, "deities", "test_divinite") == ["Églises/test_eglise"]
    assert references(project, "churches", "test_eglise") == [
        "Lieux de culte/test_culte"
    ]
    project.save()
    reopened = Project(project.directory)
    religion.validate_references(reopened.content["gameplay"], reopened.maps)
    assert reopened.content["gameplay"]["churches"]["test_eglise"] == church
