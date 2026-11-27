"""Author ten road maps, a descending ravine and the explorable Brume coast."""

from copy import deepcopy

from jeuxRPG.multiplayer.controller_project import Project
from scripts.brume_landscape import carve, connect, landscape, line, seed_creatures
from scripts.expand_rosee import building

ROAD = [
    ("lisiere", "Lisière méridionale", 48, 32, "forest", "forest"),
    ("grand_bois", "Grand Bois des Hêtres", 72, 48, "forest", "forest"),
    ("clairiere", "Clairière des Haltes", 40, 28, "forest", "forest"),
    ("riviere", "Rives de l’Aulne", 64, 40, "river", "river"),
    ("bois_hauts", "Bois des Hautes Racines", 56, 40, "forest", "forest"),
    ("ravin", "Ravin des Cascades · corniche", 72, 44, "mountain", "ravine"),
    ("passerelle", "Passerelle des Vents", 44, 30, "mountain", "ravine"),
    ("foret_humide", "Forêt des Embruns", 80, 48, "forest", "forest"),
    ("estuaire", "Estuaire de la Rivière Grise", 64, 40, "river", "delta"),
    ("dunes", "Dunes de Brume", 64, 36, "beach", "beach"),
]
MAIN = tuple("route_brume_" + row[0] for row in ROAD)
EXTRAS = [
    (
        "ravin_brume_descente",
        "Ravin des Cascades · fond et escalier",
        "ravin_cascades",
        48,
        32,
        "mountain",
        "ravine",
    ),
    (
        "ravin_brume_grotte",
        "Grotte de la Cascade",
        "ravin_cascades",
        48,
        36,
        "cave",
        "river",
    ),
    (
        "ravin_brume_sources",
        "Galerie des Sources",
        "ravin_cascades",
        56,
        40,
        "cave",
        "lake",
    ),
    ("brume_lac", "Lac des Reflets Salés", "zone_brume", 64, 40, "lake", "lake"),
    ("brume_plage", "Plage des Coquillages", "zone_brume", 72, 40, "beach", "beach"),
    ("brume_delta", "Delta des Roseaux", "zone_brume", 64, 48, "river", "delta"),
    (
        "brume_ocean",
        "Océan de Brume · archipel des Marées",
        "archipel_brume",
        96,
        64,
        "ocean",
        "ocean",
    ),
    ("brume_ile_phare", "Île du Phare", "archipel_brume", 48, 40, "ocean", "island"),
    (
        "brume_ile_coquillages",
        "Île des Coquillages",
        "archipel_brume",
        64,
        48,
        "beach",
        "island",
    ),
]
SIDE = tuple(row[0] for row in EXTRAS)


