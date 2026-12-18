import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
LINK_PATTERN = re.compile(r"!?(?:\[[^\]]*\])\(([^)]+)\)")
FENCE_PATTERN = re.compile(r"^\s*(" + r"`{3,}|~{3,}" + r").*$", re.MULTILINE)


def _without_code_blocks(markdown):
    lines = markdown.splitlines()
    result = []
    fence = None
    for line in lines:
        match = FENCE_PATTERN.match(line)
        if match:
            marker = match.group(1)
            if fence is None:
                fence = marker[0]
            elif marker[0] == fence:
                fence = None
            result.append("")
        elif fence is None:
            result.append(re.sub(r"`+[^\`]*`+", "", line))
        else:
            result.append("")
    return "\n".join(result)


def _readme_files():
    ignored = {".git", ".venv", "venv", "node_modules", ".ui-test", "dist"}
    return sorted(
        path
        for path in ROOT.rglob("README.md")
        if not any(part in ignored for part in path.relative_to(ROOT).parts)
    )


def test_readme_relative_links_resolve_inside_repository():
    failures = []
    for source in _readme_files():
        markdown = _without_code_blocks(source.read_text(encoding="utf-8"))
        for match in LINK_PATTERN.finditer(markdown):
            target = match.group(1).strip().split()[0].strip("<>")
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            destination = (source.parent / unquote(parsed.path)).resolve()
            try:
                destination.relative_to(ROOT)
            except ValueError:
                failures.append(
                    f"{source.relative_to(ROOT)}: lien hors dépôt: {target}"
                )
                continue
            if not destination.exists():
                line = markdown.count("\n", 0, match.start()) + 1
                failures.append(
                    f"{source.relative_to(ROOT)}:{line}: cible absente: {target}"
                )
    assert not failures, "\n".join(failures)
