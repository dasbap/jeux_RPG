import json
from copy import deepcopy
from pathlib import Path

import pytest

from jeuxRPG.multiplayer import content, npc_notes


def person(identifier, name, role="garde", important=False):
    return {
        "id": identifier,
        "name": name,
        "rp_profile": {
            "kind": "person",
            "role": role,
            "social_class": "milieu modeste",
            "important": important,
            "persona": "Protège les habitants et préfère désamorcer les conflits."
            if important
            else "",
            "stats": {"hp": 20, "force": 4},
        },
    }


def test_notebook_contains_only_met_people_and_groups_ordinary_roles_by_place():
    party = {"characters": {"p": {}}, "narrative_state": {"p": {"quests": {}}}}
    assert npc_notes.view(party, "p")["people"] == []
    for site in [
        person("g1", "Garde 1"),
        person("g2", "Garde 2"),
        person("g1", "Garde 1"),
    ]:
        npc_notes.remember(party, "p", site, "rosee", "Rosée")
    npc_notes.remember(
        party, "p", person("mira", "Mira", "capitaine", True), "rosee", "Rosée"
    )
    entries = npc_notes.view(party, "p")["people"]
    assert len(entries) == 2
    grouped = next(entry for entry in entries if not entry["important"])
    assert grouped["count"] == 2 and grouped["place"] == "Rosée"
    assert all(entry["id"] != "g3" for entry in entries)
    assert npc_notes.view(party, "q")["people"] == []


def test_quest_services_are_personal_and_trust_requires_an_explicit_grant(monkeypatch):
    data = deepcopy(content.DATA)
    data["quests"] = [{"id": "help", "name": "La patrouille", "npc": "mira"}]
    monkeypatch.setattr(content, "DATA", data)
    party = {
        "characters": {"p": {}},
        "narrative_state": {"p": {"quests": {"help": {"status": "completed"}}}},
    }
    npc_notes.remember(
        party, "p", person("mira", "Mira", "capitaine", True), "rosee", "Rosée"
    )
    entry = npc_notes.view(party, "p")["people"][0]
    assert entry["completed_quests"] == [{"id": "help", "name": "La patrouille"}]
    assert entry["trust"]["state"] == "helped" and entry["trust"]["services"] == 1
    assert "persona" not in entry, (
        "A notebook is not a view into an NPC's private motives"
    )


def test_heard_adventurer_location_stays_at_the_last_report_without_new_information():
    party = {"characters": {"p": {}}}
    npc_notes.hear(
        party,
        "p",
        {
            "id": "rusk",
            "name": "Rusk",
            "location": "Brume",
            "affiliation": "Éclaireurs",
        },
    )
    first = deepcopy(npc_notes.view(party, "p")["adventurers"])
    assert npc_notes.view(party, "p")["adventurers"] == first
    assert first[0]["location"] == "Brume"
    assert npc_notes.view(party, "q")["adventurers"] == []
    npc_notes.hear(
        party,
        "p",
        {
            "id": "rusk",
            "name": "Rusk",
            "location": "Rosée",
            "affiliation": "Éclaireurs",
        },
    )
    assert npc_notes.view(party, "p")["adventurers"][0]["location"] == "Rosée"


def test_objects_do_not_become_people_in_the_notebook():
    party = {"characters": {"p": {}}}
    npc_notes.remember(
        party,
        "p",
        {
            "id": "stone",
            "name": "Borne",
            "interaction": "inspect",
            "rp_profile": {"kind": "object"},
        },
        "forest",
        "Forêt",
    )
    assert npc_notes.view(party, "p")["people"] == []


def test_trust_is_granted_only_by_authored_story_milestones():
    root = Path(__file__).resolve().parents[2]
    expected = {
        "mira_hunt_1",
        "trois_silences",
        "prix_outil",
        "rusk_temoin",
        "ceux_qu_on_garde",
        "accord_vivants",
    }
    for path in (
        root / "projects/authored/content.json",
        root / "jeuxRPG/maps/content.json",
    ):
        data = json.loads(path.read_text(encoding="utf-8"))["content"]
        trust_quests = {
            quest["id"] for quest in data["quests"] if quest.get("trust") is True
        }
        assert trust_quests == expected, str(path)


