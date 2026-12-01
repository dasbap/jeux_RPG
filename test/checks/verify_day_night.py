"""Verify delivered daylight, public visibility and forged target rejection."""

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
os.environ.pop("RPG_CONTENT_FILE", None)

from jeuxRPG.multiplayer import (  # noqa: E402
    fields,
    progression,
    tactics,
    tutorial,
    world,
)
from jeuxRPG.multiplayer.service import GameError  # noqa: E402


def verify():
    party = tutorial.new_party(
        [{"id": "p", "name": "Veilleur", "class_name": "Archer"}]
    )
    party.update(
        field_mode=True,
        step="complete",
        visited=sorted(set(fields.MAPS) | set(world.PLACES)),
    )
    fields.enter(party, "brume_delta", [18, 24], 0)
    party["mobs"] = party["mobs"][:1]
    enemy = party["mobs"][0]
    enemy["position"] = [26, 24]
    target = enemy["combat_id"]
    assert tactics.sight(fields.MAPS["brume_delta"], [18, 24], [26, 24])
    midnight = 600 * progression.RATIO
    snapshots = {
        name: tutorial.view(party, "p", real * progression.RATIO)
        for name, real in (("day", 0), ("dusk", 350), ("night", 600), ("dawn", 900))
    }
    assert snapshots["day"]["mobs"] and not snapshots["night"]["mobs"]
    assert snapshots["day"]["battle"]["environment"]["vision_radius"] == 12
    assert snapshots["night"]["battle"]["environment"]["vision_radius"] == 5
    probe = deepcopy(party)
    before = deepcopy(probe["characters"]["p"]["energies"])
    try:
        tutorial.execute(
            probe, "p", "strike", {"target": target}, midnight, GameError, lambda: 0.5
        )
    except GameError as error:
        assert error.code == "out_of_range"
    else:
        raise AssertionError("A hidden target must be refused by the engine")
    assert probe["characters"]["p"]["energies"] == before
    enemy["position"] = [22, 24]
    snapshots["near"] = tutorial.view(party, "p", midnight)
    assert snapshots["near"]["mobs"]
    tutorial.execute(
        deepcopy(party),
        "p",
        "strike",
        {"target": target},
        midnight,
        GameError,
        lambda: 0.5,
    )
    fields.enter(party, "ravin_brume_grotte", [2, 18], midnight)
    snapshots["cave"] = tutorial.view(party, "p", midnight)
    assert snapshots["cave"]["battle"]["environment"]["vision_radius"] == 6
    print(
        "Day/night: 12/5-cell vision, hidden-target refusal, nearby attack and cave visibility verified."
    )
    return snapshots


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = verify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
