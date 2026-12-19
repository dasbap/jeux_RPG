from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

FENCE = re.compile(r"^\s*(\x60{3,}|~{3,})")
INLINE_CODE = re.compile(r"(\x60+).*?\1")
LINK = re.compile(r"!?(?:\[[^\]]*\])\((<[^>]+>|[^)]+)\)")
REFERENCE = re.compile(r"^\s*\[([^\]]+)\]:\s*(<[^>]+>|\S+)", re.MULTILINE)
HTML_TARGET = re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
HTML_ID = re.compile(r"""<(?:a|h[1-6])\b[^>]*\bid=["']([^"']+)["']""", re.IGNORECASE)
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def strip_code(markdown: str) -> str:
    """Remove fenced and inline code before analysing Markdown references."""
    output = []
    fence_char = None
    fence_size = 0
    for line in markdown.splitlines():
        match = FENCE.match(line)
        if match:
            marker = match.group(1)
            if fence_char is None:
                fence_char, fence_size = marker[0], len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_size:
                fence_char, fence_size = None, 0
            output.append("")
        elif fence_char is None:
            output.append(INLINE_CODE.sub("", line))
        else:
            output.append("")
    return "\n".join(output)


def heading_anchors(markdown: str) -> set[str]:
    """Build the GitHub-style heading and explicit HTML anchor set."""
    anchors = set()
    counts: dict[str, int] = {}
    fence_char = None
    fence_size = 0
    for line in markdown.splitlines():
        fence = FENCE.match(line)
        if fence:
            marker = fence.group(1)
            if fence_char is None:
                fence_char, fence_size = marker[0], len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_size:
                fence_char, fence_size = None, 0
            continue
        if fence_char is not None:
            continue
        explicit = HTML_ID.search(line)
        if explicit:
            anchors.add(explicit.group(1))
        match = HEADING.match(line)
        if not match:
            continue
        heading = re.sub(r"!?(?:\\[([^\\]]*)\\])\\([^)]*\\)", r"\\1", match.group(2))
        heading = re.sub(r"<[^>]+>", "", heading)
        heading = re.sub(r"[\\x60*_~]", "", heading).strip().lower()
        heading = unicodedata.normalize("NFC", heading)
        slug = re.sub(r"[^\\w -]", "", heading, flags=re.UNICODE)
        slug = re.sub(r"\\s+", "-", slug.strip())
        occurrence = counts.get(slug, 0)
        counts[slug] = occurrence + 1
        anchors.add(slug if occurrence == 0 else f"{slug}-{occurrence}")
    return anchors


def _target_value(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<") and ">" in value:
        value = value[1 : value.index(">")]
    else:
        value = value.split(maxsplit=1)[0] if value else ""
    return value


def markdown_targets(markdown: str):
    """Yield source offsets and destinations for Markdown and HTML links."""
    clean = strip_code(markdown)
    for match in LINK.finditer(clean):
        yield match.start(), _target_value(match.group(1))
    for match in HTML_TARGET.finditer(clean):
        yield match.start(), match.group(1).strip()
    for match in REFERENCE.finditer(clean):
        yield match.start(), _target_value(match.group(2))


def check_file(path: Path, root: Path) -> list[str]:
    """Return local link, reference and anchor errors found in one document."""
    errors = []
    try:
        markdown = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"{path}: lecture impossible: {exc}"]
    clean = strip_code(markdown)
    references = {label.casefold() for label, _ in REFERENCE.findall(clean)}
    for label in re.findall(r"(?<!!)\[([^\]]+)\]\[([^\]]*)\]", clean):
        reference = (label[1] or label[0]).casefold()
        if reference not in references:
            errors.append(
                f"{path.relative_to(root)}: référence Markdown non définie: {reference}"
            )
    anchors_cache = {}
    for offset, raw_target in markdown_targets(markdown):
        if not raw_target or (
            not raw_target.startswith("#") and SCHEME.match(raw_target)
        ):
            continue
        parsed = urlsplit(raw_target)
        if parsed.scheme or parsed.netloc:
            continue
        destination = (
            (root / unquote(parsed.path).lstrip("/")).resolve()
            if parsed.path.startswith("/")
            else (path.parent / unquote(parsed.path)).resolve()
            if parsed.path
            else path.resolve()
        )
        try:
            destination.relative_to(root.resolve())
        except ValueError:
            errors.append(f"{path.relative_to(root)}: lien hors dépôt: {raw_target}")
            continue
        if not destination.exists():
            line = markdown.count("\n", 0, offset) + 1
            errors.append(
                f"{path.relative_to(root)}:{line}: cible absente: {raw_target}"
            )
            continue
        if (
            parsed.fragment
            and destination.is_file()
            and destination.suffix.lower() in {".md", ".markdown"}
        ):
            if destination not in anchors_cache:
                anchors_cache[destination] = heading_anchors(
                    destination.read_text(encoding="utf-8")
                )
            if unquote(parsed.fragment) not in anchors_cache[destination]:
                line = markdown.count("\n", 0, offset) + 1
                errors.append(
                    f"{path.relative_to(root)}:{line}: ancre absente: {raw_target}"
                )
    return errors


def collect_markdown(root: Path) -> list[Path]:
    """Collect tracked-tree-style Markdown candidates below the repository root."""
    ignored = {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        ".ui-test",
        ".solo-test",
        "dist",
        "build",
    }
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file()
        and path.suffix.lower() in {".md", ".markdown"}
        and not any(part in ignored for part in path.relative_to(root).parts)
    )


def main() -> int:
    """Run the repository-wide Markdown validation command."""
    parser = argparse.ArgumentParser(
        description="Vérifie les liens et ancres des documents Markdown du dépôt."
    )
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--paths",
        nargs="*",
        help="Fichiers ou dossiers à vérifier ; par défaut tout le dépôt.",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    paths = (
        [(root / value).resolve() for value in args.paths]
        if args.paths
        else collect_markdown(root)
    )
    files = []
    for path in paths:
        files.extend([path] if path.is_file() else collect_markdown(path))
    files = sorted(set(files))
    failures = [error for path in files for error in check_file(path, root)]
    if failures:
        print("\n".join(failures))
        print(f"\nÉchec : {len(failures)} problème(s) sur {len(files)} fichier(s).")
        return 1
    print(
        f"OK : {len(files)} fichier(s) Markdown vérifié(s), liens locaux et ancres valides."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
