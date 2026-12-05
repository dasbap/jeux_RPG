"""Inventory Builder references and acquisition sources without changing the project."""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import argparse
import json
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path

from jeuxRPG.catalog_paths import CATALOG_NAMES
from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.map_building import spawners, zone_of
from jeuxRPG.multiplayer.mob_rules import resolve

ROOT = Path(__file__).resolve().parents[2]


def inventory(project):
    maps, mobs, content = project.maps, project.mobs, project.content
    gameplay = content["gameplay"]
    placements, npcs, sources = defaultdict(list), defaultdict(list), defaultdict(list)
    issues = []
    for map_id, definition in maps.items():
        for spawn in spawners(definition):
            placements[spawn["mob_id"]].append(
                {
                    "map": map_id,
                    "zone": zone_of(maps, map_id),
                    "position": spawn["position"],
                    "level": spawn.get("level"),
                }
            )
        for site in definition.get("sites", []):
            npcs[site["id"]].append(
                {
                    "map": map_id,
                    "name": site["name"],
                    "position": site["position"],
                    "merchant": bool(site.get("merchant")),
                }
            )
    entities = []
    for identifier in sorted(mobs):
        mob = resolve(mobs, identifier)
        drops = [
            {"item": item, "chance": 1, "min": count, "max": count, "attempts": 1}
            for item, count in mob.get("loot", {}).items()
        ]
        drops += mob.get("drops", [])
        for drop in drops:
            if drop["chance"] > 0:
                sources[drop["item"]].append(
                    {
                        "kind": "drop",
                        "mob": identifier,
                        "placed": bool(placements[identifier]),
                        "chance": drop["chance"],
                        "min": drop["min"],
                        "max": drop["max"],
                        "attempts": drop["attempts"],
                    }
                )
        entities.append(
            {
                "id": identifier,
                "name": mob["name"],
                "parent": mob.get("parent"),
                "class": mob["class_name"],
                "hostile": mob.get("hostile", True),
                "placements": placements[identifier],
                "drops": drops,
            }
        )
    for item in content.get("economy", []):
        sources[item["id"]].append(
            {"kind": "shop", "buy": item["buy"], "sell": item["sell"]}
        )
    quests = []
    for quest in content["quests"]:
        row = {**quest, "npc_placements": npcs[quest["npc"]]}
        if quest["kind"] == "kill":
            row["target_placements"] = placements[quest["target"]]
            if not row["target_placements"]:
                issues.append(
                    {
                        "code": "no_direct_quest_spawn",
                        "severity": "warning",
                        "id": quest["id"],
                        "detail": "No direct map placement; dynamic or scripted spawning needs verification.",
                    }
                )
        quests.append(row)
    recipes = []
    for identifier, recipe in gameplay["recipes"].items():
        costs = {
            item: {"quantity": count, "sources": sources[item]}
            for item, count in recipe["cost"].items()
        }
        for item, acquisition in costs.items():
            if not acquisition["sources"]:
                issues.append(
                    {
                        "code": "no_direct_material_source",
                        "severity": "warning",
                        "id": identifier,
                        "item": item,
                        "detail": "No configured drop or shop; gathering or scripted rewards need verification.",
                    }
                )
        recipes.append({"id": identifier, **recipe, "acquisition": costs})
    sets = []
    playable = [
        model["id"]
        for model in content["templates"]["classes"]
        if model.get("playable")
    ]
    for identifier, definition in gameplay.get("equipment_sets", {}).items():
        pieces = [row for row in recipes if row.get("set_id") == identifier]
        slots_by_class = {
            class_id: sorted(
                {
                    row["slot"]
                    for row in pieces
                    if not row.get("classes") or class_id in row["classes"]
                }
            )
            for class_id in playable
        }
        for tier in definition["bonuses"]:
            if not any(len(slots) >= int(tier) for slots in slots_by_class.values()):
                issues.append(
                    {
                        "code": "unreachable_set_tier",
                        "severity": "warning",
                        "id": identifier,
                        "pieces": int(tier),
                    }
                )
        sets.append(
            {
                "id": identifier,
                **definition,
                "recipes": [row["id"] for row in pieces],
                "slots_by_class": slots_by_class,
                "cumulative_bonuses": {
                    tier: {
                        stat: sum(
                            values.get(stat, 0)
                            for count, values in definition["bonuses"].items()
                            if int(count) <= int(tier)
                        )
                        for stat in sorted(
                            {
                                key
                                for values in definition["bonuses"].values()
                                for key in values
                            }
                        )
                    }
                    for tier in definition["bonuses"]
                },
            }
        )
    materials = [
        {
            "id": item,
            **definition,
            "sources": sources[item],
            "recipes": [row["id"] for row in recipes if item in row["cost"]],
            "upgrade_cost": any(
                cost["item"] == item for cost in gameplay["rare_costs"]
            ),
        }
        for item, definition in gameplay["materials"].items()
    ]
    return {
        "counts": {
            "maps": len(maps),
            "species": len(mobs),
            "direct_spawns": sum(map(len, placements.values())),
            "npc_ids": len(npcs),
            "quests": len(quests),
            "achievements": len(content["achievements"]),
            "materials": len(materials),
            "recipes": len(recipes),
            "equipment_sets": len(sets),
        },
        "quests": quests,
        "narrative_sources": narrative_inventory(maps, content),
        "entities": entities,
        "npcs": dict(npcs),
        "materials": materials,
        "equipment": recipes,
        "equipment_sets": sets,
        "issues": issues,
    }


def narrative_inventory(maps, content):
    return {
        "facts": content.get("narrative", {}).get("facts", {}),
        "npc_profiles": [
            {"map": key, "site": site["id"], "profile": site["rp_profile"]}
            for key, definition in maps.items()
            for site in definition.get("sites", [])
            if "rp_profile" in site
        ],
        "faction_relations": maps.get("clearing", {}).get("faction_relations", {}),
        "local_production": {
            key: definition["local_economy"]
            for key, definition in maps.items()
            if "local_economy" in definition
        },
    }


def audit(directory, exported):
    directory, exported = Path(directory).resolve(), Path(exported).resolve()
    parity = {}
    for name in CATALOG_NAMES:
        parity[name] = json.loads(
            (directory / name).read_text(encoding="utf-8")
        ) == json.loads((exported / name).read_text(encoding="utf-8"))
    # Project performs normalizations in memory and may recover its own transaction.
    # Work on a private copy, preserving both authored files and the game export.
    with tempfile.TemporaryDirectory(prefix="rpg-builder-audit-") as folder:
        copied = Path(folder) / "project"
        shutil.copytree(directory, copied)
        project = Project(copied)
        project.validate()
        result = inventory(project)
    return {"project_valid": True, "export_matches": parity, **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=ROOT / "projects/authored")
    parser.add_argument("--exported", type=Path, default=ROOT / "jeuxRPG/maps")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.project, args.exported)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                key: report[key]
                for key in ("project_valid", "export_matches", "counts", "issues")
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
