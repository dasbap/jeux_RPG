"""Builder integration and real-engine regression checks for the port quests."""

import os
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.map_playability import issues
from scripts.author_brume_quests import author
from scripts.brume_quest_catalog import QUESTS


def test_port_quests_preserve_old_story_and_round_trip(tmp_path):
    source = Path(__file__).resolve().parents[2] / "projects/authored"
    target = tmp_path / "project"
    shutil.copytree(source, target)
    project = Project(target)
    # Remove only the expansion to exercise its author after it has been delivered.
    ids = {q["id"] for q in QUESTS}
    project.content["quests"] = [
        q for q in project.content["quests"] if q["id"] not in ids
    ]
    before = deepcopy(project.content["quests"])
    assert author(project)
    assert len(project.content["quests"]) == len(before) + 8
    assert all(q in project.content["quests"] for q in before)
    state = deepcopy(project.state())
    assert not author(project)
    assert project.state() == state
    assert project.validate()
    assert not issues(project.maps)
    project.save()
    assert Project(target).state() == project.state()


def test_delivered_port_quests_complete_in_the_real_engine():
    root = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, str(root / "test/checks/verify_brume_quests.py")],
        cwd=root,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
