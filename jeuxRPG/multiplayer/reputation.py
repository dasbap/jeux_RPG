"""Renown comes from acknowledged deeds, never from hidden combat statistics."""

from . import content

POLICY_VERSION = 1



def view(party, player):
    from . import narrative

    quests = narrative.state(party, player)["quests"]
    points, services = 0, []
    for quest in content.DATA["quests"]:
        identifiers = [quest["id"], *quest.get("previous_ids", [])]
        if not any(
            quests.get(key, {}).get("status") == "completed" for key in identifiers
        ):
            continue
        amount = quest.get("reward_renown", 1)
        points += amount
        services.append({"quest": quest["id"], "npc": quest["npc"], "points": amount})
    return {"points": points, "known_services": services}
