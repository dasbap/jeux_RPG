import struct

import pytest

from jeuxRPG.multiplayer.trellis_builder import save_glb

JSON_CHUNK = b'{"asset":{"version":"2.0"}}'
JSON_CHUNK += b" " * ((-len(JSON_CHUNK)) % 4)
VALID_GLB = (
    b"glTF"
    + struct.pack("<II", 2, 20 + len(JSON_CHUNK))
    + struct.pack("<I4s", len(JSON_CHUNK), b"JSON")
    + JSON_CHUNK
)


def test_save_glb_writes_only_the_explicit_destination(tmp_path):
    destination = tmp_path / "chosen-model.glb"

    saved = save_glb(destination, VALID_GLB)

    assert saved == destination
    assert destination.read_bytes() == b"glTF" + b"\x00" * 8
    assert list(tmp_path.iterdir()) == [destination]


def test_save_glb_rejects_invalid_result_without_touching_existing_file(tmp_path):
    destination = tmp_path / "existing.glb"
    destination.write_bytes(b"existing-resource")

    with pytest.raises(ValueError, match="GLB"):
        save_glb(destination, b"invalid")

    assert destination.read_bytes() == b"existing-resource"
    assert list(tmp_path.iterdir()) == [destination]


def test_save_glb_rejects_non_glb_destination(tmp_path):
    with pytest.raises(ValueError, match="extension"):
        save_glb(tmp_path / "model.obj", b"glTF" + b"\x00" * 8)


def test_save_glb_keeps_existing_resource_when_atomic_replace_fails(
    tmp_path, monkeypatch
):
    destination = tmp_path / "existing.glb"
    destination.write_bytes(b"existing-resource")

    def fail_replace(source, target):
        raise OSError("disk failure")

    monkeypatch.setattr("jeuxRPG.multiplayer.trellis_builder.os.replace", fail_replace)

    with pytest.raises(OSError, match="disk failure"):
        save_glb(destination, b"glTF" + b"\x00" * 8)

    assert destination.read_bytes() == b"existing-resource"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["existing.glb"]


@pytest.mark.usefixtures("gui_display")
def test_builder_exposes_trellis_tab_and_generation_states(tmp_path):
    import tkinter as tk

    from test_controller import project

    from jeuxRPG.multiplayer.controller import Controller

    selected = project(tmp_path)
    root = tk.Tk()
    root.withdraw()
    try:
        controller = Controller(root, selected)
        assert "trellis" in controller.page_ids
        assert (
            controller.workspace.notebook.tab(controller.page_ids["trellis"], "text")
            == "Génération TRELLIS.2"
        )
        tab = controller.trellis_builder
        assert tab.state_text.get() == "En attente"
        tab._set_state("Vérification", "Contrôle en cours", busy=True)
        assert tab.check_button.instate(["disabled"])
        tab._set_state("En attente", "Serveur prêt")
        tab._set_state("Traitement", "Génération en cours", 35, busy=True)
        assert tab.state_text.get() == "Traitement"
        assert tab.generate_button.instate(["disabled"])
        assert tab.check_button.instate(["disabled"])
        assert tab.progress_value.get() == 35
        tab._set_state("Résultat", "GLB reçu", 100)
        assert tab.state_text.get() == "Résultat"
        tab._set_state("Erreur", "Réponse invalide")
        assert tab.state_text.get() == "Erreur"
        tab._set_state("Annulation", "Interruption demandée", busy=True)
        assert tab.generate_button.instate(["disabled"])
        tab._set_state("Annulation", "Génération annulée", busy=False)
        assert tab.state_text.get() == "Annulation"
        assert tab.generate_button.instate(["!disabled"])
        tab.close()
    finally:
        root.destroy()
