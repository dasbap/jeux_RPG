"""Seed editable item sizes and bag rules from the player's confirmed choices."""

import math
from copy import deepcopy

from jeuxRPG.multiplayer.gameplay_catalog import DEFAULTS


def properties(key):
    prefix = key.split("_", 1)[0]
    if prefix in ("bois", "buche", "branche", "ecorce"):
        return 2, round(math.pi * 0.05**2 * 0.33 * 650 * 1000)
    if prefix in ("minerai", "fer", "cuivre", "pierre", "plaque", "argile", "coeur"):
        return 2, round(8 * 5 * 3 * 7.874)
    if prefix in ("plante", "herbe", "fleur", "racine", "mycelium", "spore"):
        return 15, 30
    if prefix in ("peau", "cuir", "fourrure", "etoffe", "soie", "membrane"):
        return 15, 500
    if prefix in ("plume", "oreille", "tendon"):
        return 15, 20
    return 5, 50 if prefix in (
        "croc",
        "griffe",
        "dent",
        "epine",
        "phalange",
        "poudre",
        "poussiere",
        "essence",
    ) else 200


def author(project):
    from jeuxRPG.multiplayer.gameplay_catalog import material_ids

    gameplay = project.content["gameplay"]
    gameplay["rules"].setdefault("inventory", deepcopy(DEFAULTS["rules"]["inventory"]))
    drops = material_ids(project.mobs)
    for key, name, buy, sell in (
        ("bois", "Bûche", 16, 4),
        ("minerai_fer", "Morceau de minerai de fer", 20, 5),
        ("plante", "Plantes récoltées", 6, 1),
    ):
        gameplay["materials"].setdefault(key, {"name": name, "rare_chance": 0})
        if not any(value["id"] == key for value in project.content["economy"]):
            project.content["economy"].append(
                {"id": key, "name": name, "buy": buy, "sell": sell}
            )
    for key, definition in gameplay["materials"].items():
        stack, grams = properties(key)
        definition.setdefault("category", "loot" if key in drops else "material")
        definition.setdefault("stack_limit", stack)
        definition.setdefault("weight_grams", grams)
    for recipe in gameplay["recipes"].values():
        grams = {
            "head": 1500,
            "torso": 1800,
            "hands": 350,
            "legs": 1200,
            "feet": 1000,
            "shield": 3000,
        }.get(recipe["slot"], 500)
        if recipe.get("weapon_type"):
            grams = {"sword": 1300, "bow": 1000, "staff": 1200}[recipe["weapon_type"]]
        recipe.setdefault("weight_grams", grams)
    project.validate()


if __name__ == "__main__":
    from jeuxRPG.multiplayer.controller_project import Project

    project = Project("projects/authored")
    author(project)
    project.save()
    print("Sac, piles et poids enregistrés ; valeurs personnalisées conservées.")
