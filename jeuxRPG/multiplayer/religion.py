import math
import re

SECTIONS = ("deities", "churches", "worship_sites")


def catalogues():
    from .content import gameplay

    data = gameplay()
    return {key: data.get(key, {}) for key in SECTIONS}


def identifier(value):
    return (
        isinstance(value, str) and re.fullmatch(r"[a-z0-9_]{1,64}", value) is not None
    )


def number(value, lower, upper, integer=False):
    return (
        type(value) in ((int,) if integer else (int, float))
        and lower <= value <= upper
        and math.isfinite(value)
    )


def validate(data):
    deities, churches, sites = (data.get(key, {}) for key in SECTIONS)
    expected = (
        {"name", "description"},
        {
            "name",
            "description",
            "deity",
            "prayer_multiplier",
            "allegiance_multiplier",
            "member_capacity_bonus",
            "service_capacity_bonus",
            "renown",
            "renown_capacity_factor",
        },
        {"name", "church", "map", "site"},
    )
    for key, values, fields in zip(
        SECTIONS, (deities, churches, sites), expected, strict=True
    ):
        if not isinstance(values, dict) or len(values) > 200:
            raise ValueError(f"{key} : catalogue religieux invalide.")
        for item, value in values.items():
            if (
                not identifier(item)
                or not isinstance(value, dict)
                or set(value) != fields
                or not isinstance(value["name"], str)
                or not 1 <= len(value["name"].strip()) <= 100
                or (
                    "description" in value
                    and (
                        not isinstance(value["description"], str)
                        or not 1 <= len(value["description"].strip()) <= 2000
                    )
                )
            ):
                raise ValueError(
                    f"{key} : identifiant ou définition religieuse invalide."
                )
    for church in churches.values():
        if not identifier(church["deity"]) or church["deity"] not in deities:
            raise ValueError("Église : divinité inconnue.")
        if not (
            number(church["prayer_multiplier"], 1, 100)
            and number(church["allegiance_multiplier"], 1, 100)
            and 1 < church["prayer_multiplier"] < church["allegiance_multiplier"]
        ):
            raise ValueError(
                "Église : la prière sur place doit dépasser la prière individuelle, et l’allégeance doit dépasser la prière sur place."
            )
        if not all(
            number(church[key], 0, 100000, integer=True)
            for key in ("member_capacity_bonus", "service_capacity_bonus", "renown")
        ) or not number(church["renown_capacity_factor"], 0, 100):
            raise ValueError("Église : capacité de foi ou renommée invalide.")
        if church["service_capacity_bonus"] < church["member_capacity_bonus"]:
            raise ValueError(
                "Église : le bonus de service doit au moins égaler celui d’appartenance."
            )
    locations = set()
    for site in sites.values():
        if (
            not identifier(site["church"])
            or site["church"] not in churches
            or not all(
                isinstance(site[key], str) and 1 <= len(site[key]) <= 128
                for key in ("map", "site")
            )
        ):
            raise ValueError("Lieu de prière : Église, carte ou lieu invalide.")
        location = (site["map"], site["site"])
        if location in locations:
            raise ValueError("Un lieu de culte ne peut pas représenter deux Églises.")
        locations.add(location)


def validate_references(data, maps):
    validate(data)
    for site in data.get("worship_sites", {}).values():
        if not any(
            point["id"] == site["site"] and not point.get("owner")
            for point in maps.get(site["map"], {}).get("sites", [])
        ):
            raise ValueError(f"{site['name']} : lieu de prière absent de la carte.")


def record(party, player):
    return party["characters"][player].get("religion", {})


def state(party, player):
    return party["characters"][player].setdefault("religion", {})


def faith(party, player):
    return next(
        (
            energy
            for energy in party["characters"][player].get("energies", [])
            if energy["type"] == "Foie"
        ),
        None,
    )


def nearby_sites(party, player, data):
    if not data["worship_sites"] or party.get("transit") or party.get("journey"):
        return []
    if party.get("field_map") and party.get("battle"):
        from .fields import interactions

        map_id = party["field_map"]
        nearby = {site["id"] for site in interactions(party, player)}
    elif not party.get("battle"):
        from .world import map_for_point

        position = party.get("position")
        if not position:
            return []
        map_id = map_for_point(position)
        nearby = {position}
    else:
        return []
    return [
        {"id": key, **site}
        for key, site in data["worship_sites"].items()
        if site["map"] == map_id and site["site"] in nearby
    ]


def church_nearby(party, player, church, data):
    return any(site["church"] == church for site in nearby_sites(party, player, data))


def clear_prayer(party, player):
    record(party, player).pop("prayer", None)


def prayer_multiplier(party, player):
    personal = record(party, player)
    prayer = personal.get("prayer")
    if not prayer or not prayer.get("church"):
        return 1.0
    data = catalogues()
    church_id = prayer["church"]
    church = data["churches"].get(church_id)
    if (
        not church
        or prayer.get("deity") != church["deity"]
        or not church_nearby(party, player, church_id, data)
    ):
        return 1.0
    return (
        church["allegiance_multiplier"]
        if personal.get("membership") == church_id
        else church["prayer_multiplier"]
    )


