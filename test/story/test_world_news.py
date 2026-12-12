import pytest

from jeuxRPG.multiplayer import world_news


def report(identifier, audience="public"):
    return {
        "id": identifier,
        "at": 10,
        "town": "rosee",
        "message": f"Rapport {identifier}",
        "source": "adventurer",
        "confidence": "reported",
        "audience": audience,
    }


def state_with_reports():
    return {
        "events": [],
        "news": {
            "rosee": [report("public-1"), report("private-1", "private")],
            "brume": [],
        },
        "merchant": {"town": "rosee"},
    }


def test_private_reports_are_rejected_at_publication():
    state = state_with_reports()
    with pytest.raises(ValueError, match="Rapport public invalide"):
        world_news.publish(state, "rosee", report("private-2", "private"))
    assert [item["id"] for item in world_news.local_reports(state, "rosee", 12)] == [
        "public-1"
    ]


def test_adventurer_and_bard_relays_deliver_only_public_news_once():
    state = state_with_reports()
    world_news.relay_depart(state, "adventurer", "rosee", 12)
    delivered = world_news.relay_arrive(state, "adventurer", "brume", 50, 12)

    assert [item["id"] for item in delivered] == ["public-1"]
    assert delivered[0]["origin"] == "rosee"
    assert delivered[0]["received_at"] == 50
    assert delivered[0]["carrier"] == "adventurer"
    assert delivered[0]["confidence"] == "reported"
    assert world_news.relay_arrive(state, "adventurer", "brume", 51, 12) == []
    assert [item["id"] for item in world_news.local_reports(state, "brume", 12)] == [
        "public-1"
    ]

    told = world_news.bard_tell(state, "rosee", 60, 12)
    assert [item["id"] for item in told] == ["bard:public-1"]
    assert told[0]["confidence"] == "reported"
    assert all(item["audience"] == "public" for item in told)


def test_caravan_relay_filters_private_news_and_preserves_provenance():
    state = state_with_reports()
    world_news.depart(state, 12)
    world_news.arrive(state, "brume", 75, 12)

    delivered = world_news.local_reports(state, "brume", 12)
    assert [item["id"] for item in delivered] == ["public-1"]
    assert delivered[0]["origin"] == "rosee"
    assert delivered[0]["received_at"] == 75
    assert delivered[0]["carrier"] == "caravan"
    assert delivered[0]["audience"] == "public"


def test_relay_keeps_rumours_as_rumours_and_does_not_upgrade_confidence():
    state = state_with_reports()
    rumour = report("rumour-1")
    rumour["confidence"] = "rumour"
    state["news"]["rosee"].append(rumour)

    world_news.relay_depart(state, "bard", "rosee", 12)
    delivered = world_news.relay_arrive(state, "bard", "brume", 90, 12)

    assert {item["id"]: item["confidence"] for item in delivered} == {
        "public-1": "reported",
        "rumour-1": "rumour",
    }


def test_news_retention_keeps_first_duplicate_and_orders_by_event_time():
    state = state_with_reports()
    older = report("older")
    older["at"] = 1
    middle = report("middle")
    middle["at"] = 2
    duplicate = report("duplicate")
    duplicate["at"] = 3
    replacement = report("duplicate")
    replacement["at"] = 4
    state["news"]["rosee"] = [older, middle, duplicate, replacement]

    retained = world_news.local_reports(state, "rosee", 2)

    assert [item["id"] for item in retained] == ["middle", "duplicate"]
    assert retained[-1]["at"] == 3
    assert retained[-1]["message"] == "Rapport duplicate"



def test_private_and_team_quest_news_never_leave_their_audience():
    state = state_with_reports()
    private_quest = report("private-quest", "private")
    private_quest["kind"] = "quest"
    team_quest = report("team-quest", "team")
    team_quest["kind"] = "quest"
    state["news"]["rosee"].extend([private_quest, team_quest])

    world_news.relay_depart(state, "adventurer", "rosee", 12)
    adventurer_news = world_news.relay_arrive(
        state, "adventurer", "brume", 50, 12
    )
    world_news.depart(state, 12)
    world_news.arrive(state, "brume", 60, 12)
    caravan_news = world_news.local_reports(state, "brume", 12)
    bard_news = world_news.bard_tell(state, "rosee", 70, 12)

    assert [item["id"] for item in adventurer_news] == ["public-1"]
    assert [item["id"] for item in caravan_news] == ["public-1"]
    assert [item["id"] for item in bard_news] == ["bard:public-1"]
    assert not any(
        item["id"] in {"private-quest", "team-quest"}
        for item in [
            *adventurer_news,
            *caravan_news,
            *bard_news,
            *world_news.local_reports(state, "rosee", 12),
        ]
    )
