import io
import json
import zipfile
from types import SimpleNamespace

import pytest
from test_living_world import no_network  # noqa: F401

from jeuxRPG.multiplayer.browser_solo_assets import engine_archive
from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.sprite_catalog import PixelDocument, blank, original, validate
from jeuxRPG.multiplayer.state_bundles import encode


def data():
    return {"assets": {"hero": original()}, "bindings": {"class:Knight": "hero"}}


def test_legacy_project_and_sprite_roundtrip(tmp_path):
    project = Project(tmp_path / "project")
    before = project.state()
    project.content["sprites"] = data()
    project.save()
    loaded = Project(project.directory)
    assert loaded.content["sprites"] == data()
    loaded.restore(before)
    assert loaded.content.get("sprites", {"assets": {}, "bindings": {}}) != data()


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["assets"]["hero"].update(width=33),
        lambda d: d["assets"]["hero"].update(width=True),
        lambda d: d["assets"]["hero"].update(frame_ms=1),
        lambda d: d["assets"]["hero"]["palette"].__setitem__(1, "url(https://invalid)"),
        lambda d: d["assets"]["hero"]["palette"].__setitem__(0, "#ffffff"),
        lambda d: d["assets"]["hero"]["frames"][0].__setitem__(0, "x" * 16),
        lambda d: d["assets"]["hero"].update(frames=[]),
        lambda d: d["assets"]["hero"].update(frames=[blank()["frames"][0]] * 9),
        lambda d: d["bindings"].update({"class:Knight": "absent"}),
        lambda d: d["bindings"].update({"class:Knight": []}),
        lambda d: d["bindings"].update({"image:https://invalid": "hero"}),
        lambda d: d["assets"]["hero"].update(
            metadata={
                "asset_type": "unknown",
                "style": "pixel_art",
                "prompt": "A hero",
                "generator": "ai",
            }
        ),
    ],
)
def test_invalid_or_remote_sprite_data_is_rejected(change):
    document = data()
    change(document)
    with pytest.raises(ValueError):
        validate(document)


