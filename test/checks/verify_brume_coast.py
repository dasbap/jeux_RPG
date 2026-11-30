"""Exercise the delivered coastal maps in the real engine and export UI fixtures."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import argparse
import json
from pathlib import Path

from jeuxRPG.multiplayer import fields, tactics, tutorial, world
from scripts.author_brume_coast import MAIN, SIDE


def party():
    value = tutorial.new_party(
        [{"id": "p0", "name": "Voyageur", "class_name": "Knight"}]
    )
    value.update(
        field_mode=True,
        step="travel",
        visited=sorted(set(fields.MAPS) | set(world.PLACES)),
    )
    return value


def verify():
    player = "p0"
    value = party()
    fields.enter(value, "rosee_habitations", [24, 28], 100)
    for index, target in enumerate((*MAIN, "brume")):
        gate = next(
            g
            for g in fields.MAPS[value["field_map"]]["exits"]
            if g["destination"] == target
        )
        fields.transition(value, gate, player, 101 + index)
        assert value["field_map"] == target
        assert value["battle"]["players"][player]["position"] != gate["position"]
    assert value["step"] == "complete"
    # An old Brume save may stand on land that has become harbour water.
    value["inventory"][player]["peau"] = 7
    old_gold = value["gold"][player]
    wet = next(
        p
        for p in fields.MAPS["brume"]["water"]
        if not tactics.walkable(fields.MAPS["brume"], p)
    )
    value["battle"]["players"][player]["position"] = wet[:]
    value["battle"]["terrain_version"] = 0
    fields.migrate_terrain(value, 120)
    assert tactics.walkable(
        fields.MAPS["brume"], value["battle"]["players"][player]["position"]
    )
    assert value["inventory"][player]["peau"] == 7 and value["gold"][player] == old_gold
    for key in (*MAIN, *SIDE, "brume"):
        for gate in fields.MAPS[key]["exits"]:
            probe = party()
            entry = [fields.MAPS[key]["width"] // 2, fields.MAPS[key]["height"] // 2]
            fields.enter(probe, key, entry, 100)
            fields.transition(probe, gate, player, 101)
            assert probe["field_map"] == gate["destination"]
            assert probe["battle"]["players"][player]["position"] == gate["entry"]
    snapshots = {}
    for key in (*MAIN, *SIDE, "brume"):
        value = party()
        data = fields.MAPS[key]
        fields.enter(value, key, [data["width"] // 2, data["height"] // 2], 100)
        value["battle"]["explored"] = [
            [x, y] for y in range(data["height"]) for x in range(data["width"])
        ]
        snapshots[key] = tutorial.view(value, player, 100)
    return snapshots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    snapshots = verify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(snapshots, ensure_ascii=False), encoding="utf-8")
    print(
        f"Real engine: ten-map road, all coastal/ravine exits, {len(snapshots)} public map fixtures."
    )


if __name__ == "__main__":
    main()
