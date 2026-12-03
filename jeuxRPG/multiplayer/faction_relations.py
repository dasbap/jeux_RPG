RELATIONS = ("allied", "friendly", "neutral", "rival", "hostile")


def validate(policy):
    if not isinstance(policy, dict):
        raise ValueError("Relations entre factions invalides.")
    for source, targets in policy.items():
        if not isinstance(source, str) or not source or not isinstance(targets, dict):
            raise ValueError("Faction invalide.")
        for target, relation in targets.items():
            if not isinstance(target, str) or not target or target == source:
                raise ValueError("Faction destinataire invalide.")
            if relation not in RELATIONS:
                raise ValueError("Relation diplomatique inconnue.")


def relation(policy, source, target):
    if not source or not target:
        return None
    if source == target:
        return "same"
    return policy.get(source, {}).get(target)


def affiliation(site):
    return site.get("rp_profile", {}).get("affiliation", "")


def known_factions(party, player):
    from . import npc_notes

    return {
        entry["affiliation"]
        for entry in npc_notes.view(party, player)["people"]
        if entry.get("affiliation")
    }


def local_relations(party, player, site, maps):
    source = affiliation(site)
    if not source:
        return []
    policy = maps.get("clearing", {}).get("faction_relations", {})
    return [
        {"faction": target, "relation": status}
        for target in sorted(known_factions(party, player))
        if target != source
        and (status := relation(policy, source, target)) is not None
    ]
