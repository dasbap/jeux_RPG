import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_solo_save_documentation_matches_preserved_tables():
    source = (ROOT / "scripts/repair_solo_save.py").read_text(encoding="utf-8")
    documentation = (ROOT / "docs/SAUVEGARDE_SOLO_CACHE.md").read_text(encoding="utf-8")
    expected_tables = (
        "players",
        "browser_characters",
        "browser_settings",
        "tutorials",
    )
    assert all(f'"{table}"' in source for table in expected_tables)
    assert "joueurs, personnages, paramètres et tutoriels" in documentation
    assert "paramètres et aventures" not in documentation


def test_vercel_publication_documentation_matches_manual_trigger():
    workflow = (ROOT / ".github/workflows/deploy-vercel.yml").read_text(
        encoding="utf-8"
    )
    documentation = (ROOT / "docs/VERCEL.md").read_text(encoding="utf-8")
    lines = workflow.splitlines()
    trigger_index = next(
        index for index, line in enumerate(lines) if line.strip() == "on:"
    )
    trigger_lines = []
    for line in lines[trigger_index + 1 :]:
        if line and not line[0].isspace():
            break
        if line.strip() and not line.lstrip().startswith("#"):
            trigger_lines.append(line)
    trigger_indent = min(
        len(line) - len(line.lstrip()) for line in trigger_lines
    )
    triggers = [
        match.group(1)
        for line in trigger_lines
        if (
            match := re.fullmatch(
                rf" {{{trigger_indent}}}([A-Za-z_][A-Za-z0-9_-]*):[ \\t]*(?:#.*)?",
                line,
            )
        )
    ]
    assert triggers == ["workflow_dispatch"]
    assert "uniquement par un lancement manuel" in documentation
    assert "à chaque push" not in documentation.lower()


def test_main_interactive_help_dispatches_to_cli_parser():
    result = subprocess.run(
        [sys.executable, "main.py", "--interactive", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "Arène RPG persistante et craft" in result.stdout
    assert "--interactive" in result.stdout
