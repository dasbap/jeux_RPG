from jeuxRPG.multiplayer import content, reputation


def test_reputation_never_falls_back_to_shared_legacy_quests(monkeypatch):
    monkeypatch.setattr(
        content,
        "DATA",
        {
            "quests": [
                {
                    "id": "private-service",
                    "npc": "mira",
                    "reward_renown": 7,
                }
            ]
        },
    )
    party = {
        "custom_quests": {"private-service": {"status": "completed", "progress": 1}},
        "narrative_state": {
            "alice": {
                "quests": {"private-service": {"status": "completed", "progress": 1}}
            },
            "bob": {"quests": {}},
        },
    }

    assert reputation.view(party, "alice") == {
        "points": 7,
        "known_services": [{"quest": "private-service", "npc": "mira", "points": 7}],
    }
    assert reputation.view(party, "bob") == {
        "points": 0,
        "known_services": [],
    }


def test_reputation_does_not_reintroduce_shared_legacy_quests(monkeypatch):
    monkeypatch.setattr(
        content,
        "DATA",
        {"quests": [{"id": "legacy", "npc": "mira", "reward_renown": 4}]},
    )
    party = {
        "custom_quests": {"legacy": {"status": "completed"}},
        "narrative_state": {
            "alice": {"quests": {}},
            "bob": {"quests": {}},
        },
    }

    assert reputation.view(party, "alice") == {
        "points": 0,
        "known_services": [],
    }
    assert reputation.view(party, "bob") == {
        "points": 0,
        "known_services": [],
    }
