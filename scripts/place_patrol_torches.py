"""Place reachable street torches along existing guard and goblin patrol routes."""

from pathlib import Path

from jeuxRPG.multiplayer import tactics
from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.living_world_catalog import build_catalog


def place(project, catalog):
    changed = []
    for key, definition in project.maps.items():
        if not (
            definition.get("settlement")
            or definition.get("biome") in ("village", "town", "city")
            or key == "hunt"
        ):
            continue
        route = catalog["maps"].get(key, {}).get("route", [])
        if key == "hunt":
            route = [
                p
                for spawner in definition.get("spawners", [])
                for p in spawner.get("patrol", [])
            ] or route
        existing = [
            item
            for item in definition.get("decorations", [])
            if not item.get("patrol_torch")
        ]
        occupied = {tuple(item["position"]) for item in existing} | {
            tuple(p["position"])
            for p in definition.get("exits", []) + definition.get("sites", [])
        }
        torches = []
        for point in route:
            if any(tactics.distance(point, item["position"]) < 10 for item in torches):
                continue
            candidates = [
                [point[0] + dx, point[1] + dy]
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (0, 0))
            ]
            position = next(
                (
                    p
                    for p in candidates
                    if tuple(p) not in occupied and tactics.walkable(definition, p)
                ),
                None,
            )
            if position is not None:
                torches.append(
                    {"kind": "torch", "position": position, "patrol_torch": True}
                )
                occupied.add(tuple(position))
            if len(torches) >= 8:
                break
        decorations = existing + torches
        if decorations != definition.get("decorations", []):
            definition["decorations"] = decorations
            definition["terrain_version"] = definition.get("terrain_version", 0) + 1
            changed.append((key, len(torches)))
    for key in ("garde_gobelin", "gobelin_eclaireur", "gobelin_archer"):
        if key in project.mobs:
            project.mobs[key]["torch_bearer"] = True
    return changed


if __name__ == "__main__":
    project = Project(Path(__file__).resolve().parents[1] / "projects/authored")
    changes = place(project, build_catalog())
    project.validate()
    project.save()
    print("Torches de patrouille :", changes)