def road(project):
    maps = project.maps
    creatures = [
        "rat_des_champs",
        "loup_gris",
        None,
        "slime_bleu",
        "sanglier_des_bois",
        "kobold_mineur",
        None,
        "loup_gris",
        "slime_bleu",
        "scarabee_des_pres",
    ]
    for index, (_suffix, name, width, height, biome, style) in enumerate(ROAD):
        key = MAIN[index]
        zone = "chemin_brume_ouest" if index < 5 else "chemin_brume_est"
        maps[key] = landscape(
            key, name, zone, width, height, biome, 2 + index // 3, style
        )
        maps[key]["world_origin"] = [900 + index * 120, 500]
    for key in ("rosee_habitations", "brume"):
        maps[key]["exits"] = [
            g
            for g in maps[key]["exits"]
            if g["destination"] not in ("rosee", "rosee_habitations", "brume")
            or key == "rosee_habitations"
            and g["destination"] == "rosee"
        ]
    chain = ("rosee_habitations", *MAIN, "brume")
    for a, b in zip(chain, chain[1:], strict=False):
        exit_point = (
            (24, 31)
            if a == "rosee_habitations"
            else (maps[a]["width"] - 1, maps[a]["height"] // 2)
        )
        connect(maps, a, exit_point, b, (0, maps[b]["height"] // 2))
    for key, mob in zip(MAIN, creatures, strict=True):
        if mob:
            seed_creatures(maps[key], mob)
    for route in maps["clearing"]["travel_routes"]:
        if route["id"] == "rosee_brume":
            route.update(
                {
                    "from": "rosee_habitations",
                    "to": MAIN[0],
                    "name": "Départ du chemin de Brume",
                    "distance_km": 0.1,
                }
            )


def extras(project):
    maps = project.maps
    for index, (key, name, zone, w, h, biome, style) in enumerate(EXTRAS):
        maps[key] = landscape(key, name, zone, w, h, biome, 5, style)
        maps[key]["world_origin"] = [1300 + index * 120, 900]
    connect(maps, "route_brume_ravin", (36, 43), "ravin_brume_descente", (24, 0))
    connect(maps, "ravin_brume_descente", (47, 16), "ravin_brume_grotte", (0, 18))
    connect(maps, "ravin_brume_grotte", (47, 18), "ravin_brume_sources", (0, 20))
    connect(maps, "brume", (24, 0), "brume_lac", (32, 39))
    connect(maps, "brume", (24, 31), "brume_plage", (36, 0))
    connect(maps, "brume_lac", (63, 20), "brume_delta", (0, 24))
    connect(maps, "brume_marais", (20, 23), "brume_delta", (32, 0))
    connect(maps, "brume_plage", (71, 20), "brume_ocean", (0, 32))
    connect(maps, "brume_ocean", (95, 16), "brume_ile_phare", (0, 20))
    connect(maps, "brume_ocean", (79, 63), "brume_ile_coquillages", (32, 0))
    seed_creatures(maps["ravin_brume_descente"], "scorpion_des_roches")
    seed_creatures(maps["ravin_brume_grotte"], "chauve_souris")
    seed_creatures(maps["ravin_brume_sources"], "slime_bleu")
    maps["brume_ile_phare"]["decorations"].append(
        {"kind": "lighthouse", "position": [27, 17]}
    )
    maps["brume_ile_phare"]["cover"].append([27, 17])
    carve(maps["brume_ocean"], line((79, 52), (79, 63)))
    maps["route_brume_clairiere"]["decorations"].append(
        {"kind": "camp", "position": [20, 10]}
    )


def port(project):
    maps = project.maps
    original = maps["brume"]
    coast = landscape(
        "brume",
        "Brume · port des Marées",
        "zone_brume",
        48,
        32,
        "village",
        original.get("level", original.get("zone_level", 5)),
        "port",
    )
    for key in ("sites", "exits", "spawns", "spawners"):
        coast[key] = deepcopy(original.get(key, []))
    for key, value in original.items():
        if key not in coast:
            coast[key] = deepcopy(value)
    for key in ("world_origin", "world_view", "settlement"):
        if key in original:
            coast[key] = deepcopy(original[key])
    coast["settlement"] = "brume"
    for args in ((14, 4, 7, 4), (7, 24, 7, 4), (23, 24, 6, 4)):
        building(coast, *args)
    for y in (8, 16, 24):
        carve(coast, [(x, y) for x in range(30, 45)], 1)
    coast["decorations"] += [
        {"kind": "boat", "position": [42, 12]},
        {"kind": "boat", "position": [40, 21]},
        {"kind": "lighthouse", "position": [30, 3]},
    ]
    coast["cover"].append([30, 3])
    maps["brume"] = coast
    for key in (
        "brume",
        "brume_marais",
        "brume_ruines",
        "brume_ravin",
        "brume_sanctuaire",
    ):
        data = maps[key]
        if key != "brume":
            from scripts.brume_landscape import water_cells

            old_water = set(map(tuple, data.get("water", [])))
            data["blocked"] = [
                p for p in data.get("blocked", []) if tuple(p) not in old_water
            ]
            data["water"] = water_cells(
                data, "delta" if key == "brume_marais" else "river"
            )
            data["blocked"] += [
                p[:] for p in data["water"] if p not in data.get("bridges", [])
            ]
            data["terrain_version"] = data.get("terrain_version", 1) + 1
        points = (
            [g["position"] for g in data["exits"]]
            + [s["position"] for s in data["sites"]]
            + data.get("spawns", [])
        )
        for p in points:
            carve(data, line(p, (data["width"] // 2, data["height"] // 2)))
    for route in project.content["gameplay"]["coach_routes"].values():
        if {route["from"], route["to"]} == {"coach_rosee", "coach_brume"}:
            route["duration_seconds"] = 45
    for data in maps.values():
        for gate in data.get("exits", []):
            if gate["destination"] == "brume":
                gate["name"] = maps["brume"]["name"]


def atlas(project):
    zones = project.maps["clearing"]["logical_zones"]
    for key, name, pos in (
        ("chemin_brume_ouest", "Chemin de Brume · forêts de l’Aulne", [1500, 650]),
        ("chemin_brume_est", "Chemin de Brume · ravin et estuaire", [1850, 850]),
        ("ravin_cascades", "Profondeurs du Ravin des Cascades", [1810, 1150]),
        ("archipel_brume", "Archipel des Marées", [2600, 1100]),
    ):
        zones[key] = {
            "name": name,
            "level": 4,
            "world_view": {"position": pos, "entry": [60, 100], "points": {}},
        }
    zones["zone_brume"].update(
        name="Port et littoral de Brume",
        description="Quais, lac, estuaire et plages ouverts sur l’océan.",
    )
    zones["zone_brume"]["world_view"]["position"] = [2200, 950]
    for zone in (
        "chemin_brume_ouest",
        "chemin_brume_est",
        "ravin_cascades",
        "archipel_brume",
        "zone_brume",
    ):
        members = [k for k, m in project.maps.items() if m.get("zone_id") == zone]
        points = zones[zone]["world_view"].setdefault("points", {})
        for index, key in enumerate(members):
            points[key] = {"position": [220 + index % 3 * 360, 180 + index // 3 * 240]}

    # Preserve NPC and street identifiers while giving every port point space.
    from jeuxRPG.multiplayer.world_topology import compile_world

    places, *_ = compile_world(project.maps)
    points = zones["zone_brume"]["world_view"]["points"]
    for index, point in enumerate(places["zone_brume"]["points"]):
        points.setdefault(point["id"], {})["position"] = [
            220 + index % 4 * 420,
            180 + index // 4 * 180,
        ]


def author(project):
    if project.maps["clearing"].get("brume_coast_revision") == 1:
        return False
    road(project)
    extras(project)
    port(project)
    atlas(project)
    project.validate()
    project.maps["clearing"]["brume_coast_revision"] = 1
    return True


if __name__ == "__main__":
    project = Project("projects/authored")
    author(project)
    project.save()
    print(
        f"Brume: {len(MAIN)} road maps, {len(SIDE)} side/coastal maps, port preserved."
    )
