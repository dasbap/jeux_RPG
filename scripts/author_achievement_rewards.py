"""Seed editable achievement rewards from the confirmed 20 XP easy reference."""

import math


def reward_units(project, goal):
    from jeuxRPG.multiplayer.mob_rules import resolve

    condition, count = goal["condition"], goal["threshold"]
    if condition == "kills":
        rank = (
            resolve(project.mobs, goal["target"])["rank"] if goal.get("target") else "D"
        )
        factor = {"E": 0.75, "D": 1, "C": 1.5, "B": 2, "A": 3, "S": 4, "SS": 6}.get(
            rank, 1
        )
        return max(1, math.ceil(math.sqrt(count) * factor))
    if condition == "discover":
        level = project.maps.get(goal.get("map"), {}).get("level", 1)
        return max(1, math.ceil((level or 1) / 5))
    if condition == "level":
        return max(1, math.ceil(count / 2))
    if condition in ("craft", "quests", "victories"):
        return max(1, math.ceil(math.sqrt(count) * (3 if condition == "quests" else 2)))
    if condition == "fast":
        return max(2, math.ceil(120 / count))
    return {
        "silent": 3,
        "untouched": 4,
        "higher": 3 + count,
        "superiority": 2,
        "inferiority": 6,
    }.get(condition, 3)


def author(project):
    for goal in project.content["achievements"]:
        units = reward_units(project, goal)
        goal.setdefault("reward_xp", 20 * int(units))
        goal.setdefault(
            "difficulty",
            "easy"
            if units <= 2
            else "standard"
            if units <= 5
            else "hard"
            if units <= 10
            else "exceptional",
        )
    project.validate()


if __name__ == "__main__":
    from jeuxRPG.multiplayer.controller_project import Project

    project = Project("projects/authored")
    author(project)
    project.save()
    print("Barème de succès enregistré ; les montants personnalisés sont conservés.")