def test_social_memory_distinguishes_recognition_and_services():
    import json

    from jeuxRPG.multiplayer import social_memory

    party = {}
    assert social_memory.recognition(party, "p", "mira") == {
        "recognized": False,
        "helped": False,
        "trusted": False,
    }
    social_memory.meet(party, "p", "mira")
    assert social_memory.recognition(party, "p", "mira") == {
        "recognized": True,
        "helped": False,
        "trusted": False,
    }
    social_memory.service(party, "p", "mira", "help")
    social_memory.service(party, "p", "mira", "help")
    assert not social_memory.recognition(party, "p", "mira")["trusted"]
    social_memory.service(party, "p", "mira", "trusted_service", trusted=True)
    restored = json.loads(json.dumps(party))
    assert restored["social_memory"]["p"]["mira"]["services"] == [
        "help",
        "trusted_service",
    ]
    assert social_memory.recognition(restored, "p", "mira")["helped"]
    assert social_memory.recognition(restored, "p", "mira")["trusted"]
    assert "compter sur vous" in social_memory.greeting(
        social_memory.recognition(restored, "p", "mira"), "Bonjour."
    )
    assert not social_memory.recognition(restored, "q", "mira")["recognized"]
    assert not social_memory.recognition(restored, "p", "other")["recognized"]


def test_faction_relations_are_directional_and_never_inferred():
    from jeuxRPG.multiplayer import faction_relations

    policy = {"guard": {"guild": "friendly"}, "guild": {"guard": "neutral"}}
    faction_relations.validate(policy)
    assert faction_relations.relation(policy, "guard", "guild") == "friendly"
    assert faction_relations.relation(policy, "guild", "guard") == "neutral"
    assert faction_relations.relation(policy, "guard", "unknown") is None
    assert faction_relations.relation(policy, "guard", "guard") == "same"


def test_faction_projection_only_mentions_previously_known_affiliations():
    from jeuxRPG.multiplayer import faction_relations

    party = {}
    guard = person("g", "Garde", important=True)
    guard["rp_profile"]["affiliation"] = "guard"
    guild = person("m", "Marchand", important=True)
    guild["rp_profile"]["affiliation"] = "guild"
    maps = {
        "clearing": {
            "faction_relations": {"guard": {"guild": "friendly", "secret": "hostile"}}
        }
    }
    assert faction_relations.local_relations(party, "p", guard, maps) == []
    npc_notes.remember(party, "p", guild, "rosee", "Rosée")
    assert faction_relations.local_relations(party, "p", guard, maps) == [
        {"faction": "guild", "relation": "friendly"}
    ]
    assert faction_relations.local_relations(party, "q", guard, maps) == []


def test_grouped_encounters_retain_each_discovered_faction():
    party = {}
    for identifier, affiliation in [("g1", "guard"), ("g2", "guild"), ("g3", "")]:
        site = person(identifier, identifier)
        site["rp_profile"]["affiliation"] = affiliation
        npc_notes.remember(party, "p", site, "rosee", "Rosée")

    assert len(npc_notes.view(party, "p")["people"]) == 1
    assert npc_notes.known_factions(party, "p") == {"guard", "guild"}
    assert npc_notes.known_factions(party, "q") == set()


def test_authored_faction_relationship_requires_a_local_discovery():
    import json
    from pathlib import Path

    from jeuxRPG.multiplayer import faction_relations

    path = Path(__file__).resolve().parents[2] / "jeuxRPG/maps/world.json"
    maps = json.loads(path.read_text(encoding="utf-8"))

    sites = {site["id"]: site for site in maps["rosee"]["sites"]}
    party = {}
    assert faction_relations.local_relations(party, "p", sites["mira"], maps) == []
    npc_notes.remember(party, "p", sites["guild_records_rosee"], "rosee", "Rosée")
    assert faction_relations.local_relations(party, "p", sites["mira"], maps) == [
        {"faction": "Guilde des aventuriers de Rosée", "relation": "neutral"}
    ]
    assert faction_relations.local_relations(party, "q", sites["mira"], maps) == []


def test_faction_configuration_rejects_an_unknown_destination():
    from jeuxRPG.multiplayer import faction_relations

    maps = {
        "clearing": {
            "sites": [{"rp_profile": {"affiliation": "Garde"}}],
            "faction_relations": {"Garde": {"Guilde": "neutral"}},
        }
    }
    with pytest.raises(ValueError, match="Guilde"):
        faction_relations.validate_references(maps)


def test_repeated_services_do_not_imply_npc_trust(monkeypatch):
    quests = [
        {"id": f"help_{index}", "name": "Service", "npc": "mira"} for index in range(3)
    ]
    monkeypatch.setattr(content, "DATA", {**content.DATA, "quests": quests})
    party = {
        "narrative_state": {
            "p": {"quests": {quest["id"]: {"status": "completed"} for quest in quests}}
        }
    }
    npc_notes.remember(
        party, "p", person("mira", "Mira", important=True), "rosee", "Rosée"
    )
    trust = npc_notes.view(party, "p")["people"][0]["trust"]
    assert trust["services"] == 3
    assert trust["state"] == "helped"
    assert trust["label"] == "Cette personne se souvient de l’aide apportée."


