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
    trigger_indent = min(len(line) - len(line.lstrip()) for line in trigger_lines)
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
    release_checks = (ROOT / "test/checks/verify_release_checks.py").read_text(
        encoding="utf-8"
    )
    required_block = re.search(r"REQUIRED = \((.*?)\)", release_checks, re.DOTALL)
    assert required_block
    required_checks = re.findall(r'"([^"]+)"', required_block.group(1))
    assert len(required_checks) == 9
    assert all(check in documentation for check in required_checks)
    preview_workflow = (ROOT / ".github/workflows/vercel-preview.yml").read_text(
        encoding="utf-8"
    )
    preview_triggers = re.search(
        r"(?ms)^on:\\n((?:^[ \\t]+.*\\n?)*)", preview_workflow
    )
    assert preview_triggers
    assert re.findall(
        r"(?m)^  ([A-Za-z_][A-Za-z0-9_-]*):", preview_triggers.group(1)
    ) == ["workflow_dispatch"]
    assert "ne déclare pas de déclencheur automatique sur les PR" in documentation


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

def test_all_markdown_local_links_resolve():
    broken = []
    skipped_directories = {"node_modules", "vendor", "Library", "Packages"}
    scheme = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)
    link_pattern = re.compile(r"!?\[[^\]]*\]\(\s*(<[^>]+>|[^)\s]+)")
    definition_pattern = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(<[^>]+>|\S+)")
    for path in ROOT.rglob("*.md"):
        relative = path.relative_to(ROOT)
        if any(part in skipped_directories for part in relative.parts):
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        fence = None
        for line_number, line in enumerate(lines, 1):
            fence_match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
            if fence is not None:
                if (
                    fence_match
                    and fence_match.group(1)[0] == fence[0]
                    and len(fence_match.group(1)) >= len(fence)
                    and not fence_match.group(2).strip()
                ):
                    fence = None
                continue
            if fence_match:
                fence = fence_match.group(1)
                continue
            plain = re.sub(r"`+[^`]*`+", "", line)
            matches = list(link_pattern.finditer(plain))
            definition = definition_pattern.match(plain)
            if definition:
                matches.append(definition)
            for match in matches:
                target = match.group(1)
                if target.startswith("<"):
                    target = target[1:-1]
                if not target or target.startswith("//") or scheme.match(target):
                    continue
                file_part = target.split("#", 1)[0].split("?", 1)[0]
                destination = path if not file_part else path.parent / file_part
                resolved = destination.resolve()
                try:
                    resolved.relative_to(ROOT.resolve())
                except ValueError:
                    broken.append(\n                        f"{relative}:{line_number}: link escapes repository: {target}"\n                    )
                    continue
                if not resolved.exists():
                    broken.append(f"{relative}:{line_number}: missing target: {target}")
    assert not broken, "\n".join(broken)
