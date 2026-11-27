"""Add one accessible inn in each city, reusing an existing building."""

from pathlib import Path

from jeuxRPG.multiplayer import tactics
from jeuxRPG.multiplayer.controller_project import Project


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


if __name__ == "__main__":
    project = Project(Path(__file__).resolve().parents[1] / "projects/authored")
    print("Auberges :", place(project))
    project.validate()
    project.save()
