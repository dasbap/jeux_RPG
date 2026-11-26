"""Pytest configuration and fixtures."""

import os
import sys
from pathlib import Path

import pytest

repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root))


os.environ.setdefault(
    "RPG_MAPS_FILE", str(Path(__file__).parent / "fixtures" / "reference_world")
)


@pytest.fixture
def gui_display():
    if sys.platform != "win32" and not os.environ.get("DISPLAY"):
        pytest.skip("Les tests Tk sont exécutés par le job Builder Windows.")
    pytest.importorskip("tkinter")