def test_ordinary_npc_does_not_reuse_or_record_personal_memory(monkeypatch):
    from jeuxRPG.multiplayer import fields, social_memory

    site = person("g1", "Garde")
    monkeypatch.setattr(fields, "MAPS", {"rosee": {"sites": [site]}})
    party = {"field_map": "rosee"}
    assert social_memory.recognize_person(party, "p", "g1") is None
    assert "social_memory" not in party
    social_memory.meet(party, "p", "g1")
    assert social_memory.recognize_person(party, "p", "g1") is None


def test_private_npc_notebook_is_not_in_shared_tutorial_view():
    from jeuxRPG.multiplayer import tutorial

    party = tutorial.new_party([{"id": "p", "name": "Alice", "class_name": "Knight"}])
    party["npc_notes"] = {
        "p": {"people": {"mira": {"name": "Mira"}}, "adventurers": {}},
        "q": {"people": {"rusk": {"name": "Rusk"}}, "adventurers": {}},
    }

    view = tutorial.view(party, "p", 0)
    assert "npc_notes" not in view
    assert view["npc_notebook"]["people"][0]["name"] == "Mira"
    assert view["npc_notebook"]["adventurers"] == []
    assert npc_notes.view(party, "q")["people"][0]["name"] == "Rusk"


def test_runtime_tick_activates_personal_npc_observation(monkeypatch):
    from jeuxRPG.multiplayer import fields, lighting, tutorial

    site = person("guild_contact", "Contact de guilde", important=True)
    site["rp_profile"]["affiliation"] = "guild"
    definition = deepcopy(fields.MAPS["clearing"])
    definition["sites"] = [site]
    monkeypatch.setitem(fields.MAPS, "clearing", definition)
    monkeypatch.setattr(lighting, "can_see", lambda *args, **kwargs: True)
    party = tutorial.new_party([{"id": "p", "name": "Alice", "class_name": "Knight"}])
    fields.start(party, 0)
    tutorial.advance(party, 1, lambda: 0.5)
    assert npc_notes.known_factions(party, "p") == {"guild"}
    assert npc_notes.view(party, "p")["people"][0]["name"] == "Contact de guilde"


def test_adventurer_and_bard_reports_are_kept_in_the_personal_notebook():
    assert npc_notes.profile(
        {"id": "bard", "name": "Barde", "rp_profile": {"role": "barde"}}
    )["bard"]
    assert npc_notes.profile(
        {"id": "traveller", "name": "Voyageur", "rp_profile": {"role": "aventurier"}}
    )["adventurer"]
    party = {"characters": {"p": {}}}
    npc_notes.hear(
        party,
        "p",
        {
            "id": "traveller",
            "name": "Voyageur",
            "location": "Brume",
            "news": [
                {
                    "id": "report-1",
                    "message": "La route est de nouveau praticable.",
                    "source": "adventurer",
                    "confidence": "reported",
                    "audience": "public",
                    "at": 10,
                    "received_at": 20,
                },
                {
                    "id": "private-1",
                    "message": "Une quête secrète est en cours.",
                    "source": "adventurer",
                    "confidence": "reported",
                    "audience": "private",
                    "at": 11,
                    "received_at": 21,
                },
            ],
        },
    )
    npc_notes.hear(
        party,
        "p",
        {
            "id": "bard",
            "name": "Barde",
            "location": "Rosée",
            "kind": "bard",
            "news": [
                {
                    "id": "song-1",
                    "message": "Un exploit est chanté sur la place.",
                    "source": "bard",
                    "confidence": "reported",
                    "audience": "public",
                    "at": 30,
                    "received_at": 31,
                }
            ],
        },
    )
    reports = npc_notes.view(party, "p")["news"]
    assert {report["id"] for report in reports} == {"report-1", "song-1"}
    assert reports[1]["message"] == "Une caravane arrive."
    assert reports[1]["source"] == "caravan"
    assert reports[1]["confidence"] == "rumour"
    assert reports[1]["received_at"] == 120
    assert npc_notes.view(party, "q")["news"] == []


def test_discovered_faction_relations_survive_snapshot_restore_personally():
    from jeuxRPG.multiplayer import faction_relations
    from jeuxRPG.multiplayer.simulation_snapshot import decode_snapshot, encode_snapshot

    party = {"field_map": "clearing"}
    guild = person("guild-record", "Registre de guilde", important=True)
    guild["rp_profile"]["affiliation"] = "guild"
    npc_notes.remember(party, "p", guild, "rosee", "Rosée")
    guard = person("guard", "Garde", important=True)
    guard["rp_profile"]["affiliation"] = "guard"
    maps = {
        "clearing": {
            "faction_relations": {"guard": {"guild": "friendly"}},
        }
    }

    restored = decode_snapshot(
        encode_snapshot("faction-session", 4, 12.0, {"party": party}),
        expected_session_id="faction-session",
    )["state"]["party"]

    assert faction_relations.local_relations(restored, "p", guard, maps) == [
        {"faction": "guild", "relation": "friendly"}
    ]
    assert faction_relations.local_relations(restored, "q", guard, maps) == []


