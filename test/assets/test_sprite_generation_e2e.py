import io
import queue
import threading
import tkinter as tk
from types import SimpleNamespace

from PIL import Image

from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.sprite_catalog import blank, original
from jeuxRPG.multiplayer.sprite_generation import OpenAICompatibleImageProvider
from jeuxRPG.multiplayer.sprite_maker import SpriteMaker


def _walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from _walk(child)


def test_generated_sprite_full_builder_roundtrip(tmp_path, monkeypatch):
    root = tk.Tk()
    root.withdraw()
    project = Project(tmp_path / "sprite-generation-e2e")
    body = original("Existing hero")
    weapon = blank("Existing sword")
    weapon["layer"] = "weapon"
    project.content["sprites"] = {
        "assets": {"hero": body, "sword": weapon},
        "bindings": {"class:Knight": "hero"},
        "equipment": {"class:Knight": "sword"},
        "colors": {"class:Knight": "#336699"},
    }
    sheet = Image.new("RGBA", (32, 16), (0, 0, 0, 0))
    for position, color in enumerate(
        (
            (255, 0, 0, 255),
            (0, 255, 0, 255),
            (0, 0, 255, 255),
            (255, 255, 0, 255),
            (255, 0, 255, 255),
        )
    ):
        sheet.putpixel((position + 2, 3), color)
        sheet.putpixel((position + 18, 3), color)
    buffer = io.BytesIO()
    sheet.save(buffer, format="PNG")
    generated_png = buffer.getvalue()

    class ImmediateThread:
        def __init__(self, target, daemon=None):
            self.target = target

        def start(self):
            self.target()

    class Dialog:
        alive = True

        def winfo_exists(self):
            return self.alive

        def destroy(self):
            self.alive = False

        def after(self, delay, callback):
            maker.active_id = "different-selection"
            callback()

    monkeypatch.setattr(threading, "Thread", ImmediateThread)
    monkeypatch.setattr(
        OpenAICompatibleImageProvider,
        "generate",
        lambda self, options, reference_image=None, cancel_event=None: generated_png,
    )
    from tkinter import messagebox

    monkeypatch.setattr(messagebox, "askyesno", lambda *args, **kwargs: True)
    maker = None
    try:
        maker = SpriteMaker(
            root, project, lambda before: project.validate(), visible=False
        )
        fields = {
            "asset_type": SimpleNamespace(get=lambda: "character"),
            "style": SimpleNamespace(get=lambda: "pixel_art"),
            "width": SimpleNamespace(get=lambda: "16"),
            "height": SimpleNamespace(get=lambda: "16"),
            "columns": SimpleNamespace(get=lambda: "2"),
            "rows": SimpleNamespace(get=lambda: "1"),
            "frame_count": SimpleNamespace(get=lambda: "2"),
            "frame_ms": SimpleNamespace(get=lambda: "240"),
            "transparent": SimpleNamespace(get=lambda: True),
        }
        maker.start_ai_generation(
            Dialog(),
            SimpleNamespace(get=lambda *args: "A two-frame hero"),
            fields,
            SimpleNamespace(get=lambda: True),
            {"path": None},
            threading.Event(),
            queue.Queue(),
            SimpleNamespace(set=lambda value: None),
            SimpleNamespace(configure=lambda **kwargs: None),
        )
        preview = next(
            widget
            for widget in maker.window.winfo_children()
            if isinstance(widget, tk.Toplevel)
            and widget.title() == "Aperçu du sprite généré"
        )
        assert any(
            widget.winfo_class() == "TLabel"
            and widget.cget("textvariable")
            and root.getvar(widget.cget("textvariable")) == "Image 1/2"
            for widget in _walk(preview)
            if widget.winfo_class() == "TLabel"
        )
        accept = next(
            widget
            for widget in _walk(preview)
            if widget.winfo_class() == "TButton"
            and widget.cget("text") == "Valider et insérer au catalogue"
        )
        accept.invoke()
        assert not preview.winfo_exists()

        sprites = project.content["sprites"]
        assert sprites["assets"]["hero"]["metadata"]["prompt"] == "A two-frame hero"
        assert len(sprites["assets"]["hero"]["frames"]) == 2
        assert sprites["bindings"] == {"class:Knight": "hero"}
        assert sprites["equipment"] == {"class:Knight": "sword"}
        assert sprites["colors"] == {"class:Knight": "#336699"}

        export_path = tmp_path / "generated-roundtrip.png"
        maker.export_png(str(export_path))
        maker.import_png(str(export_path))
        assert len(maker.document.sprite["frames"]) == 2
        assert maker.document.sprite["frame_ms"] == 240
        assert maker.document.sprite["metadata"]["prompt"] == "A two-frame hero"

        project.save()
        reopened = Project(project.directory)
        assert reopened.content["sprites"] == sprites
    finally:
        if maker is not None:
            maker.window.after_cancel(maker.timer)
            maker.window.destroy()
        root.destroy()


def test_rejecting_generated_sprite_keeps_catalog_unchanged(tmp_path):
    root = tk.Tk()
    root.withdraw()
    project = Project(tmp_path / "sprite-generation-rejection")
    project.content["sprites"] = {
        "assets": {"hero": original()},
        "bindings": {"class:Knight": "hero"},
    }
    maker = None
    preview = None
    try:
        maker = SpriteMaker(root, project, lambda before: None, visible=False)
        before = {
            "assets": {"hero": original()},
            "bindings": {"class:Knight": "hero"},
        }
        preview = maker.show_generated_preview(original("Rejected sprite"))
        reject = next(
            widget
            for widget in _walk(preview)
            if widget.winfo_class() == "TButton" and widget.cget("text") == "Rejeter"
        )
        reject.invoke()
        assert not preview.winfo_exists()
        assert project.content["sprites"] == before
        assert maker.status.get() == (
            "Résultat IA rejeté ; le catalogue n'a pas été modifié."
        )
    finally:
        if preview is not None and preview.winfo_exists():
            preview.destroy()
        if maker is not None:
            maker.window.after_cancel(maker.timer)
            maker.window.destroy()
        root.destroy()


def test_invalid_png_descriptive_metadata_preserves_selected_sprite(tmp_path):
    import tkinter as tk

    from PIL import Image, PngImagePlugin

    root = tk.Tk()
    root.withdraw()
    project = Project(tmp_path / "invalid-sprite-metadata")
    project.content["sprites"] = {
        "assets": {"hero": original()},
        "bindings": {"class:Knight": "hero"},
    }
    maker = None
    try:
        maker = SpriteMaker(root, project, lambda before: None, visible=False)
        before = maker.document.sprite.copy()
        path = tmp_path / "invalid-descriptive-metadata.png"
        image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        image.putpixel((3, 4), (255, 0, 0, 255))
        info = PngImagePlugin.PngInfo()
        info.add_text("rpg_sprite_asset_type", "unknown")
        info.add_text("rpg_sprite_style", "pixel_art")
        info.add_text("rpg_sprite_prompt", "A test sprite")
        info.add_text("rpg_sprite_generator", "ai")
        info.add_text("rpg_sprite_frame_count", "1")
        info.add_text("rpg_sprite_frame_ms", "180")
        image.save(path, format="PNG", pnginfo=info)

        maker.import_png(str(path))

        assert maker.active_id == "hero"
        assert maker.identifier.get() == "hero"
        assert maker.document.sprite == before
        assert maker.project.content["sprites"]["bindings"] == {
            "class:Knight": "hero"
        }
    finally:
        if maker is not None:
            maker.window.after_cancel(maker.timer)
            maker.window.destroy()
        root.destroy()
