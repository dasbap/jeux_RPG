"""Pytest configuration and fixtures."""

import os
import sys
from pathlib import Path

import pytest

repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root))

# Les tests sont rangés par domaine (test/combat, test/world, ...) mais partagent des modules
# d'aide importés par leur nom (`from test_controller import ...`, `import verify_x`) :
# chaque dossier de test est donc ajouté au chemin d'import.
_NOT_IMPORTABLE = {"__pycache__", "fixtures", "load"}
for _folder in sorted(Path(__file__).parent.rglob("*")):
    if (
        _folder.is_dir()
        and not _NOT_IMPORTABLE.intersection(_folder.parts)
        and any(_folder.glob("*.py"))
        and str(_folder) not in sys.path
    ):
        sys.path.append(str(_folder))


os.environ.setdefault(
    "RPG_MAPS_FILE", str(Path(__file__).parent / "fixtures" / "reference_world")
)


@pytest.fixture
def gui_display():
    if sys.platform != "win32" and not os.environ.get("DISPLAY"):
        pytest.skip("Les tests Tk sont exécutés par le job Builder Windows.")
    pytest.importorskip("tkinter")


@pytest.fixture(scope="module")
def without_port_quests():
    """Older map authors are tested before the later quest pack is installed."""
    from scripts.brume_quest_catalog import CLUES, QUESTS

    def strip(project):
        ids = {q["id"] for q in QUESTS}
        project.content["quests"] = [
            q for q in project.content["quests"] if q["id"] not in ids
        ]
        project.content["achievements"] = [
            goal
            for goal in project.content["achievements"]
            if not (goal["condition"] == "quests" and goal.get("target") in ids)
        ]
        clues = {row[0] for row in CLUES}
        story = project.content["narrative"]
        for key in clues | {"brume_rapport_littoral"}:
            story["facts"].pop(key, None)
            story["npcs"].pop(key, None)
            project.content["sprites"]["bindings"].pop("npc:" + key, None)
        story["npcs"]["oriel"]["topics"] = [
            t for t in story["npcs"]["oriel"]["topics"] if t["id"] != "rapport_littoral"
        ]
        for data in project.maps.values():
            data["sites"] = [s for s in data["sites"] if s["id"] not in clues]

    return strip


@pytest.fixture(scope="module")
def story_base():
    from jeuxRPG.multiplayer.controller_project import Project

    return Project(Path(__file__).resolve().parents[1] / "projects/authored")


@pytest.fixture(scope="module")
def story_world(story_base):
    from jeuxRPG.multiplayer.world_topology import compile_world

    return compile_world(story_base.maps)
