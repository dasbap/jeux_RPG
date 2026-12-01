import json
from pathlib import Path
from types import SimpleNamespace

from scripts.author_directions import ADVICE, route, travel_text, updates

ROOT = Path(__file__).resolve().parents[2]
MAPS = json.loads((ROOT / "projects/authored/world.json").read_text(encoding="utf-8"))
CONTENT = json.loads(
    (ROOT / "projects/authored/content.json").read_text(encoding="utf-8")
)["content"]


def test_authored_advice_matches_current_exits_and_map_names():
    for npc, identifier, label, text in updates(SimpleNamespace(maps=MAPS)):
        topics = CONTENT["narrative"]["npcs"][npc]["topics"]
        saved = next((t for t in topics if t["id"] == identifier), None)
        assert saved is not None, (npc, identifier)
        assert saved["label"] == label
        assert saved["text"] == text
        assert not saved.get("requires") and not saved.get("requires_facts")


def test_mira_uses_the_south_gate_and_all_ten_intermediate_coast_maps():
    path = route(MAPS, "rosee", "brume")
    assert path[1] == "rosee_habitations"
    assert len([key for key in path if key.startswith("route_brume_")]) == 10
    text = travel_text(MAPS, "rosee", "brume")
    assert "sortie sud" in text
    assert "carte globale" not in text
    for key in path[1:]:
        assert MAPS[key]["name"] in text


def test_every_direction_has_a_physical_reversible_path():
    sites = {s["id"]: key for key, data in MAPS.items() for s in data.get("sites", [])}
    for npc, _, _, destination, _ in ADVICE:
        path = route(MAPS, sites[npc], destination)
        assert route(MAPS, destination, sites[npc])
        for source, target in zip(path, path[1:], strict=False):
            assert any(g["destination"] == target for g in MAPS[source]["exits"])


def test_names_and_first_gate_are_generated_after_map_edits():
    maps = {
        "a": {
            "name": "Place",
            "width": 10,
            "height": 10,
            "exits": [
                {"position": [9, 4], "destination": "b", "name": "Porte des quais"}
            ],
        },
        "b": {"name": "Nouveau port", "exits": []},
    }
    text = travel_text(maps, "a", "b")
    assert "sortie est" in text and "Porte des quais" in text
