"""Complete bronze prices and quest income, anchored to the existing 15b inn."""

import math
from pathlib import Path

from jeuxRPG.multiplayer import tactics
from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.gameplay_catalog import rare_drops
from jeuxRPG.multiplayer.mob_rules import drop_rules, resolve
from scripts.place_city_inns import place_markers

RANK_SELL = {"E": 2, "D": 4, "C": 7, "B": 12, "A": 20, "S": 35}


def material_values(project):
    values = {}
    gameplay = project.content["gameplay"]
    for identifier in project.mobs:
        mob = resolve(project.mobs, identifier)
        base = RANK_SELL.get(mob.get("rank"), 4)
        for drop in drop_rules(mob, rare_drops(gameplay)):
            if drop["chance"] <= 0:
                continue
            multiplier = (
                (25 if drop["chance"] <= 0.02 else 12)
                if drop.get("rare")
                else 1.5
                if drop["chance"] < 1
                else 1
            )
            value = math.ceil(base * multiplier)
            key = drop["item"]
            values[key] = min(values.get(key, value), value)
    return values


def add_market(project, map_id, identifier, name):
    data = project.maps[map_id]
    if any(site["id"] == identifier for site in data["sites"]):
        return
    occupied = [s["position"] for s in data["sites"]] + [
        g["position"] for g in data["exits"]
    ]
    center = [data["width"] // 2, data["height"] // 2]
    entry = data["exits"][0].get("position", center)
    candidates = data.get("paths") or [
        [x, y]
        for x in range(1, data["width"] - 1)
        for y in range(1, data["height"] - 1)
    ]
    position = next(
        p
        for p in sorted(candidates, key=lambda p: tactics.distance(p, center))
        if tactics.walkable(data, p)
        and all(tactics.distance(p, other) >= 3 for other in occupied)
        and tactics.path(data, entry, p) is not None
    )
    data["sites"].append(
        {
            "id": identifier,
            "name": name,
            "position": position[:],
            "merchant": True,
            "interaction": "talk",
            "dialogue": "Je rachète vos ressources et fournis les matériaux de forge. Mes prix sont indiqués en bronze, argent et or : 20 bronze font un argent, 100 argent font un or.",
        }
    )
    data["terrain_version"] = data.get("terrain_version", 0) + 1


def author(project):
    values = material_values(project)
    prices = {p["id"]: p for p in project.content["economy"]}
    for key, material in project.content["gameplay"]["materials"].items():
        sell = values.get(key, 2)
        prices.setdefault(
            key, {"id": key, "name": material["name"], "buy": sell * 3, "sell": sell}
        )
    project.content["economy"] = list(prices.values())
    for quest in project.content["quests"]:
        level = quest.get(
            "recommended_level", quest.get("requirements", {}).get("level", 1)
        )
        quest.setdefault(
            "reward_bronze", max(15, int((quest["reward_xp"] / 10 + level * 5) / 5) * 5)
        )
    for contract in project.content["endgame"]:
        contract.setdefault(
            "reward_bronze",
            max(15, contract["reward_xp"] // 10 + contract["min_level"] * 5),
        )
    add_market(
        project, "rosee_marche", "marchand_rosee", "Éloi · marchand des artisans"
    )
    add_market(project, "brume", "marchand_brume", "Lina · marchande des quais")
    place_markers(project)
    project.validate()
    project.save()
    print(
        f"Économie : {len(prices)} matériaux cotés et {len(project.content['quests'])} récompenses en bronze."
    )


if __name__ == "__main__":
    author(Project(Path(__file__).resolve().parents[1] / "projects/authored"))
