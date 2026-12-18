import base64
import io
import json
from threading import Event

import pytest

from jeuxRPG.multiplayer.sprite_generation import (
    ImageGenerationConfig,
    OpenAICompatibleImageProvider,
    SpriteGenerationCancelled,
    SpriteGenerationRequest,
    png_to_sprite,
)


def options(**changes):
    values = {"prompt": "A forest ranger with a green cloak"}
    values.update(changes)
    return SpriteGenerationRequest(**values)


@pytest.mark.parametrize(
    "change",
    [
        {"prompt": ""},
        {"asset_type": "unknown"},
        {"style": "3d"},
        {"width": 64},
        {"columns": 0},
        {"rows": 9},
        {"frame_count": 9},
        {"frame_count": 2, "columns": 1, "rows": 1},
        {"frame_ms": 20},
    ],
)
def test_generation_request_rejects_invalid_options(change):
    with pytest.raises(ValueError):
        options(**change).validate()


def test_provider_requires_an_explicit_secret():
    provider = OpenAICompatibleImageProvider(
        ImageGenerationConfig(
            "https://example.test/v1/images/generations", "test-model"
        )
    )
    with pytest.raises(RuntimeError, match="RPG_SPRITE_IMAGE_API_KEY"):
        provider.generate(options())


def test_provider_posts_explicit_generation_request(monkeypatch):
    from jeuxRPG.multiplayer import sprite_generation

    image_data = base64.b64encode(b"\x89PNG\r\n\x1a\nfixture").decode()
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"data": [{"b64_json": image_data}]}).encode()

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data)
        captured["authorization"] = request.get_header("Authorization")
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr(sprite_generation, "urlopen", fake_urlopen)
    provider = OpenAICompatibleImageProvider(
        ImageGenerationConfig(
            "https://example.test/images", "test-model", "test-secret", 15
        )
    )
    assert provider.generate(options()) == base64.b64decode(image_data)
    assert captured["authorization"] == "Bearer test-secret"
    assert captured["timeout"] == 15
    assert captured["body"]["n"] == 1
    assert captured["body"]["background"] == "transparent"


def test_provider_rejects_non_png_payload(monkeypatch):
    from jeuxRPG.multiplayer import sprite_generation

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(
                {"data": [{"b64_json": base64.b64encode(b"not png").decode()}]}
            ).encode()

    monkeypatch.setattr(
        sprite_generation, "urlopen", lambda *args, **kwargs: Response()
    )
    provider = OpenAICompatibleImageProvider(
        ImageGenerationConfig("https://example.test/images", "test-model", "secret")
    )
    with pytest.raises(RuntimeError, match="PNG"):
        provider.generate(options())


def test_sprite_sheet_is_sliced_in_reading_order_and_validated():
    Image = pytest.importorskip("PIL.Image")
    from jeuxRPG.multiplayer.sprite_catalog import validate

    sheet = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    sheet.paste((255, 0, 0, 255), (0, 0, 32, 32))
    sheet.paste((0, 255, 0, 255), (32, 0, 64, 32))
    buffer = io.BytesIO()
    sheet.save(buffer, format="PNG")
    sprite = png_to_sprite(
        buffer.getvalue(),
        options(columns=2, rows=1, frame_count=2, width=16, height=16),
    )
    validate({"assets": {"generated": sprite}, "bindings": {}})
    assert len(sprite["frames"]) == 2
    assert sprite["frames"][0] != sprite["frames"][1]
    assert sprite["width"] == 16
    assert sprite["height"] == 16
    assert sprite["metadata"] == {
        "asset_type": "character",
        "style": "pixel_art",
        "prompt": "A forest ranger with a green cloak",
        "generator": "ai",
    }


