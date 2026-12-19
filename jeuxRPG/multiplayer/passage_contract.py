import re
from copy import deepcopy

PASSAGE_TYPES = {"physical", "door", "stairs", "tunnel", "boundary", "special"}
ACCESS_STATES = {"open", "blocked", "locked", "destroyed", "event"}


def passage_id(source, passage):
    identifier = passage.get("id")
    if identifier:
        return identifier
    position = passage.get("position", [])
    if len(position) == 2:
        return f"{source}:{position[0]}:{position[1]}"
    return f"{source}:invalid"


def passage_type(passage, definition=None):
    explicit = passage.get("type")
    if explicit is not None:
        return explicit
    if passage.get("fast_destination"):
        return "special"
    if passage.get("destination") is None:
        return "boundary"
    position = passage.get("position", [])
    if (
        definition
        and len(position) == 2
        and (
            position[0] in (0, definition["width"] - 1)
            or position[1] in (0, definition["height"] - 1)
        )
    ):
        return "boundary"
    return "physical"


def access_state(passage):
    access = passage.get("access", {})
    return access.get("state", "open") if isinstance(access, dict) else None


def validate_exit(maps, source, passage):
    identifier = passage.get("id")
    link_id = passage.get("link_id")
    if link_id is not None and (
        not isinstance(link_id, str)
        or not re.fullmatch(r"[a-zA-Z0-9_:-]{1,100}", link_id)
    ):
        raise ValueError(f"{source} : identifiant de liaison invalide.")
    if identifier is not None and (
        not isinstance(identifier, str)
        or not re.fullmatch(r"[a-zA-Z0-9_:-]{1,100}", identifier)
    ):
        raise ValueError(f"{source} : identifiant de passage invalide.")
    kind = passage_type(passage, maps[source])
    if not isinstance(kind, str) or kind not in PASSAGE_TYPES:
        raise ValueError(f"{source} : type de passage inconnu.")
    access = passage.get("access", {"state": "open"})
    if not isinstance(access, dict) or set(access) - {"state", "event_id"}:
        raise ValueError(f"{source} : conditions d’accès invalides.")
    state = access.get("state", "open")
    if not isinstance(state, str) or state not in ACCESS_STATES:
        raise ValueError(f"{source} : état d’accès inconnu.")
    event_id = access.get("event_id")
    if state == "event":
        if not isinstance(event_id, str) or not re.fullmatch(
            r"[a-z0-9_:-]{1,100}", event_id
        ):
            raise ValueError(f"{source} : identifiant d’événement requis.")
    elif event_id is not None:
        raise ValueError(f"{source} : événement inattendu pour cet accès.")
    if "type" in passage and kind == "boundary":
        position = passage.get("position", [])
        definition = maps[source]
        if position[0] not in (0, definition["width"] - 1) and position[1] not in (
            0,
            definition["height"] - 1,
        ):
            raise ValueError(
                f"{source} : une sortie de bord doit toucher le bord de la carte."
            )
    if passage.get("direction") not in (None, "one_way", "bidirectional"):
        raise ValueError(f"{source} : sens de circulation invalide.")
    if passage.get("direction") == "bidirectional":
        destination = passage.get("destination")
        reverse = maps.get(destination, {}).get("exits", []) if destination else []
        if not any(item.get("destination") == source for item in reverse):
            raise ValueError(
                f"{source} : le retour bidirectionnel doit être déclaré explicitement."
            )


def contract(maps, source, passage):
    destination = passage.get("destination")
    reverse = (
        maps.get(destination, {}).get("exits", [])
        if isinstance(destination, str)
        else []
    )
    bidirectional = any(item.get("destination") == source for item in reverse)
    return {
        "id": passage_id(source, passage),
        "type": passage_type(passage, maps[source]),
        "position": deepcopy(passage.get("position")),
        "destination": destination,
        "entry": deepcopy(passage.get("entry")),
        "access": deepcopy(passage.get("access", {"state": "open"})),
        "direction": "bidirectional" if bidirectional else "one_way",
    }


def access_message(party, passage):
    access = passage.get("access", {"state": "open"})
    state = access_state(passage) or "blocked"
    messages = {
        "blocked": "Ce passage est bloqué.",
        "locked": "Ce passage est verrouillé.",
        "destroyed": "Ce passage est détruit.",
    }
    if state in messages:
        return messages[state]
    if state == "event":
        flags = party.get("flags", {})
        if not isinstance(flags, dict) or flags.get(access.get("event_id")) is not True:
            return "Cet événement n’a pas encore débloqué le passage."
    return None


def route_contract(route):
    return {
        "id": route["id"],
        "type": "special",
        "position": None,
        "destination": route["to"],
        "entry": None,
        "access": deepcopy(route.get("access", {"state": "open"})),
        "direction": "bidirectional" if route.get("bidirectional", True) else "one_way",
    }
