"""Read-only inventory of physical exits, directed coach lines and atlas links."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import argparse
import json
from collections import deque
from pathlib import Path

from jeuxRPG.multiplayer.map_building import zone_of
from jeuxRPG.multiplayer.map_playability import issues
from jeuxRPG.multiplayer.world_topology import compile_world

ROOT = Path(__file__).resolve().parents[2]


def reachable(graph, start):
    seen, pending = {start}, deque([start])
    while pending:
        for target in graph.get(pending.popleft(), []):
            if target not in seen:
                seen.add(target)
                pending.append(target)
    return seen


def audit(directory):
    maps = json.loads((directory / "world.json").read_text(encoding="utf-8"))
    gameplay = json.loads((directory / "content.json").read_text(encoding="utf-8"))[
        "content"
    ]["gameplay"]
    graph = {
        key: [gate["destination"] for gate in data.get("exits", [])]
        for key, data in maps.items()
    }
    start = gameplay["rules"]["start"]["map"]
    reached = reachable(graph, start)
    rows = []
    for source, definition in maps.items():
        gates = []
        for index, gate in enumerate(definition.get("exits", [])):
            target = gate["destination"]
            gates.append(
                {
                    "id": f"{source}:{index}",
                    "name": gate.get("name", target),
                    "destination": target,
                    "position": gate["position"],
                    "arrival": gate["entry"],
                    "changes_zone": zone_of(maps, source) != zone_of(maps, target),
                    "direct_return": source in graph.get(target, []),
                }
            )
        rows.append(
            {
                "id": source,
                "name": definition["name"],
                "zone": zone_of(maps, source),
                "reachable_from_start": source in reached,
                "return_to_start": start in reachable(graph, source),
                "exits": gates,
            }
        )
    places, _, routes, _, _, entries, _ = compile_world(maps)
    return {
        "start": start,
        "counts": {
            "maps": len(maps),
            "zones": len(places),
            "physical_exits": sum(len(row["exits"]) for row in rows),
            "authored_travel_routes": len(routes),
            "coach_stations": len(gameplay["coach_stations"]),
            "directed_coach_lines": len(gameplay["coach_routes"]),
        },
        "unreachable_maps": sorted(set(maps) - reached),
        "maps_without_return_to_start": [
            row["id"] for row in rows if not row["return_to_start"]
        ],
        "playability_issues": issues(maps),
        "maps": rows,
        "zone_entries": entries,
        "authored_travel_routes": routes,
        "coach_stations": gameplay["coach_stations"],
        "coach_lines": gameplay["coach_routes"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(ROOT / "projects/authored")
    report["export_matches"] = report == audit(ROOT / "jeuxRPG/maps")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k
                not in (
                    "maps",
                    "zone_entries",
                    "authored_travel_routes",
                    "coach_stations",
                    "coach_lines",
                )
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if report["playability_issues"] or not report["export_matches"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