def test_sprite_sheet_rejects_misaligned_grid_and_empty_frame():
    Image = pytest.importorskip("PIL.Image")
    sheet = Image.new("RGBA", (63, 32), (255, 0, 0, 255))
    buffer = io.BytesIO()
    sheet.save(buffer, format="PNG")
    with pytest.raises(ValueError, match="grille"):
        png_to_sprite(buffer.getvalue(), options(columns=2, rows=1, frame_count=2))
    empty = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    empty.paste((255, 0, 0, 255), (0, 0, 32, 32))
    buffer = io.BytesIO()
    empty.save(buffer, format="PNG")
    with pytest.raises(ValueError, match="vide"):
        png_to_sprite(buffer.getvalue(), options(columns=2, rows=1, frame_count=2))


def test_provider_sends_reference_image_as_multipart_without_local_path(monkeypatch):
    from jeuxRPG.multiplayer import sprite_generation

    image_data = base64.b64encode(b"\x89PNG\r\n\x1a\nfixture").decode()
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"data": [{"b64_json": image_data}]}).encode()

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["content_type"] = request.get_header("Content-type")
        captured["body"] = request.data
        captured["authorization"] = request.get_header("Authorization")
        return Response()

    monkeypatch.setattr(sprite_generation, "urlopen", fake_urlopen)
    provider = OpenAICompatibleImageProvider(
        ImageGenerationConfig(
            "https://example.test/v1/images/generations",
            "test-model",
            "test-secret",
            15,
        )
    )
    result = provider.generate(options(), reference_image=b"\x89PNG\r\n\x1a\nreference")
    assert result.startswith(b"\x89PNG")
    assert captured["url"] == "https://example.test/v1/images/edits"
    assert captured["content_type"].startswith("multipart/form-data; boundary=")
    assert b'name="image"; filename="reference.png"' in captured["body"]
    assert b"\x89PNG\r\n\x1a\nreference" in captured["body"]
    assert b"reference.png" in captured["body"]
    assert captured["authorization"] == "Bearer test-secret"


def test_provider_rejects_invalid_reference_image_before_network():
    provider = OpenAICompatibleImageProvider(
        ImageGenerationConfig("https://example.test/images", "test-model", "secret")
    )
    with pytest.raises(ValueError, match="PNG"):
        provider.generate(options(), reference_image=b"not an image")


def test_provider_discards_result_when_cancelled_during_request(monkeypatch):
    from jeuxRPG.multiplayer import sprite_generation

    cancelled = Event()
    image_data = base64.b64encode(b"\x89PNG\r\n\x1a\nfixture").decode()

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"data": [{"b64_json": image_data}]}).encode()

    def fake_urlopen(request, timeout):
        cancelled.set()
        return Response()

    monkeypatch.setattr(sprite_generation, "urlopen", fake_urlopen)
    provider = OpenAICompatibleImageProvider(
        ImageGenerationConfig("https://example.test/images", "test-model", "secret")
    )
    with pytest.raises(SpriteGenerationCancelled, match="annulée"):
        provider.generate(options(), cancel_event=cancelled)


def test_provider_does_not_start_a_cancelled_request(monkeypatch):
    from jeuxRPG.multiplayer import sprite_generation

    cancelled = Event()
    cancelled.set()
    monkeypatch.setattr(
        sprite_generation,
        "urlopen",
        lambda *args, **kwargs: pytest.fail("Aucune requête ne doit être envoyée"),
    )
    provider = OpenAICompatibleImageProvider(
        ImageGenerationConfig("https://example.test/images", "test-model", "secret")
    )
    with pytest.raises(SpriteGenerationCancelled, match="annulée"):
        provider.generate(options(), cancel_event=cancelled)


def test_sprite_sheet_rejects_frame_with_only_subthreshold_alpha():
    Image = pytest.importorskip("PIL.Image")
    sheet = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    sheet.paste((255, 0, 0, 64), (0, 0, 32, 32))
    sheet.paste((0, 255, 0, 255), (32, 0, 64, 32))
    buffer = io.BytesIO()
    sheet.save(buffer, format="PNG")
    with pytest.raises(ValueError, match="vide"):
        png_to_sprite(
            buffer.getvalue(),
            options(columns=2, rows=1, frame_count=2),
        )
