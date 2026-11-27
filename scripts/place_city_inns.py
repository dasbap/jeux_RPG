"""Add one accessible inn in each city, reusing an existing building."""

from pathlib import Path

from jeuxRPG.multiplayer import tactics
from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.world_topology import compile_world


def place(project):
    added = []
    for key, data in project.maps.items():
        if (
            data.get("biome") not in ("village", "town", "city")
            or data.get("settlement", key) != key
        ):
            continue
        identifier = "inn_" + key
        old = next((site for site in data.get("sites", []) if site.get("inn")), None)
        if old:
            continue
        sites = data.get("sites", [])
        anchor = next(
            (site["position"] for site in sites if site.get("coach_stop")),
            sites[0]["position"]
            if sites
            else [data["width"] // 2, data["height"] // 2],
        )
        buildings = sorted(
            [
                item["position"]
                for item in data.get("decorations", [])
                if item["kind"] in ("house", "roof", "wall")
            ],
            key=lambda p: tactics.distance(p, anchor),
        )
        candidates = [
            [p[0] + dx, p[1] + dy]
            for p in buildings
            for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (0, 2), (2, 0))
        ]
        occupied = [s["position"] for s in sites] + [
            gate["position"] for gate in data.get("exits", [])
        ]
        position = next(
            (
                p
                for p in candidates
                if tactics.walkable(data, p)
                and all(tactics.distance(p, other) > 2.5 for other in occupied)
                and tactics.path(data, anchor, p) is not None
            ),
            None,
        )
        if position is None:
            raise ValueError(f"Aucun emplacement d’auberge accessible dans {key}.")
        name = (
            "Auberge des Premières Lueurs"
            if key == "rosee"
            else "Auberge de l’Ancre Dorée"
            if key == "brume"
            else "Auberge de " + data["name"]
        )
        data.setdefault("sites", []).append(
            {
                "id": identifier,
                "name": name,
                "position": position,
                "inn": True,
                "interaction": "talk",
                "dialogue": "Bienvenue. Une chambre coûte 15 bronze pour sept jours du monde. Vous pouvez vous reposer ici et choisir votre point de réapparition.",
            }
        )
        data["terrain_version"] = data.get("terrain_version", 0) + 1
        added.append((key, identifier, position))
    return added


def place_markers(project):
    sites = {
        site["id"]: key
        for key, data in project.maps.items()
        for site in data.get("sites", [])
    }
    inns = {
        site["id"]
        for data in project.maps.values()
        for site in data.get("sites", [])
        if site.get("inn")
    }
    places, *_ = compile_world(project.maps)
    zones = project.maps["clearing"]["logical_zones"]
    changed = 0
    for zone, place in places.items():
        if not any(point["id"] in inns for point in place["points"]):
            continue
        points = zones[zone]["world_view"].setdefault("points", {})
        positions = {p["id"]: [p["x"], p["y"]] for p in place["points"]}
        occupied = [positions[key] for key in positions if key in points]
        for point in place["points"]:
            key = point["id"]
            if key in points:
                continue
            position = positions[key]

            def available(p, occupied=occupied):
                return (
                    p[0] >= 80
                    and p[1] >= 80
                    and all(
                        abs(p[0] - other[0]) >= 80 or abs(p[1] - other[1]) >= 70
                        for other in occupied
                    )
                )

            if not available(position):
                anchor = positions.get(sites.get(key), position)
                candidates = (
                    [anchor[0] + dx * 220, anchor[1] + dy * 140]
                    for radius in range(1, 30)
                    for dy in range(-radius, radius + 1)
                    for dx in range(-radius, radius + 1)
                    if max(abs(dx), abs(dy)) == radius
                )
                position = next(p for p in candidates if available(p))
            points[key] = {"position": position}
            occupied.append(position)
            changed += 1
    return changed


if __name__ == "__main__":
    project = Project(Path(__file__).resolve().parents[1] / "projects/authored")
    print("Auberges :", place(project))
    print("Repères de services stabilisés :", place_markers(project))
    project.validate()
    project.save()
