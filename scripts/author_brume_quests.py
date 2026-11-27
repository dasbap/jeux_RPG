"""Install the optional Brume quest pack without replacing existing story content."""

from copy import deepcopy

from jeuxRPG.multiplayer.controller_project import Project
from scripts.brume_landscape import carve, line
from scripts.brume_quest_catalog import CLUES, QUESTS


def add_hunt_spawns(data, mob, level):
    existing = [s for s in data["spawners"] if s.get("mob_id") == mob]
    occupied = [s["position"] for s in data["sites"]] + [
        g["position"] for g in data["exits"]
    ]
    occupied += data["spawns"]
    blocked = set(map(tuple, data["cover"] + data["blocked"]))
    candidates = [
        p
        for p in data["paths"]
        if tuple(p) not in blocked
        and 5 <= p[0] < data["width"] - 5
        and 5 <= p[1] < data["height"] - 5
    ]
    for _ in range(max(0, 3 - len(existing))):
        point = max(
            candidates,
            key=lambda p: min(
                (abs(p[0] - q[0]) + abs(p[1] - q[1]) for q in occupied), default=999
            ),
        )
        candidates.remove(point)
        occupied.append(point)
        data["spawns"].append(point[:])
        data["spawners"].append(
            {"position": point[:], "mob_id": mob, "level": level, "count": 1}
        )


def author(project):
    existing = {q["id"] for q in project.content["quests"]}
    if all(q["id"] in existing for q in QUESTS):
        return False
    if any(q["id"] in existing for q in QUESTS):
        raise ValueError(
            "Brume quest pack partially installed; preserve Builder edits."
        )
    narrative = project.content["narrative"]
    for key, map_id, name, position, objective, text, sprite in CLUES:
        data = project.maps[map_id]
        if not any(s["id"] == key for s in data["sites"]):
            carve(data, line(position, (data["width"] // 2, data["height"] // 2)))
            data["sites"].append(
                {
                    "id": key,
                    "name": name,
                    "position": position[:],
                    "interaction": "inspect",
                    "dialogue": text,
                }
            )
            data["terrain_version"] = data.get("terrain_version", 1) + 1
        narrative["facts"].setdefault(
            key, {"name": objective, "description": text, "map": map_id, "npc": key}
        )
        narrative["npcs"].setdefault(
            key,
            {
                "greeting": text,
                "topics": [
                    {
                        "id": "relever",
                        "label": "Examiner et noter le relevé",
                        "text": text,
                        "facts": [key],
                    }
                ],
            },
        )
        project.content["sprites"]["bindings"].setdefault("npc:" + key, sprite)
    if not any(
        t["id"] == "rapport_littoral" for t in narrative["npcs"]["oriel"]["topics"]
    ):
        text = "Le delta et la plage sont dégagés. Les balises du large sont lisibles. Je rassemble vos relevés pour Élyne et les équipages de Brume."
        narrative["facts"]["brume_rapport_littoral"] = {
            "name": "Faire le point avec Oriel sur le littoral",
            "description": text,
            "map": "brume",
            "npc": "oriel",
        }
        narrative["npcs"]["oriel"]["topics"].append(
            {
                "id": "rapport_littoral",
                "label": "Faire le point sur la relève du littoral",
                "text": text,
                "requires": [
                    "brume_slimes_delta",
                    "brume_scarabees_plage",
                    "brume_balises_large",
                ],
                "facts": ["brume_rapport_littoral"],
            }
        )
    add_hunt_spawns(project.maps["brume_delta"], "slime_bleu", 3)
    add_hunt_spawns(project.maps["brume_plage"], "scarabee_des_pres", 4)
    project.content["quests"].extend(deepcopy(QUESTS))
    project.validate()
    return True


if __name__ == "__main__":
    project = Project("projects/authored")
    if author(project):
        project.save()
    print(
        f"Brume quest pack: {len(QUESTS)} quests; {len(project.content['quests'])} total."
    )
