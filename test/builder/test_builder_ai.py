from types import SimpleNamespace

import pytest

from jeuxRPG.multiplayer.builder_ai import (
    DEFAULT_BASE_URL,
    SYSTEM_PROMPT,
    build_context,
    endpoint_url,
    make_payload,
)


class Value:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


def test_context_contains_only_allowlisted_map_metadata():
    editor = SimpleNamespace(
        selected=Value("rosee"),
        tool=Value("Sol"),
        maps={
            "rosee": {
                "name": "Rosée",
                "width": 30,
                "height": 20,
                "biome": "forest",
                "decorations": [{"kind": "tree"}],
                "spawners": [],
                "sites": [{"id": "guide"}],
                "exits": [{}, {}],
                "private_token": "must-not-leak",
            }
        },
    )

    context = build_context(editor)

    assert context["active_map"] == {
        "id": "rosee",
        "name": "Rosée",
        "width": 30,
        "height": 20,
        "biome": "forest",
        "decorations": 1,
        "spawners": 0,
        "npcs": 1,
        "exits": 2,
    }
    assert "private_token" not in str(context)
    assert context["execution_capabilities"] == []


def test_context_handles_missing_map():
    editor = SimpleNamespace(selected=Value("missing"), tool=Value("Déplacer"), maps={})

    context = build_context(editor)

    assert context["active_map"]["id"] == "missing"
    assert context["active_map"]["name"] is None


def test_endpoint_url_validates_provider_url():
    assert endpoint_url(DEFAULT_BASE_URL) == (
        "http://127.0.0.1:11434/v1/chat/completions"
    )
    assert endpoint_url("https://example.test/v1/") == (
        "https://example.test/v1/chat/completions"
    )
    with pytest.raises(ValueError):
        endpoint_url("file:///tmp/provider")
    with pytest.raises(ValueError):
        endpoint_url("https://user:secret@example.test/v1")


def test_payload_uses_system_prompt_and_non_streaming_mode():
    payload = make_payload([{"role": "user", "content": "Bonjour"}], "local-model")

    assert payload["model"] == "local-model"
    assert payload["stream"] is False
    assert payload["messages"][0] == {
        "role": "system",
        "content": SYSTEM_PROMPT,
    }
    assert payload["messages"][1]["content"] == "Bonjour"
