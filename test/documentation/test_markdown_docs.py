from pathlib import Path

from scripts.check_markdown_docs import check_file, heading_anchors, strip_code


def test_heading_anchors_support_unicode_and_duplicate_headings():
    anchors = heading_anchors("# Équipement

## Équipement
")
    assert "équipement" in anchors
    assert "équipement-1" in anchors


def test_relative_link_and_anchor_are_valid(tmp_path):
    root = tmp_path
    target = root / "guide.md"
    target.write_text("# Guide

## Équipement
", encoding="utf-8")
    source = root / "README.md"
    source.write_text("[Voir](guide.md#équipement)
", encoding="utf-8")
    assert check_file(source, root) == []


def test_missing_anchor_is_reported(tmp_path):
    root = tmp_path
    target = root / "guide.md"
    target.write_text("# Guide
", encoding="utf-8")
    source = root / "README.md"
    source.write_text("[Voir](guide.md#absent)
", encoding="utf-8")
    errors = check_file(source, root)
    assert len(errors) == 1
    assert "ancre absente" in errors[0]


def test_reference_style_link_target_is_checked(tmp_path):
    root = tmp_path
    source = root / "README.md"
    source.write_text("[Guide][guide]

[guide]: missing.md
", encoding="utf-8")
    errors = check_file(source, root)
    assert any("cible absente" in error for error in errors)


def test_code_blocks_are_ignored():
    markdown = "Example:

```md
[bad](missing.md)
```

[good](guide.md)
"
    clean = strip_code(markdown)
    assert "[bad]" not in clean
    assert "[good]" in clean
