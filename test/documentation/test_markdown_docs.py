from pathlib import Path

from scripts.check_markdown_docs import (
    check_file,
    collect_markdown,
    heading_anchors,
    strip_code,
)


def test_heading_anchors_support_unicode_and_duplicate_headings():
    anchors = heading_anchors("# Équipement\n\n## Équipement\n")
    assert "équipement" in anchors
    assert "équipement-1" in anchors


def test_relative_link_and_anchor_are_valid(tmp_path):
    root = tmp_path
    target = root / "guide.md"
    target.write_text("# Guide\n\n## Équipement\n", encoding="utf-8")
    source = root / "README.md"
    source.write_text("[Voir](guide.md#équipement)\n", encoding="utf-8")
    assert check_file(source, root) == []


def test_missing_anchor_is_reported(tmp_path):
    root = tmp_path
    target = root / "guide.md"
    target.write_text("# Guide\n", encoding="utf-8")
    source = root / "README.md"
    source.write_text("[Voir](guide.md#absent)\n", encoding="utf-8")
    errors = check_file(source, root)
    assert len(errors) == 1
    assert "ancre absente" in errors[0]


def test_reference_style_link_target_is_checked(tmp_path):
    root = tmp_path
    source = root / "README.md"
    source.write_text("[Guide][guide]\n\n[guide]: missing.md\n", encoding="utf-8")
    errors = check_file(source, root)
    assert any("cible absente" in error for error in errors)


def test_code_blocks_are_ignored():
    fence = chr(96) * 3
    markdown = (
        "Example:\n\n"
        + fence
        + "md\n[bad](missing.md)\n"
        + fence
        + "\n\n[good](guide.md)\n"
    )
    clean = strip_code(markdown)
    assert "[bad]" not in clean
    assert "[good]" in clean


def test_every_python_package_has_a_readme():
    root = Path(__file__).resolve().parents[2] / "jeuxRPG"
    missing = [
        path.parent.relative_to(root.parent) / "README.md"
        for path in root.rglob("__init__.py")
        if not (path.parent / "README.md").is_file()
    ]
    assert not missing, "Packages Python sans README : " + ", ".join(map(str, missing))


def test_documentation_index_lists_every_markdown_file():
    root = Path(__file__).resolve().parents[2]
    index = (root / "docs" / "INDEX.md").read_text(encoding="utf-8")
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
    missing = [
        path.relative_to(root).as_posix()
        for path in root.rglob("*.md")
        if path.relative_to(root).as_posix() != "docs/INDEX.md"
        and path.relative_to(root).as_posix() not in index
        and not any(part in ignored for part in path.relative_to(root).parts)
    ]
    assert not missing, "Documents absents de l'index : " + ", ".join(missing)


def test_all_repository_markdown_links_and_anchors_resolve():
    root = Path(__file__).resolve().parents[2]
    failures = [
        error for path in collect_markdown(root) for error in check_file(path, root)
    ]
    assert not failures, "\n".join(failures)


def test_heading_anchor_preserves_inline_code_text():
    assert "installer-npm" in heading_anchors("## Installer `npm`")
