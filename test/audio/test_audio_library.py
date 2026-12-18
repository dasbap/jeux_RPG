import json
import wave

import pytest

from jeuxRPG.multiplayer.controller_audio import (
    audio_identifier,
    build_audio_layer,
    load_audio_catalog,
    resolve_audio_path,
    validate_wav,
)


def make_wav(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(22050)
        stream.writeframes(b"\x00\x00" * 2205)
    return path


def test_audio_identifier_normalizes_file_names():
    assert audio_identifier("Arrow-Hit 1.wav") == "arrow_hit_1"
    assert audio_identifier("  !!! ") == "audio"


def test_validate_wav_returns_audio_properties(tmp_path):
    path = make_wav(tmp_path / "sound.wav")
    info = validate_wav(path)
    assert info["channels"] == 1
    assert info["sample_rate"] == 22050
    assert info["duration"] == pytest.approx(0.1)


def test_validate_wav_rejects_non_wav_files(tmp_path):
    path = tmp_path / "sound.mp3"
    path.write_bytes(b"not audio")
    with pytest.raises(ValueError, match="WAV"):
        validate_wav(path)


def test_resolve_audio_path_rejects_paths_outside_library(tmp_path):
    with pytest.raises(ValueError, match="sort du dossier"):
        resolve_audio_path(tmp_path, "../outside.wav")


def test_load_audio_catalog_checks_schema_and_paths(tmp_path):
    make_wav(tmp_path / "recordings" / "sound.wav")
    (tmp_path / "catalog.json").write_text(
        json.dumps({"assets": {"sound": {"file": "recordings/sound.wav"}}}),
        encoding="utf-8",
    )
    (tmp_path / "sources.json").write_text("{}", encoding="utf-8")
    (tmp_path / "recipes.json").write_text("{}", encoding="utf-8")
    catalog, sources, recipes = load_audio_catalog(tmp_path)
    assert "sound" in catalog["assets"]
    assert sources == {}
    assert recipes == {}


def test_load_audio_catalog_rejects_path_traversal(tmp_path):
    (tmp_path / "catalog.json").write_text(
        json.dumps({"assets": {"bad": {"file": "../outside.wav"}}}),
        encoding="utf-8",
    )
    (tmp_path / "sources.json").write_text("{}", encoding="utf-8")
    (tmp_path / "recipes.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="sort du dossier"):
        load_audio_catalog(tmp_path)


def test_build_audio_layer_validates_and_preserves_parameters():
    assert build_audio_layer("arrow_hit", "0.5", "1.25", "0.2") == {
        "source": "arrow_hit",
        "gain": 0.5,
        "speed": 1.25,
        "offset": 0.2,
    }


@pytest.mark.parametrize(
    ("gain", "speed", "offset"),
    [
        ("2.1", "1", "0"),
        ("1", "0.1", "0"),
        ("1", "1", "10.1"),
    ],
)
def test_build_audio_layer_rejects_out_of_range_parameters(gain, speed, offset):
    with pytest.raises(ValueError):
        build_audio_layer("sound", gain, speed, offset)
