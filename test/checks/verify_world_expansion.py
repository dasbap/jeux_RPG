"""Exercise every new region exit in the real engine and emit public UI views."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import argparse
import json
from pathlib import Path

from verify_brume_coast import party

from jeuxRPG.multiplayer import fields, tactics, tutorial
from scripts.world_expansion_catalog import REGIONS


def verify():
    snapshots = {}
    transitions = 0
    for region in REGIONS:
        for gate in fields.MAPS[region["anchor"]]["exits"]:
            if gate["destination"] in region["maps"]:
                value = party()
                fields.enter(value, region["anchor"], gate["position"], 100)
                fields.transition(value, gate, "p0", 101)
                assert value["field_map"] == gate["destination"]
                assert tactics.walkable(fields.MAPS[gate["destination"]], gate["entry"])
                transitions += 1
        for key in region["maps"]:
            data = fields.MAPS[key]
            for gate in data["exits"]:
                value = party()
                fields.enter(value, key, [data["width"] // 2, data["height"] // 2], 100)
                fields.transition(value, gate, "p0", 101)
                assert value["field_map"] == gate["destination"]
                position = value["battle"]["players"]["p0"]["position"]
                assert position == gate["entry"]
                assert tactics.walkable(fields.MAPS[gate["destination"]], position)
                transitions += 1
            value = party()
            safe = next(p for p in data["paths"] if tactics.walkable(data, p))
            fields.enter(value, key, safe, 100)
            value["battle"]["explored"] = [
                [x, y] for y in range(data["height"]) for x in range(data["width"])
            ]
            snapshots[key] = tutorial.view(value, "p0", 100)
    print(
        f"World expansion: {len(REGIONS)} regions, {len(snapshots)} maps, {transitions} real transitions verified."
    )
    return snapshots


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(verify(), ensure_ascii=False), encoding="utf-8")
