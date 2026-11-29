"""Enable progressive field notes and place guild research counters."""

from copy import deepcopy

from jeuxRPG.multiplayer import tactics
from jeuxRPG.multiplayer.gameplay_catalog import DEFAULTS


def author(project):
    settings = {**deepcopy(DEFAULTS["rules"]["bestiary"]), "enabled": True}
    project.content["gameplay"]["rules"].setdefault("bestiary", settings)
    added = []
    for key, definition in project.maps.items():
        if (
            definition.get("biome") not in ("village", "town", "city")
            or definition.get("settlement", key) != key
        ):
            continue
        sites = definition.setdefault("sites", [])
        if any(site.get("lore_seller") for site in sites):
            continue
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
        occupied = [site["position"] for site in sites] + [
            gate["position"] for gate in definition.get("exits", [])
        ]
        candidates = (
            [p[0] + dx, p[1] + dy]
            for p in buildings
            for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (0, 2), (2, 0), (0, -2))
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
            raise ValueError(f"Aucun comptoir de guilde accessible pour {key}.")
        name = definition["name"].split(" · ", 1)[0]
        sites.append(
            {
                "id": "guild_records_" + key,
                "name": "Guilde des aventuriers de " + name,
                "position": position,
                "lore_seller": True,
                "interaction": "inspect",
                "dialogue": "L’archiviste conserve les relevés des éclaireurs. Vous pouvez lui demander une copie de leurs observations sur les créatures de ces terres.",
            }
        )
        added.append((key, position))
    project.validate()
    return added


if __name__ == "__main__":
    from jeuxRPG.multiplayer.controller_project import Project

    project = Project("projects/authored")
    print(author(project))
    project.save()
