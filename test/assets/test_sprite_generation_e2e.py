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
