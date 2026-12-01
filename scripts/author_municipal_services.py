"""Place municipal counters beside existing buildings, without changing terrain."""

from jeuxRPG.multiplayer import tactics


def place(project):
    added = []
    for key, definition in project.maps.items():
        if (
            definition.get("biome") not in ("village", "town", "city")
            or definition.get("settlement", key) != key
        ):
            continue
        sites = definition.setdefault("sites", [])
        anchor = next(
            (site["position"] for site in sites if site.get("coach_stop")),
            definition.get("paths", [[1, 1]])[0],
        )
        buildings = sorted(
            [
                item["position"]
                for item in definition.get("decorations", [])
                if item["kind"] in ("house", "roof", "wall")
            ],
            key=lambda p: tactics.distance(p, anchor),
        )
        name = definition["name"].split(" · ", 1)[0]
        for service, prefix, description in (
            (
                "administration",
                "Mairie de ",
                "Les registres de la localité sont consultables au comptoir de la mairie.",
            ),
            (
                "warehouse",
                "Entrepôt de ",
                "Le magasinier tient ici l’inventaire des réserves de la localité.",
            ),
        ):
            if any(site.get("municipal_service") == service for site in sites):
                continue
            occupied = [site["position"] for site in sites] + [
                gate["position"] for gate in definition.get("exits", [])
            ]
            candidates = (
                [p[0] + dx, p[1] + dy]
                for p in buildings
                for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (0, 2), (2, 0))
            )
            position = next(
                (
                    p
                    for p in candidates
                    if tactics.walkable(definition, p)
                    and all(tactics.distance(p, q) > 2.5 for q in occupied)
                    and tactics.path(definition, anchor, p) is not None
                ),
                None,
            )
            if position is None:
                raise ValueError(
                    f"Aucun comptoir municipal accessible pour {key} / {service}."
                )
            identifier = (
                "town_hall_" if service == "administration" else "warehouse_"
            ) + key
            sites.append(
                {
                    "id": identifier,
                    "name": prefix + name,
                    "position": position,
                    "municipal_service": service,
                    "interaction": "inspect",
                    "dialogue": description,
                }
            )
            added.append((key, identifier, position))
    return added


if __name__ == "__main__":
    from jeuxRPG.multiplayer.controller_project import Project
    from scripts.place_city_inns import place_markers

    project = Project("projects/authored")
    print(place(project))
    place_markers(project)
    project.validate()
    project.save()