def test_pixel_budget_and_stable_undo_redo():
    document = PixelDocument(blank(size=8))
    document.checkpoint()
    document.paint(2, 2, 3, fill=True)
    assert document.sprite["frames"][0] == ["3" * 8] * 8
    document.undo()
    assert document.sprite == blank(size=8)
    document.undo(redo=True)
    document.add_frame()
    document.paint(2, 2, 0)
    assert document.sprite["frames"][0][2][2] == "3"
    assert document.sprite["frames"][1][2][2] == "0"
    oversized = {
        "assets": {f"sprite_{i}": blank(size=32) for i in range(64)},
        "bindings": {},
    }
    oversized["assets"]["sprite_0"]["frames"] *= 2
    for sprite in oversized["assets"].values():
        sprite["frames"] = sprite["frames"] * (8 // len(sprite["frames"]))
    with pytest.raises(ValueError, match="budget"):
        validate(oversized)


def test_unknown_entity_prevents_a_project_save(tmp_path):
    project = Project(tmp_path / "project")
    project.content["sprites"] = data()
    project.content["sprites"]["bindings"]["mob:missing_mob"] = "hero"
    with pytest.raises(ValueError, match="entité absente"):
        project.validate()


def test_sprite_data_survives_delta_and_is_packaged_without_external_images():
    state = {"session": {"tutorial": {"sprites": data()}}}
    first = encode(state)
    assert first["bundles"]["session/tutorial/sprites"] == data()
    state["session"]["tutorial"]["sprites"]["bindings"] = {}
    assert (
        "session/tutorial/sprites"
        in encode(state, json.dumps(first["hashes"]))["bundles"]
    )
    with zipfile.ZipFile(io.BytesIO(engine_archive())) as archive:
        assert "jeuxRPG/multiplayer/sprite_catalog.py" in archive.namelist()


def test_tk_editor_paint_frames_png_association_rename_and_reopen(tmp_path):
    import tkinter as tk

    from jeuxRPG.multiplayer.sprite_maker import SpriteMaker

    root = tk.Tk()
    root.withdraw()
    project = Project(tmp_path / "project")
    history = []

    def changed(before):
        project.validate()
        history.append(before)

    maker = None
    try:
        maker = SpriteMaker(root, project, changed, visible=False)
        maker.identifier.set("pixel_test")
        maker.name.set("Personnage original")
        maker.start_stroke(SimpleNamespace(x=maker.cell * 2 + 1, y=maker.cell * 3 + 1))
        assert maker.document.sprite["frames"][0][3][2] == "3"
        maker.frame_action(True)
        maker.document.paint(3, 3, 4)
        assert maker.apply()
        target = next(
            label for label, key in maker.target_labels.items() if key == "class:Knight"
        )
        maker.target.set(target)
        maker.asset.set("pixel_test")
        maker.weapon.set("(Aucune)")
        maker.tint.set("")
        maker.bind_sprite()
        assert project.content["sprites"]["bindings"]["class:Knight"] == "pixel_test"
        maker.identifier.set("renamed_test")
        assert maker.apply()
        assert "pixel_test" not in project.content["sprites"]["assets"]
        assert project.content["sprites"]["bindings"]["class:Knight"] == "renamed_test"
        path = tmp_path / "sprite.png"
        maker.export_png(str(path))
        assert path.is_file()
        maker.import_png(str(path))
        imported = maker.document.sprite
        assert imported["frames"][0][0][0] == "0"
        assert imported["frames"][0][3][2] != "0"
        project.save()
        restored = Project(project.directory)
        assert restored.content["sprites"] == project.content["sprites"]
        project.restore(history[-1])
        assert project.content["sprites"]["bindings"]["class:Knight"] == "pixel_test"
    finally:
        if maker is not None:
            maker.window.after_cancel(maker.timer)
            maker.window.destroy()
        root.destroy()


def test_controller_sprite_tab_and_global_undo_redo(tmp_path):
    import tkinter as tk

    from jeuxRPG.multiplayer.controller import Controller
    from jeuxRPG.multiplayer.sprite_maker import SpriteMaker

    root = tk.Tk()
    root.withdraw()
    maker = None
    try:
        project = Project(tmp_path / "controller-project")
        screen = Controller(root, project)
        notebook = screen.workspace.notebook
        navigation = screen.workspace.navigation
        page = screen.page_ids["sprites"]
        assert page in notebook.tabs()
        assert notebook.tab(page, "text") == "Sprites / Sprite Maker"
        assert navigation.exists("sprites")
        assert navigation.item("sprites", "text") == "Sprites / Sprite Maker"
        navigation.selection_set("sprites")
        screen.workspace.navigate()
        assert notebook.select() == page
        maker = SpriteMaker(root, project, screen.finish_change, visible=False)
        maker.identifier.set("undo_test")
        assert maker.apply()
        assert "undo_test" in project.content["sprites"]["assets"]
        screen.undo()
        assert (
            "undo_test" not in project.content.get("sprites", {"assets": {}})["assets"]
        )
        screen.redo()
        assert "undo_test" in project.content["sprites"]["assets"]
    finally:
        if maker is not None:
            maker.window.after_cancel(maker.timer)
            maker.window.destroy()
        root.destroy()


def test_generated_sprite_replacement_preserves_catalog_references(
    tmp_path, monkeypatch
):
    import tkinter as tk

    from jeuxRPG.multiplayer.sprite_maker import SpriteMaker

    root = tk.Tk()
    root.withdraw()
    project = Project(tmp_path / "generated-replacement")
    body = original("Old body")
    weapon = blank("Sword", 16)
    weapon["layer"] = "weapon"
    project.content["sprites"] = {
        "assets": {"hero": body, "sword": weapon},
        "bindings": {"class:Knight": "hero"},
        "equipment": {"class:Knight": "sword"},
        "colors": {"class:Knight": "#336699"},
    }
    maker = None
    try:
        maker = SpriteMaker(
            root, project, lambda before: project.validate(), visible=False
        )
        generated = original("Generated hero", accent="#aa5533")
        generated["metadata"] = {
            "asset_type": "character",
            "style": "pixel_art",
            "prompt": "A medieval hero",
            "generator": "ai",
        }
        generated["frames"][0][0] = "0000000000000000"
        generated["frames"].append(list(generated["frames"][0]))
        generated["frames"][1][0] = "1000000000000000"
        generated["frame_ms"] = 240
        from tkinter import messagebox

        preview = maker.show_generated_preview(generated, "hero")
        monkeypatch.setattr(messagebox, "askyesno", lambda *args, **kwargs: True)
        accept = next(
            widget
            for widget in preview.winfo_children()[-1].winfo_children()
            if widget.cget("text") == "Valider et insérer au catalogue"
        )
        accept.invoke()
        assert not preview.winfo_exists()
        sprites = project.content["sprites"]
        assert sprites["assets"]["hero"]["name"] == "Generated hero"
        assert sprites["assets"]["hero"]["metadata"]["prompt"] == "A medieval hero"
        export_path = tmp_path / "generated.png"
        maker.export_png(str(export_path))
        from PIL import Image

        with Image.open(export_path) as exported:
            assert exported.info["rpg_sprite_prompt"] == "A medieval hero"
            assert exported.info["rpg_sprite_frame_count"] == "2"
            assert exported.info["rpg_sprite_frame_ms"] == "240"
            assert exported.size == (32, 16)
        maker.import_png(str(export_path))
        assert maker.document.sprite["metadata"]["prompt"] == "A medieval hero"
        assert len(maker.document.sprite["frames"]) == 2
        assert maker.document.sprite["frames"][0][0][0] == "0"
        assert maker.document.sprite["frames"][1][0][0] != "0"
        assert maker.document.sprite["frame_ms"] == 240
        assert sprites["bindings"] == {"class:Knight": "hero"}
        assert sprites["equipment"] == {"class:Knight": "sword"}
        assert sprites["colors"] == {"class:Knight": "#336699"}
        assert "sword" in sprites["assets"]
        project.save()
        reopened = Project(project.directory)
        assert reopened.content["sprites"] == sprites
    finally:
        if maker is not None:
            maker.window.after_cancel(maker.timer)
            maker.window.destroy()
        root.destroy()


def test_generated_sprite_preview_does_not_mutate_catalog_before_acceptance(tmp_path):
    import tkinter as tk

    from jeuxRPG.multiplayer.sprite_maker import SpriteMaker

    root = tk.Tk()
    root.withdraw()
    project = Project(tmp_path / "generated-preview")
    project.content["sprites"] = data()
    original_catalog = json.loads(json.dumps(project.content["sprites"]))
    maker = None
    preview = None
    try:
        maker = SpriteMaker(root, project, lambda before: None, visible=False)
        preview = maker.show_generated_preview(original("Preview only"))
        assert project.content["sprites"] == original_catalog
    finally:
        if preview is not None and preview.winfo_exists():
            preview.destroy()
        if maker is not None:
            maker.window.after_cancel(maker.timer)
            maker.window.destroy()
        root.destroy()


def test_generation_replacement_keeps_target_selected_at_start(tmp_path, monkeypatch):
    import io
    import queue
    import threading
    import tkinter as tk
    from types import SimpleNamespace

    from PIL import Image

    from jeuxRPG.multiplayer.controller_project import Project
    from jeuxRPG.multiplayer.sprite_generation import OpenAICompatibleImageProvider
    from jeuxRPG.multiplayer.sprite_maker import SpriteMaker

    buffer = io.BytesIO()
    image = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    image.putpixel((8, 8), (255, 0, 0, 255))
    image.save(buffer, format="PNG")
    monkeypatch.setattr(
        OpenAICompatibleImageProvider,
        "generate",
        lambda self, options, reference_image=None, cancel_event=None: (
            buffer.getvalue()
        ),
    )

    class ImmediateThread:
        def __init__(self, target, daemon=None):
            self.target = target

        def start(self):
            self.target()

    monkeypatch.setattr(threading, "Thread", ImmediateThread)
    root = tk.Tk()
    root.withdraw()
    maker = SpriteMaker(
        root,
        Project(tmp_path / "generation-target"),
        lambda before: None,
        visible=False,
    )
    maker.active_id = "hero"
    captured = []
    maker.show_generated_preview = lambda sprite, target_id=None: captured.append(
        target_id
    )

    class Dialog:
        alive = True

        def winfo_exists(self):
            return self.alive

        def destroy(self):
            self.alive = False

        def after(self, delay, callback):
            maker.active_id = "other"
            callback()

    fields = {
        "asset_type": SimpleNamespace(get=lambda: "character"),
        "style": SimpleNamespace(get=lambda: "pixel_art"),
        "width": SimpleNamespace(get=lambda: "32"),
        "height": SimpleNamespace(get=lambda: "32"),
        "columns": SimpleNamespace(get=lambda: "1"),
        "rows": SimpleNamespace(get=lambda: "1"),
        "frame_count": SimpleNamespace(get=lambda: "1"),
        "frame_ms": SimpleNamespace(get=lambda: "180"),
        "transparent": SimpleNamespace(get=lambda: True),
    }
    try:
        maker.start_ai_generation(
            Dialog(),
            SimpleNamespace(get=lambda *args: "A test hero"),
            fields,
            SimpleNamespace(get=lambda: True),
            {"path": None},
            threading.Event(),
            queue.Queue(),
            SimpleNamespace(set=lambda value: None),
            SimpleNamespace(configure=lambda **kwargs: None),
        )
        assert captured == ["hero"]
    finally:
        maker.window.after_cancel(maker.timer)
        maker.window.destroy()
        root.destroy()


def test_png_import_handles_partial_metadata_invalid_metadata_and_corrupt_files(
    tmp_path,
):
    import tkinter as tk

    from PIL import Image, PngImagePlugin

    from jeuxRPG.multiplayer.controller_project import Project
    from jeuxRPG.multiplayer.sprite_catalog import blank
    from jeuxRPG.multiplayer.sprite_maker import SpriteMaker

    root = tk.Tk()
    root.withdraw()
    maker = SpriteMaker(
        root,
        Project(tmp_path / "png-import-cases"),
        lambda before: None,
        visible=False,
    )
    try:
        partial_path = tmp_path / "partial.png"
        image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        image.putpixel((4, 4), (255, 0, 0, 255))
        info = PngImagePlugin.PngInfo()
        info.add_text("rpg_sprite_asset_type", "character")
        image.save(partial_path, format="PNG", pnginfo=info)
        maker.import_png(str(partial_path))
        assert "metadata" not in maker.document.sprite
        assert len(maker.document.sprite["frames"]) == 1

        maker.load(None)
        invalid_path = tmp_path / "invalid-metadata.png"
        invalid_info = PngImagePlugin.PngInfo()
        invalid_info.add_text("rpg_sprite_asset_type", "character")
        invalid_info.add_text("rpg_sprite_style", "pixel_art")
        invalid_info.add_text("rpg_sprite_prompt", "A test sprite")
        invalid_info.add_text("rpg_sprite_generator", "ai")
        invalid_info.add_text("rpg_sprite_frame_count", "0")
        invalid_info.add_text("rpg_sprite_frame_ms", "180")
        image.save(invalid_path, format="PNG", pnginfo=invalid_info)
        maker.import_png(str(invalid_path))
        assert maker.document.sprite == blank()

        maker.load(None)
        corrupt_path = tmp_path / "corrupt.png"
        corrupt_path.write_bytes(b"not a PNG")
        maker.import_png(str(corrupt_path))
        assert maker.document.sprite == blank()
    finally:
        maker.window.after_cancel(maker.timer)
        maker.window.destroy()
        root.destroy()


def test_png_roundtrip_preserves_animation_without_descriptive_metadata(
    tmp_path, monkeypatch
):
    import tkinter as tk
    from tkinter import messagebox

    from PIL import Image

    from jeuxRPG.multiplayer.controller_project import Project
    from jeuxRPG.multiplayer.sprite_catalog import blank
    from jeuxRPG.multiplayer.sprite_maker import SpriteMaker

    root = tk.Tk()
    root.withdraw()
    maker = SpriteMaker(
        root,
        Project(tmp_path / "metadata-free-animation"),
        lambda before: None,
        visible=False,
    )
    confirmations = []

    def confirm_discard(title, message, parent):
        confirmations.append((title, message, parent))
        return True

    monkeypatch.setattr(messagebox, "askyesno", confirm_discard)
    try:
        sprite = blank(size=16)
        sprite["frames"][0][0] = "1000000000000000"
        second_frame = list(sprite["frames"][0])
        second_frame[0] = "0200000000000000"
        sprite["frames"].append(second_frame)
        sprite["frame_ms"] = 320
        maker.load(None, sprite)

        path = tmp_path / "metadata-free-animation.png"
        maker.export_png(str(path))
        with Image.open(path) as exported:
            assert exported.size == (32, 16)
            assert exported.info["rpg_sprite_frame_count"] == "2"
            assert exported.info["rpg_sprite_frame_ms"] == "320"

        maker.import_png(str(path))
        assert len(confirmations) == 1
        assert confirmations[0][:2] == (
            "Dessin non appliqué",
            "Abandonner les modifications de ce dessin ?",
        )
        restored = maker.document.sprite
        assert len(restored["frames"]) == 2
        assert restored["frame_ms"] == 320
        assert "metadata" not in restored
        assert any(pixel != "0" for row in restored["frames"][0] for pixel in row)
        assert any(pixel != "0" for row in restored["frames"][1] for pixel in row)
    finally:
        maker.window.after_cancel(maker.timer)
        maker.window.destroy()
        root.destroy()
