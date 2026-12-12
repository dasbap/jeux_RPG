"""Personal encounters and reports; no remote, live NPC directory."""

from copy import deepcopy

from . import content


def profile(site):
    source = site.get("rp_profile", {})
    person = (
        site.get("interaction") != "inspect"
        or any(
            site.get(key) for key in ("bank", "lore_seller", "municipal_service", "inn")
        )
        or source.get("adventurer", False)
        or source.get("bard", False)
        or source.get("role") in ("aventurier", "adventurer", "barde", "bard")
    )
    return {
        "kind": "person" if person else "object",
        "role": "habitant",
        "social_class": "milieu non identifié",
        "important": any(
            quest["npc"] == site["id"] for quest in content.DATA["quests"]
        ),
        "persona": "",
        "stats": {},
        "adventurer": source.get("role") in ("aventurier", "adventurer"),
        "bard": source.get("role") in ("barde", "bard"),
        "affiliation": "",
        **deepcopy(source),
    }


def _book(party, player, create=False):
    if create:
        return party.setdefault("npc_notes", {}).setdefault(
            player, {"people": {}, "adventurers": {}, "bards": {}, "news": {}}
        )
    return party.get("npc_notes", {}).get(
        player, {"people": {}, "adventurers": {}, "bards": {}, "news": {}}
    )


def known_factions(party, player):
    return {
        affiliation
        for entry in _book(party, player)["people"].values()
        for affiliation in entry.get("known_affiliations", [entry.get("affiliation")])
        if affiliation
    }


def hear(party, player, report):
    if (
        not isinstance(report, dict)
        or not isinstance(report.get("id"), str)
        or not report["id"]
        or report.get("kind", "adventurer") not in ("adventurer", "bard")
    ):
        return
    book = _book(party, player, True)
    group = "bards" if report.get("kind") == "bard" else "adventurers"
    book.setdefault(group, {})[report["id"]] = {
        key: deepcopy(report.get(key, ""))
        for key in ("id", "name", "location", "affiliation")
    }
    news = book.setdefault("news", {})
    for item in report.get("news", []):
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("id"), str)
            or not item["id"]
            or item["id"] in news
            or not isinstance(item.get("message"), str)
            or not item["message"].strip()
            or item.get("audience") != "public"
        ):
            continue
        news[item["id"]] = {
            key: deepcopy(item.get(key))
            for key in (
                "id",
                "message",
                "source",
                "confidence",
                "at",
                "received_at",
                "audience",
            )
        }


def remember(party, player, site, place_id, place_name):
    identity = profile(site)
    if identity["kind"] != "person":
        return
    key = site["id"] if identity["important"] else f"role:{place_id}:{identity['role']}"
    people = _book(party, player, True)["people"]
    previous = people.get(key, {})
    seen = sorted(set(previous.get("seen", [])) | {site["id"]})
    stats = deepcopy(previous.get("stats", {}))
    for name, value in identity["stats"].items():
        low, high = stats.get(name, [value, value])
        stats[name] = [min(low, value), max(high, value)]
    affiliations = set(
        previous.get("known_affiliations", [previous.get("affiliation")])
    )
    affiliations.add(identity["affiliation"])
    people[key] = {
        "id": key,
        "name": site["name"]
        if identity["important"]
        else identity.get("collective_name", identity["role"].capitalize()),
        "place_id": place_id,
        "place": place_name,
        "role": identity["role"],
        "social_class": identity["social_class"],
        "important": identity["important"],
        "seen": seen,
        "count": len(seen),
        "stats": stats,
        "affiliation": identity["affiliation"],
        "known_affiliations": sorted(filter(None, affiliations)),
    }
    if identity["adventurer"] or identity["bard"]:
        hear(
            party,
            player,
            {
                "id": site["id"],
                "name": site["name"],
                "location": place_name,
                "affiliation": identity["affiliation"],
                "kind": "bard" if identity["bard"] else "adventurer",
                "news": site.get("news", []),
            },
        )


def observe_fields(party):
    from . import fields, lighting, tactics

    battle = party.get("battle")
    if not battle or not party.get("field_map"):
        return
    definition = fields.MAPS[party["field_map"]]
    place_id = definition.get("settlement", party["field_map"])
    place_name = fields.MAPS.get(place_id, definition)["name"].split(" · ", 1)[0]
    for player, unit in battle["players"].items():
        if party["characters"][player]["stats"]["hp"]["current"] <= 0:
            continue
        for site in definition.get("sites", []):
            if lighting.can_see(party, definition, unit, site, tactics.PLAYER_VISION):
                remember(party, player, site, place_id, place_name)


def _services(party, player, npc):
    states = party.get("narrative_state", {}).get(player, {}).get("quests", {})
    return [
        {"id": quest["id"], "name": quest["name"]}
        for quest in content.DATA["quests"]
        if quest["npc"] == npc
        and any(
            states.get(key, {}).get("status") == "completed"
            for key in [quest["id"], *quest.get("previous_ids", [])]
        )
    ]


def view(party, player):
    saved = _book(party, player)
    people = []
    for recorded in saved["people"].values():
        entry = {
            key: deepcopy(value)
            for key, value in recorded.items()
            if key not in {"seen", "known_affiliations"}
        }
        entry.setdefault("id", "unknown")
        entry.setdefault("name", entry["id"])
        entry.setdefault("place", "Lieu inconnu")
        entry.setdefault("role", "habitant")
        entry.setdefault("important", False)
        services = (
            _services(party, player, entry["id"])
            if entry["important"] and entry["id"] != "unknown"
            else []
        )
        entry["completed_quests"] = services
        if entry["important"]:
            from . import social_memory

            relationship = social_memory.recognition(party, player, entry["id"])
            entry["trust"] = {
                "state": "trusted"
                if relationship.get("trusted")
                else "helped"
                if relationship.get("helped") or services
                else "known"
                if relationship.get("recognized")
                else "unknown",
                "services": len(services),
                "label": "Cette personne sait qu’elle peut compter sur moi."
                if relationship.get("trusted")
                else "Cette personne se souvient de l’aide apportée."
                if relationship.get("helped") or services
                else "Nous nous sommes déjà rencontrés."
                if relationship.get("recognized")
                else "La confiance de cette personne reste à établir.",
            }
        else:
            entry["trust"] = None
        people.append(entry)
    return {
        "people": sorted(people, key=lambda entry: (entry["place"], entry["name"])),
        "adventurers": sorted(
            deepcopy(list(saved["adventurers"].values())),
            key=lambda entry: entry["name"],
        ),
        "bards": sorted(
            deepcopy(list(saved.get("bards", {}).values())),
            key=lambda entry: entry["name"],
        ),
        "news": sorted(
            deepcopy(list(saved.get("news", {}).values())),
            key=lambda entry: (
                entry.get("received_at")
                if entry.get("received_at") is not None
                else entry.get("at")
                if entry.get("at") is not None
                else 0,
                entry["id"],
            ),
        ),
    }
