from types import SimpleNamespace

import pytest

from jeuxRPG.multiplayer.builder_ai import (
    DEFAULT_BASE_URL,
    SYSTEM_PROMPT,
    build_context,
    endpoint_url,
    make_payload,
)
from jeuxRPG.multiplayer.builder_ai_tools import (
    TOOL_DEFINITIONS,
    execute_tool,
    snapshot_editor,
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


def test_payload_advertises_only_registered_read_tools():
    payload = make_payload([], "local-model", TOOL_DEFINITIONS)

    names = [tool["function"]["name"] for tool in payload["tools"]]
    assert names == ["list_maps", "get_map_overview", "list_map_objects"]
    assert payload["tool_choice"] == "auto"


def test_read_tools_list_maps_and_overview_without_exposing_private_fields():
    snapshot = {
        "maps": {
            "rosee": {
                "name": "Rosée",
                "width": 30,
                "height": 20,
                "biome": "forest",
                "decorations": [{"kind": "tree"}],
                "spawners": [],
                "sites": [{"id": "guide"}],
                "exits": [],
                "private_token": "must-not-leak",
            }
        }
    }

    listed = execute_tool("list_maps", {}, snapshot)
    detail = execute_tool("get_map_overview", {"map_id": "rosee"}, snapshot)

    assert listed["maps"][0]["id"] == "rosee"
    assert detail["decorations"] == 1
    assert "private_token" not in str(listed)
    assert "private_token" not in str(detail)


def test_read_tool_lists_only_allowlisted_object_fields_and_is_bounded():
    snapshot = {
        "maps": {
            "rosee": {
                "decorations": [
                    {"kind": "tree", "position": [2, 3], "private": "secret"},
                    {"kind": "rock", "position": [4, 5]},
                ]
            }
        }
    }

    result = execute_tool(
        "list_map_objects",
        {"map_id": "rosee", "kind": "decorations", "limit": 1},
        snapshot,
    )

    assert result["items"] == [{"kind": "tree", "position": [2, 3]}]
    assert result["total"] == 2
    assert result["truncated"] is True


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("delete_map", {"map_id": "rosee"}),
        ("list_map_objects", {"map_id": "rosee", "kind": "private"}),
        ("list_map_objects", {"map_id": "rosee", "kind": "decorations", "limit": 51}),
        ("get_map_overview", {"map_id": "../outside"}),
        ("list_maps", {"path": "/etc/passwd"}),
    ],
)
def test_read_tool_registry_rejects_unknown_or_invalid_requests(name, arguments):
    with pytest.raises(ValueError):
        execute_tool(name, arguments, {"maps": {"rosee": {}}})


def test_tool_snapshot_is_isolated_from_later_editor_changes():
    editor = SimpleNamespace(
        maps={"rosee": {"name": "Initial"}},
        selected=Value("rosee"),
        tool=Value("Déplacer"),
    )

    snapshot = snapshot_editor(editor)
    editor.maps["rosee"]["name"] = "Changed"

    assert snapshot["maps"]["rosee"]["name"] == "Initial"