def capacity_bonus(personal, data):
    service = personal.get("service")
    church = data["churches"].get(service or personal.get("membership"))
    if not church:
        return 0
    bonus = (
        church["service_capacity_bonus"] if service else church["member_capacity_bonus"]
    )
    return bonus + math.floor(church["renown"] * church["renown_capacity_factor"])


def sync_capacity(party, player):
    personal = record(party, player)
    if not personal:
        return False
    energy = faith(party, player)
    previous = personal.get("capacity_bonus", 0)
    if energy is None:
        if previous:
            personal["capacity_bonus"] = 0
        return bool(previous)
    bonus = capacity_bonus(personal, catalogues())
    if bonus == previous:
        return False
    energy["max"] = max(1, energy["max"] - previous + bonus)
    energy["current"] = min(energy["max"], energy["current"])
    personal["capacity_bonus"] = bonus
    fractions = party.get("fatigue", {}).get(player, {}).get("fractions", {})
    if energy["current"] >= energy["max"]:
        fractions.pop("Foie", None)
    return True


def assign_service(party, player, church_id, role, error):
    data = catalogues()
    if (
        not identifier(church_id)
        or church_id not in data["churches"]
        or not isinstance(role, str)
        or not 1 <= len(role.strip()) <= 100
    ):
        raise error("invalid_service", "Service religieux inconnu.", 409)
    current = record(party, player).get("service")
    if current and current != church_id:
        raise error("already_serving", "Vous servez déjà une autre Église.", 409)
    state(party, player).update(service=church_id, role=role.strip())
    sync_capacity(party, player)


def release_service(party, player):
    personal = record(party, player)
    personal.pop("service", None)
    personal.pop("role", None)
    sync_capacity(party, player)


def view(party, player):
    data = catalogues()
    if not data["deities"] and not data["churches"] and not record(party, player):
        return None
    personal = record(party, player)
    churches = data["churches"]
    local = {site["church"] for site in nearby_sites(party, player, data)}
    identifiers = local | {
        key
        for key in (personal.get("membership"), personal.get("service"))
        if key in churches
    }
    return {
        "deities": [
            {"id": key, "name": value["name"], "description": value["description"]}
            for key, value in data["deities"].items()
        ],
        "churches": [
            {
                "id": key,
                "name": value["name"],
                "description": value["description"],
                "deity": value["deity"],
                "nearby": key in local,
            }
            for key, value in churches.items()
            if key in identifiers
        ],
        "membership": personal.get("membership"),
        "service": personal.get("service"),
        "role": personal.get("role"),
        "prayer": personal.get("prayer"),
        "capacity_bonus": personal.get("capacity_bonus", 0),
    }


def command(party, player, params, now, error):
    from . import economy, fatigue

    operation, deity, church_id = (
        params.get(key) for key in ("operation", "deity", "church")
    )
    data = catalogues()
    if (
        not fatigue.settings()
        or not all(isinstance(value, str) for value in (operation, deity, church_id))
        or operation not in ("pray", "join", "leave")
    ):
        raise error("invalid_religion", "Choix religieux inconnu.", 409)
    if operation == "pray":
        if not identifier(deity) or deity not in data["deities"]:
            raise error("unknown_deity", "Cette divinité est inconnue.", 409)
    elif not church_id or deity:
        raise error("invalid_religion", "Choisissez une Église.", 409)
    personal = record(party, player)
    church = data["churches"].get(church_id) if church_id else None
    orphaned = (
        operation == "leave" and not church and personal.get("membership") == church_id
    )
    if (
        church_id
        and not orphaned
        and (
            not church
            or not church_nearby(party, player, church_id, data)
            or (operation == "pray" and church["deity"] != deity)
        )
    ):
        raise error("wrong_location", "Approchez-vous du lieu de culte concerné.", 409)
    reason = economy.lock_reason(party, player)
    unit = (party.get("battle") or {}).get("players", {}).get(player, {})
    moving = unit.get("route") or (
        any(unit.get("motion_axis", [])) and now < unit.get("motion_until", 0)
    )
    if (
        reason
        or moving
        or fatigue.threatened(party)
        or party.get("ready", {}).get(player, 0) > now
    ):
        raise error(
            "religion_unavailable",
            reason or "Vous devez être disponible et en sécurité.",
            409,
        )
    if operation == "join" and personal.get("membership"):
        raise error("already_member", "Vous appartenez déjà à une Église.", 409)
    if operation == "leave" and personal.get("membership") != church_id:
        raise error("not_member", "Vous n’appartenez pas à cette Église.", 409)
    if operation == "pray":
        fatigue.set_mode(party, player, "prayer", now, error)
        state(party, player)["prayer"] = {"deity": deity, "church": church_id or None}
        return [
            f"Vous adressez votre prière à {data['deities'][deity]['name']}."
        ], False
    fatigue.interrupt(party, player)
    if operation == "join":
        state(party, player)["membership"] = church_id
        message = f"Vous prêtez allégeance à {church['name']}."
    else:
        personal.pop("membership", None)
        message = (
            f"Vous quittez {church['name']}."
            if church
            else "Vous renoncez à votre ancienne allégeance."
        )
    sync_capacity(party, player)
    return [message], False
