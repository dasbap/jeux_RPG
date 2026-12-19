from copy import deepcopy
from types import SimpleNamespace

from audit_builder_content import inventory


def project():
    return SimpleNamespace(
        maps={
            "field": {
                "id": "field",
                "zone_id": "field",
                "spawns": [[1, 1]],
                "spawners": [{"position": [1, 1], "mob_id": "child"}],
                "sites": [{"id": "npc", "name": "Donneur", "position": [2, 2]}],
            }
        },
        mobs={
            "parent": {
                "name": "Parent",
                "class_name": "Goblin",
                "drops": [
                    {"item": "skin", "chance": 1, "min": 1, "max": 1, "attempts": 1},
                    {
                        "item": "unavailable",
                        "chance": 0,
                        "min": 1,
                        "max": 1,
                        "attempts": 1,
                    },
                ],
            },
            "child": {"name": "Enfant", "parent": "parent"},
        },
        content={
            "quests": [{"id": "hunt", "npc": "npc", "kind": "kill", "target": "child"}],
            "achievements": [],
            "economy": [{"id": "bought", "buy": 3, "sell": 1}],
            "templates": {"classes": [{"id": "Knight", "playable": True}]},
            "gameplay": {
                "materials": {
                    key: {"name": key} for key in ["skin", "bought", "unavailable"]
                },
                "recipes": {
                    "hat": {
                        "name": "Chapeau",
                        "slot": "head",
                        "cost": {"skin": 1, "bought": 1},
                    }
                },
                "equipment_sets": {},
                "rare_costs": [],
            },
        },
    )


def test_inventory_resolves_inherited_drops_and_shop_sources_without_mutation():
    p = project()
    before = deepcopy(p)
    result = inventory(p)
    materials = {row["id"]: row for row in result["materials"]}
    assert {row["mob"] for row in materials["skin"]["sources"]} == {"parent", "child"}
    assert materials["bought"]["sources"][0]["kind"] == "shop"
    assert materials["unavailable"]["sources"] == []
    assert result["counts"]["direct_spawns"] == 1
    assert result["quests"][0]["npc_placements"][0]["map"] == "field"
    assert result["issues"] == []
    assert p == before


def test_inventory_counts_distinct_equipment_slots_for_set_tiers():
    p = project()
    p.content["gameplay"]["recipes"]["hat"]["set_id"] = "armor"
    p.content["gameplay"]["recipes"]["another_hat"] = deepcopy(
        p.content["gameplay"]["recipes"]["hat"]
    )
    p.content["gameplay"]["equipment_sets"] = {
        "armor": {"name": "Armure", "bonuses": {"2": {"hp": 4}}}
    }
    result = inventory(p)
    assert result["equipment_sets"][0]["slots_by_class"]["Knight"] == ["head"]
    assert any(issue["code"] == "unreachable_set_tier" for issue in result["issues"])


def test_inventory_derives_its_narrative_sources_from_the_project():
    p = project()
    p.content["narrative"] = {"facts": {"vestige": {"name": "Vestige"}}}
    p.maps["field"]["sites"][0]["rp_profile"] = {"affiliation": "Garde"}
    p.maps["clearing"] = {
        "id": "clearing",
        "faction_relations": {"Garde": {"Guilde": "neutral"}},
    }
    result = inventory(p)["narrative_sources"]
    assert result["facts"] == p.content["narrative"]["facts"]
    assert result["npc_profiles"] == [
        {"map": "field", "site": "npc", "profile": {"affiliation": "Garde"}}
    ]
    assert result["faction_relations"]["Garde"]["Guilde"] == "neutral"
