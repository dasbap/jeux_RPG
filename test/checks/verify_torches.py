"""Exercise torch visibility against the current engine and export browser scenes."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import argparse
import json
import os
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ["RPG_MAPS_FILE"] = str(ROOT / "jeuxRPG/maps")

from jeuxRPG.multiplayer import (  # noqa: E402
    fields,
    lighting,
    progression,
    tactics,
    tutorial,
)


def verify():
    party = tutorial.new_party(
        [{"id": "p", "name": "Veilleur", "class_name": "Archer"}]
    )
    party.update(field_mode=True, step="complete", combat_step="complete")
    original = fields.MAPS["rosee"]
    preset = deepcopy(original)
    original_preset = tactics.PRESETS[preset["id"]]
    gate = deepcopy(preset["exits"][0])
    gate["position"] = [0, 9]
    preset.update(
        width=26,
        height=20,
        cover=[],
        blocked=[],
        water=[],
        bridges=[],
        sites=[],
        spawns=[[13, 9]],
        spawners=[
            {"position": [13, 9], "mob_id": "rat_des_champs", "count": 1, "level": 1}
        ],
        paths=[[x, 9] for x in range(26)],
        exits=[gate],
        decorations=[
            {"kind": "torch", "position": [12, 9]},
            {"kind": "torch", "position": [18, 9]},
        ],
    )
    fields.MAPS["rosee"] = preset
    tactics.PRESETS[preset["id"]] = preset
    fields.enter(party, "rosee", [5, 9], 0)
    enemy = party["mobs"][0]
    midnight = 600 * progression.RATIO
    states = lighting.states(party, preset)
    scenes = {
        "day": tutorial.view(party, "p", 0),
        "dark": tutorial.view(party, "p", midnight),
    }
    assert not scenes["dark"]["mobs"]
    states["12,9"].update(lit=True, by="guard", changed_at=midnight)
    scenes["lit"] = tutorial.view(party, "p", midnight)
    assert scenes["lit"]["mobs"] and [13, 9] in scenes["lit"]["battle"]["visible_cells"]
    assert tactics.allowed(party, "p", enemy["combat_id"], 20)
    enemy.update(
        mob_id="garde_gobelin",
        class_name="Goblin",
        name="Garde gobelin",
        position=[8, 9],
    )
    scenes["goblin"] = tutorial.view(party, "p", midnight)
    assert any(
        s.get("carrier") == enemy["combat_id"]
        for s in scenes["goblin"]["battle"]["light_sources"]
    )
    scenes["morning"] = tutorial.view(party, "p", 1200 * progression.RATIO)
    assert not scenes["morning"]["battle"]["light_sources"]
    assert not scenes["morning"]["battle"]["map"]["lit_torches"]
    preset["cover"] = [[7, y] for y in range(preset["height"])]
    preset["decorations"].append({"kind": "house", "position": [7, 9]})
    preset["terrain_version"] = str(preset.get("terrain_version", 0)) + ":obstacle"
    scenes["obstacle"] = tutorial.view(party, "p", 1800 * progression.RATIO)
    assert [7, 9] in scenes["obstacle"]["battle"]["visible_cells"]
    assert not scenes["obstacle"]["mobs"]
    fields.MAPS["rosee"] = original
    tactics.PRESETS[preset["id"]] = original_preset
    return scenes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / ".data/torches/fixtures.json"
    )
    args = parser.parse_args()
    scenes = verify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(scenes, ensure_ascii=False), encoding="utf-8")
    print(
        "Torch engine: dark targets hidden, illuminated targets visible, mobile lights and daytime extinction verified."
    )