def test_reputation_is_personal_and_does_not_create_collective_faction_scores(
    monkeypatch,
):
    data = deepcopy(content.DATA)
    data["quests"] = [
        {"id": "alice-service", "npc": "mira", "reward_renown": 5},
        {"id": "bob-service", "npc": "rusk", "reward_renown": 3},
    ]
    monkeypatch.setattr(content, "DATA", data)
    party = {
        "narrative_state": {
            "p": {"quests": {"alice-service": {"status": "completed"}}},
            "q": {"quests": {"bob-service": {"status": "completed"}}},
        }
    }

    from jeuxRPG.multiplayer import reputation

    assert reputation.view(party, "p") == {
        "points": 5,
        "known_services": [{"quest": "alice-service", "npc": "mira", "points": 5}],
    }
    assert reputation.view(party, "q") == {
        "points": 3,
        "known_services": [{"quest": "bob-service", "npc": "rusk", "points": 3}],
    }
    assert "faction_reputation" not in party


def test_hear_ignores_malformed_reports_and_keeps_only_received_public_news():
    party = {"characters": {"p": {}, "q": {}}}
    npc_notes.hear(party, "p", None)
    npc_notes.hear(party, "p", {"name": "Rapport sans identifiant"})
    npc_notes.hear(
        party,
        "p",
        {
            "id": "rusk",
            "name": "Rusk",
            "kind": "adventurer",
            "news": [
                {
                    "id": "private",
                    "message": "Information réservée.",
                    "audience": "private",
                },
                {
                    "id": "missing-message",
                    "audience": "public",
                },
                {
                    "id": "blank-message",
                    "message": "   ",
                    "audience": "public",
                },
                {
                    "id": "public",
                    "message": "La route est libre.",
                    "source": "adventurer",
                    "confidence": "reported",
                    "at": 10,
                    "received_at": 20,
                    "audience": "public",
                },
            ],
        },
    )

    assert [item["id"] for item in npc_notes.view(party, "p")["news"]] == ["public"]
    assert npc_notes.view(party, "q")["news"] == []


def test_received_news_is_personal_and_restores_with_its_provenance():
    from jeuxRPG.multiplayer.simulation_snapshot import decode_snapshot, encode_snapshot

    party = {"characters": {"p": {}, "q": {}}}
    npc_notes.hear(
        party,
        "p",
        {
            "id": "bard",
            "name": "Barde",
            "kind": "bard",
            "news": [
                {
                    "id": "report",
                    "message": "Une caravane a atteint Brume.",
                    "source": "caravan",
                    "confidence": "rumour",
                    "at": 10,
                    "received_at": 25,
                    "audience": "public",
                }
            ],
        },
    )
    restored = decode_snapshot(
        encode_snapshot("news-session", 2, 30.0, {"party": party}),
        expected_session_id="news-session",
    )["state"]["party"]

    assert npc_notes.view(restored, "p")["news"] == [
        {
            "id": "report",
            "message": "Une caravane a atteint Brume.",
            "source": "caravan",
            "confidence": "rumour",
            "at": 10,
            "received_at": 25,
            "audience": "public",
        }
    ]
    assert npc_notes.view(restored, "q")["news"] == []


def test_news_receipts_are_idempotent_and_ordered_by_first_receipt():
    party = {"characters": {"p": {}, "q": {}}}
    npc_notes.hear(
        party,
        "p",
        {
            "id": "bard",
            "name": "Barde",
            "kind": "bard",
            "news": [
                {
                    "id": "later",
                    "message": "Une caravane arrive.",
                    "source": "caravan",
                    "confidence": "rumour",
                    "at": 90,
                    "received_at": 120,
                    "audience": "public",
                },
                {
                    "id": "earlier",
                    "message": "La route est libre.",
                    "source": "adventurer",
                    "confidence": "confirmed",
                    "at": 40,
                    "received_at": 60,
                    "audience": "public",
                },
            ],
        },
    )
    npc_notes.hear(
        party,
        "p",
        {
            "id": "bard",
            "name": "Barde",
            "kind": "bard",
            "news": [
                {
                    "id": "later",
                    "message": "Contenu remplacé par un doublon tardif.",
                    "source": "unknown",
                    "confidence": "confirmed",
                    "at": 90,
                    "received_at": 150,
                    "audience": "public",
                }
            ],
        },
    )

    reports = npc_notes.view(party, "p")["news"]
    assert [item["id"] for item in reports] == ["earlier", "later"]
    assert reports[1] == {
        "id": "later",
        "message": "Une caravane arrive.",
        "source": "caravan",
        "confidence": "rumour",
        "at": 90,
        "received_at": 120,
        "audience": "public",
    }
    assert npc_notes.view(party, "q")["news"] == []

