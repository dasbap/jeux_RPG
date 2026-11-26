"""Assemble rendered sprite-to-3D contact sheets and animated previews."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
LABELS = {
    "Knight": "Chevalier",
    "Mage": "Mage",
    "Archer": "Archer",
    "Priest": "Prêtre",
    "Necromancien": "Nécromancien",
}
DURATION = {"Idle": 1500, "Walk": 1000, "Attack": 750, "Hit": 500, "Death": 1000}
FRENCH = {
    "Idle": "Repos",
    "Walk": "Marche",
    "Attack": "Attaque",
    "Hit": "Impact",
    "Death": "Mort",
}


def font(size, bold=False):
    path = Path("C:/Windows/Fonts") / ("seguisb.ttf" if bold else "segoeui.ttf")
    return (
        ImageFont.truetype(str(path), size)
        if path.exists()
        else ImageFont.load_default(size=size)
    )


def card_image(path, size):
    image = Image.open(path).convert("RGBA")
    image.thumbnail(size, Image.Resampling.LANCZOS)
    return image


def overview(directory, manifest):
    canvas = Image.new("RGB", (1500, 580), "#eceddd")
    draw = ImageDraw.Draw(canvas)
    draw.text((44, 20), "LES TERRES DE ROSÉE", font=font(36, True), fill="#354b3d")
    draw.text(
        (46, 72),
        "Modèles articulés · palettes et identités des sprites du projet",
        font=font(22),
        fill="#6a7663",
    )
    sprites = json.loads(
        (ROOT / "projects/authored/content.json").read_text(encoding="utf-8")
    )["content"]["sprites"]
    for i, (key, label) in enumerate(LABELS.items()):
        x, y = 30 + i * 294, 118
        draw.rounded_rectangle((x, y, x + 280, y + 410), radius=20, fill="#e0e5d0")
        image = card_image(
            directory / ("entity_class_" + key.lower() + ".png"), (280, 280)
        )
        canvas.paste(image, (x, y + 12), image)
        sprite = sprites["assets"][sprites["bindings"]["class:" + key]]
        icon = Image.new("RGBA", (24, 24))
        for py, row in enumerate(sprite["frames"][0]):
            for px, value in enumerate(row):
                color = sprite["palette"][int(value, 16)]
                if color:
                    icon.putpixel(
                        (px, py),
                        tuple(int(color[j : j + 2], 16) for j in (1, 3, 5)) + (255,),
                    )
        icon = icon.resize((72, 72), Image.Resampling.NEAREST)
        canvas.paste(icon, (x + 18, y + 304), icon)
        draw.text((x + 98, y + 319), label, font=font(20, True), fill="#354b3d")
        draw.text((x + 98, y + 348), "5 animations", font=font(16), fill="#6a7663")
    draw.text(
        (44, 546),
        "Blender + GLB · géométrie originale low-poly · armes et teintes conservées",
        font=font(17),
        fill="#6a7663",
    )
    canvas.save(directory / "classes_overview.png")
    entries = list(manifest["models"].items())
    sheet = Image.new("RGB", (1600, ((len(entries) + 7) // 8) * 230 + 70), "#eceddd")
    labels = ImageDraw.Draw(sheet)
    labels.text(
        (24, 12),
        "47 modèles de base — corps, créatures, armes et objets",
        font=font(25, True),
        fill="#354b3d",
    )
    for i, (key, value) in enumerate(entries):
        x, y = (i % 8) * 200, 70 + (i // 8) * 230
        image = card_image(directory / (key + ".png"), (196, 196))
        sheet.paste(image, (x, y), image)
        label = value["name"].replace("Corps — ", "").replace("Arme — ", "")
        labels.text((x + 8, y + 194), label[:24], font=font(14), fill="#354b3d")
    sheet.save(directory / "all_models.png")


def motion(directory):
    frames_dir = directory / "motion"
    data = json.loads((frames_dir / "frames.json").read_text(encoding="utf-8"))
    for clip, names in data.items():
        frames = []
        for name in names:
            frame = Image.new("RGB", (400, 450), "#e8ecdc")
            draw = ImageDraw.Draw(frame)
            draw.text((22, 15), FRENCH[clip], font=font(25, True), fill="#354b3d")
            image = card_image(frames_dir / name, (384, 384))
            frame.paste(image, (8, 54), image)
            frames.append(frame)
        frames[0].save(
            directory / (clip.lower() + ".gif"),
            save_all=True,
            append_images=frames[1:],
            loop=0,
            duration=round(DURATION[clip] / len(frames)),
            disposal=2,
        )
    overview_frames = []
    for i in range(min(map(len, data.values()))):
        canvas = Image.new("RGB", (1250, 330), "#eceddd")
        draw = ImageDraw.Draw(canvas)
        for column, (clip, names) in enumerate(data.items()):
            draw.text(
                (column * 250 + 24, 16),
                FRENCH[clip],
                font=font(22, True),
                fill="#354b3d",
            )
            image = card_image(frames_dir / names[i], (250, 250))
            canvas.paste(image, (column * 250, 64), image)
        overview_frames.append(canvas)
    overview_frames[0].save(
        directory / "animations.gif",
        save_all=True,
        append_images=overview_frames[1:],
        duration=100,
        loop=0,
        disposal=2,
    )
    # A static pose sheet makes the movements reviewable even without GIF playback.
    sheet = Image.new("RGB", (1500, 1100), "#eceddd")
    draw = ImageDraw.Draw(sheet)
    for row, (clip, names) in enumerate(data.items()):
        draw.text(
            (20, row * 220 + 12), FRENCH[clip], font=font(21, True), fill="#354b3d"
        )
        for column in range(6):
            name = names[round(column * (len(names) - 1) / 5)]
            image = card_image(frames_dir / name, (220, 205))
            sheet.paste(image, (160 + column * 220, row * 220), image)
    sheet.save(directory / "animation_poses.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", default="dist/blender-rpg")
    args = parser.parse_args()
    directory = Path(args.directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    manifest["environment"] = {
        path.stem: {
            "file": path.relative_to(directory).as_posix(),
            "clips": [],
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in sorted((directory / "environment").glob("*.glb"))
    }
    (directory / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    overview(directory, manifest)
    motion(directory)
    archive = directory.parent / "rosee-modeles-3d.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(directory.rglob("*")):
            if path.is_file() and "motion" not in path.relative_to(directory).parts:
                bundle.write(path, "exports/" + path.relative_to(directory).as_posix())
        for name in ("sprite_pack.blend", "rosee_diorama.blend", "art-direction.json"):
            bundle.write(ROOT / "projects/3d" / name, "source/" + name)
        bundle.write(ROOT / "docs/BLENDER_MODELS.md", "GUIDE.md")
    print("Contact sheets, five clip GIFs, animation montage and pose sheet created")
    print("Archive:", archive)


if __name__ == "__main__":
    main()
