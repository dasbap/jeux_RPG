"""Author eight optional regions across the world; never run at game startup."""

from jeuxRPG.multiplayer.controller_project import Project
from scripts.brume_landscape import carve, connect, landscape, line, seed_creatures
from scripts.expand_rosee import decor
from scripts.world_expansion_catalog import REGIONS


def free_gate(data):
    """Keep new gateways clear of existing exits and interaction points."""
    occupied = [g["position"] for g in data["exits"]] + [
        s["position"] for s in data["sites"]
    ]
    candidates = [
        [x, y]
        for x, y in (
            (data["width"] // 2, data["height"] - 1),
            (data["width"] // 2, 0),
            (data["width"] - 1, data["height"] // 2),
            (0, data["height"] // 2),
        )
    ]
    return max(
        candidates,
        key=lambda p: min(
            (abs(p[0] - q[0]) + abs(p[1] - q[1]) for q in occupied), default=999
        ),
    )


def furnish(data, biome, peaceful):
    x, y = data["width"] // 2 + 4, data["height"] // 2 - 4
    carve(data, [(x, y)], 1)
    if biome == "cave":
        decor(data, (x, y), "crystal")
    elif peaceful:
        decor(
            data, (x, y), "lighthouse" if biome == "ocean" else "camp", biome == "ocean"
        )
    elif biome == "beach":
        # Boats sit on water and do not grant a navigation action.
        wet = next((p for p in data["water"] if p not in data["bridges"]), None)
        if wet:
            decor(data, wet, "boat", False)


def island_details(key, data):
    if key == "expedition_recifs":
        center = (data["width"] // 2, data["height"] // 2)
        for x, y in ((0.79, 0.25), (0.82, 0.81)):
            carve(
                data,
                line(center, (round(data["width"] * x), round(data["height"] * y))),
            )
    if key == "expedition_ile_pins":
        occupied = set(map(tuple, data["water"] + data["cover"] + data["paths"]))
        trees = [
            (x, y)
            for y in range(5, data["height"] - 5, 2)
            for x in range(5, data["width"] - 5, 2)
            if (x, y) not in occupied and (x * 13 + y * 7) % 9 == 0
        ]
        for point in trees[:12]:
            decor(data, point, "tree")


def author(project):
    root = project.maps["clearing"]
    if root.get("world_expansion_revision") == 1:
        return False
    maps = project.maps
    for item in REGIONS:
        zone, level = item["id"], item["level"]
        if zone in root["logical_zones"] or any(key in maps for key in item["maps"]):
            raise ValueError(f"Expansion already partially present: {zone}")
        root["logical_zones"][zone] = {
            "name": item["name"],
            "level": level,
            "world_view": {
                "position": item["position"],
                "entry": [60, 100],
                "points": {
                    key: {"position": position}
                    for key, position in zip(
                        item["maps"], ([300, 180], [800, 180], [550, 500]), strict=True
                    )
                },
            },
        }
        for index, (key, row) in enumerate(item["maps"].items()):
            name, width, height, biome, style, mob = row
            data = landscape(key, name, zone, width, height, biome, level, style)
            data["world_origin"] = [
                item["position"][0] + index * 100,
                item["position"][1],
            ]
            furnish(data, biome, mob is None)
            maps[key] = data
        a, b, c = item["maps"]
        connect(
            maps,
            item["anchor"],
            free_gate(maps[item["anchor"]]),
            a,
            (0, maps[a]["height"] // 2),
        )
        connect(
            maps,
            a,
            (maps[a]["width"] - 1, maps[a]["height"] // 2),
            b,
            (0, maps[b]["height"] // 2),
        )
        connect(
            maps,
            b,
            (maps[b]["width"] // 2, maps[b]["height"] - 1),
            c,
            (maps[c]["width"] // 2, 0),
        )
        connect(maps, c, (0, maps[c]["height"] // 2), a, (maps[a]["width"] // 2, 0))
        for key, row in item["maps"].items():
            island_details(key, maps[key])
            if row[-1]:
                seed_creatures(maps[key], row[-1])
    project.validate()
    root["world_expansion_revision"] = 1
    return True


if __name__ == "__main__":
    project = Project("projects/authored")
    changed = author(project)
    if changed:
        project.save()
    print(
        f"World expansion: {'installed' if changed else 'already installed'}, {len(project.maps)} maps."
    )
