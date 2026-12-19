"""Découper le journal nettoyé et préparer ses ornements SVG réutilisables.

Usage depuis la racine : python projects/ui/journal/prepare_assets.py
Cette préparation d'assets ne construit aucune application.
"""

import base64
import hashlib
import io
import json
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ASSETS = HERE / "assets"
MASTER = HERE / "source/journal-cleaned.png"


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def svg(body, width, height):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">{body}</svg>\n'
    )


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    source = Image.open(MASTER).convert("RGBA")
    if source.size != (1679, 937):
        raise ValueError("La découpe attend le master contrôlé de 1679 × 937 pixels.")
    records = []

    def save(name, image, method, **extra):
        target = ASSETS / name
        image.save(target)
        records.append(
            {
                "file": name,
                "format": "png",
                "width": image.width,
                "height": image.height,
                "method": method,
                **extra,
            }
        )

    cover_box = (39, 23, 1643, 929)
    save(
        "journal-open.png",
        source.crop(cover_box),
        "trimmed_cleaned_master",
        source_rect=list(cover_box),
    )
    for name, box in [
        ("page-left.png", (79, 61, 795, 889)),
        ("page-right.png", (886, 61, 1602, 889)),
    ]:
        page = source.crop(box)
        mask = Image.new("L", page.size)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, page.width - 1, page.height - 1), radius=28, fill=255
        )
        page.putalpha(ImageChops.multiply(page.getchannel("A"), mask))
        save(name, page, "cropped_page_with_corner_mask", source_rect=list(box))

    intervals = []
    start = None
    for y in range(80, 880):
        red, green, blue, _ = source.getpixel((864, y))
        dark = (red + green + blue) / 3 < 185
        if dark and start is None:
            start = y
        elif not dark and start is not None:
            if y - start >= 4:
                intervals.append((start, y))
            start = None
    if not 8 <= len(intervals) <= 20:
        raise ValueError(f"Anneaux non détectés de façon fiable : {intervals}")

    binding_box = (793, 62, 886, 890)
    binding = source.crop(binding_box)
    binding_mask = Image.new("L", binding.size)
    draw = ImageDraw.Draw(binding_mask)
    draw.rectangle((40, 0, 54, binding.height), fill=255)
    for top, bottom in intervals:
        draw.rounded_rectangle((3, top - 65, 89, bottom - 59), radius=9, fill=255)
    binding.putalpha(ImageChops.multiply(binding.getchannel("A"), binding_mask))
    save(
        "binding.png",
        binding,
        "cropped_binding_with_shape_mask",
        source_rect=list(binding_box),
    )

    top, bottom = intervals[0]
    ring_box = (793, top - 4, 886, bottom + 4)
    ring = source.crop(ring_box)
    ring_mask = Image.new("L", ring.size)
    draw = ImageDraw.Draw(ring_mask)
    mid_y = ring.height // 2
    draw.rounded_rectangle((7, mid_y - 4, 85, mid_y + 3), radius=3, fill=255)
    draw.ellipse((3, 1, 25, ring.height - 2), fill=255)
    draw.ellipse((68, 1, 90, ring.height - 2), fill=255)
    ring.putalpha(ImageChops.multiply(ring.getchannel("A"), ring_mask))
    save(
        "ring.png",
        ring,
        "cropped_single_ring_with_shape_mask",
        source_rect=list(ring_box),
    )
    for name, box in [
        ("paper-texture.png", (220, 210, 476, 466)),
        ("leather-texture.png", (130, 35, 370, 57)),
    ]:
        save(
            name,
            source.crop(box).convert("RGB"),
            "material_sample",
            source_rect=list(box),
            alpha_required=False,
        )

    buffer = io.BytesIO()
    Image.open(ASSETS / "leather-texture.png").save(buffer, format="PNG")
    texture = base64.b64encode(buffer.getvalue()).decode("ascii")

    def save_svg(name, body, width, height, family):
        (ASSETS / name).write_text(svg(body, width, height), encoding="utf-8")
        records.append(
            {
                "file": name,
                "format": "svg",
                "width": width,
                "height": height,
                "method": "native_vector_using_extracted_palette_and_material",
                "family": family,
            }
        )

    def painted_shape(shape, color, width, height, stitch):
        return (
            '<defs><clipPath id="edge">' + shape + "</clipPath></defs>"
            '<g clip-path="url(#edge)">'
            f'<rect width="{width}" height="{height}" fill="{color}"/>'
            f'<image href="data:image/png;base64,{texture}" width="{width}" height="{height}" '
            'preserveAspectRatio="none" opacity=".22"/>'
            "</g>"
            + shape.replace(
                'fill="none"', 'fill="none" stroke="#3b251b" stroke-width="3"'
            )
            + stitch
        )

    side_shape = '<path d="M5 4H215L202 42L215 80H5Z" fill="none"/>'
    side_stitch = '<path d="M13 11H204L192 42L204 73H13" fill="none" stroke="#d8b68a" stroke-width="1.5" stroke-dasharray="5 4" opacity=".6"/>'
    for name, color in [
        ("bookmark-normal.svg", "#805033"),
        ("bookmark-blue.svg", "#3f6070"),
        ("bookmark-active.svg", "#55715b"),
    ]:
        save_svg(
            name,
            painted_shape(side_shape, color, 220, 84, side_stitch),
            220,
            84,
            "bookmark",
        )

    top_shape = '<path d="M4 60V15Q4 4 15 4H209Q220 4 220 15V60Z" fill="none"/>'
    top_stitch = '<path d="M11 59V16Q11 11 16 11H208Q213 11 213 16V59" fill="none" stroke="#d8b68a" stroke-width="1.5" stroke-dasharray="5 4"/>'
    for name, color in [
        ("context-tab-normal.svg", "#795035"),
        ("context-tab-active.svg", "#53705a"),
    ]:
        save_svg(
            name,
            painted_shape(top_shape, color, 224, 64, top_stitch),
            224,
            64,
            "context-tab",
        )

    for name, active in [("slot-normal.svg", False), ("slot-active.svg", True)]:
        body = '<rect x="5" y="5" width="118" height="118" rx="17" fill="#a68b5d" fill-opacity=".12"/>'
        body += '<rect x="5" y="5" width="118" height="118" rx="17" fill="none" '
        body += (
            'stroke="#526b50" stroke-width="4"/>'
            if active
            else 'stroke="#9f885f" stroke-dasharray="5 4" stroke-width="1.5"/>'
        )
        if active:
            body += '<rect x="11" y="11" width="106" height="106" rx="12" fill="none" stroke="#f8edd0" stroke-width="2"/>'
        save_svg(name, body, 128, 128, "slot")
    save_svg(
        "button.svg",
        '<rect x="2" y="2" width="216" height="60" rx="10" fill="#55715b" stroke="#805739" stroke-width="3"/><rect x="7" y="7" width="206" height="50" rx="6" fill="none" stroke="#c9b486" stroke-width="1"/>',
        220,
        64,
        "button",
    )
    save_svg(
        "divider.svg",
        '<path d="M4 12H187M213 12H396" stroke="#b6a075" stroke-width="1"/><path d="m192 12 8-4 8 4-8 4z" fill="#b6a075"/>',
        400,
        24,
        "divider",
    )

    icon_source = (ROOT / "jeuxRPG/multiplayer/web/app_world.js").read_text(
        encoding="utf-8"
    )
    icon_block = icon_source.split("const paths={", 1)[1].split("\n  };", 1)[0]
    icons = dict(re.findall(r"^\s*(\w+):'([^']+)'", icon_block, re.M))
    symbols = "".join(
        f'<symbol id="{name}" viewBox="0 0 24 24"><path d="{path}"/></symbol>'
        for name, path in icons.items()
    )
    (ASSETS / "icons.svg").write_text(svg(symbols, 24, 24), encoding="utf-8")
    write_json(HERE / "preview-icons.json", icons)
    (HERE / "preview-icons.js").write_text(
        "window.JOURNAL_ICON_PATHS = " + json.dumps(icons, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    records.append(
        {
            "file": "icons.svg",
            "format": "svg",
            "width": 24,
            "height": 24,
            "method": "existing_game_vector_paths",
            "source": "jeuxRPG/multiplayer/web/app_world.js:12",
        }
    )
    for record in records:
        record["sha256"] = hashlib.sha256(
            (ASSETS / record["file"]).read_bytes()
        ).hexdigest()
        record["technical_checks_passed"] = False
    write_json(
        HERE / "manifest.json",
        {
            "date": "2026-11-28",
            "status": "asset_candidate_not_integrated_in_game",
            "architecture": "existing_HTML_CSS_classic_JavaScript_client",
            "source": {
                "file": "source/journal-cleaned.png",
                "size": list(source.size),
                "sha256": hashlib.sha256(MASTER.read_bytes()).hexdigest(),
                "origin": "OpenAI imagegen cleanup of the user's approved Gemini journal concept attached in the conversation",
                "operation": "Remove interface content and restore blank paper; preserve the approved book style",
                "license": "User-supplied generated concept and derived edit; no third-party CC0 licence is asserted",
            },
            "book_source_rect": list(cover_box),
            "page_safe_areas_normalized": {
                "left": [0.06, 0.075, 0.465, 0.92],
                "right": [0.535, 0.075, 0.94, 0.92],
            },
            "ring_intervals_in_master": intervals,
            "assets": records,
            "runtime_rules": [
                "Keep all labels, values, filters, pagination and icons in code.",
                "Contextual filters belong above the two pages and depend on the active menu.",
                "Mirror bookmark decoration only; keep text and icons upright.",
                "Preserve ring and corner proportions; use pages and a repeated ring for variable-height layouts.",
                "Do not infer capacity, weights, prices or knowledge thresholds from demonstration content.",
            ],
        },
    )
    print(
        json.dumps(
            {"assets": len(records), "rings": len(intervals), "directory": str(ASSETS)},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
