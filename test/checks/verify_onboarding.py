"""Export fresh public tutorial profiles for every Builder-playable class."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import argparse
import json
from pathlib import Path

from jeuxRPG.multiplayer import content, tutorial


def profiles():
    result = []
    for model in content.DATA["templates"]["classes"]:
        if not model.get("playable"):
            continue
        player = {"id": "guide-test", "name": "Découverte", "class_name": model["id"]}
        party = tutorial.new_party([player])
        adventure = tutorial.view(party, player["id"], 0)
        actor = adventure["players"][0]
        assert actor["class_name"] == model["id"]
        for skill in actor["skills"]:
            assert {"name", "type", "cost", "energy", "range"} <= skill.keys()
        result.append({"class": model["id"], "adventure": adventure})
    assert result, "No playable classes in Builder catalogue"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = profiles()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Tutorial profiles: " + ", ".join(row["class"] for row in data))


if __name__ == "__main__":
    main()
