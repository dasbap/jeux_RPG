def _record(party, player, npc):
    return (
        party.setdefault("social_memory", {})
        .setdefault(player, {})
        .setdefault(npc, {"met": False, "services": []})
    )


def recognition(party, player, npc):
    saved = party.get("social_memory", {}).get(player, {}).get(npc, {})
    return {
        "recognized": saved.get("met", False),
        "helped": bool(saved.get("services")),
    }


def meet(party, player, npc):
    _record(party, player, npc)["met"] = True


def service(party, player, npc, quest):
    record = _record(party, player, npc)
    record["met"] = True
    if quest not in record["services"]:
        record["services"].append(quest)


def recognize_person(party, player, npc):
    from . import fields, npc_notes

    for site in fields.MAPS.get(party.get("field_map"), {}).get("sites", []):
        if site["id"] == npc:
            profile = npc_notes.profile(site)
            if profile["kind"] == "person" and profile["important"]:
                previous = recognition(party, player, npc)
                meet(party, player, npc)
                return previous
            break
    return None


def greeting(previous, text):
    if not previous or not previous["recognized"]:
        return text
    if previous["helped"]:
        return "Je me souviens de votre aide. " + text
    return "Nous nous sommes déjà rencontrés. " + text
