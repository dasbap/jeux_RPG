from functools import lru_cache


def class_profile(identifier):
    from .content import DATA

    model = next(
        (
            item
            for item in DATA.get("templates", {}).get("classes", [])
            if identifier == item["id"] or identifier in item.get("previous_ids", [])
        ),
        {},
    )
    return {
        "name": model.get("name", identifier),
        "description": model.get("description", ""),
    }


@lru_cache(maxsize=1)
def catalogue():
    from jeuxRPG._class.res.character.class_models import playable

    from .content import DATA
    from .map_building import MOBS
    from .skill_catalog import install

    identifiers = (*playable(DATA.get("templates")), *install(DATA, MOBS))
    names = {
        item["id"]: item["name"]
        for item in [
            *DATA.get("templates", {}).get("classes", []),
            *DATA.get("classes", []),
        ]
    }
    return [
        {"id": identifier, "name": names.get(identifier, identifier)}
        for identifier in identifiers
    ]
