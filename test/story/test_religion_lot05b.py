import json
from copy import deepcopy

import pytest

from jeuxRPG.multiplayer import economy, fatigue, religion

TIME = {
    "resource_interval_real": 1,
    "energy_regen_max": 1.5,
    "energy_regen_min": 0.2,
    "energy_regen_fraction": 0.1,
    "energy_regen_divisor": 10,
}


class Refusal(Exception):
    def __init__(self, code, message, status=409):
        super().__init__(message)
        self.code = code


@pytest.fixture
def catalogue(monkeypatch):
    def church(name, deity):
        return {
            "name": name,
            "description": "Un lieu de culte pour les essais.",
            "deity": deity,
            "prayer_multiplier": 2.0,
            "allegiance_multiplier": 3.0,
            "member_capacity_bonus": 10,
            "service_capacity_bonus": 20,
            "renown": 4,
            "renown_capacity_factor": 0.5,
        }

    data = {
        "deities": {
            "a": {"name": "Divinité A", "description": "Domaine A"},
            "b": {"name": "Divinité B", "description": "Domaine B"},
        },
        "churches": {"a": church("Église A", "a"), "b": church("Église B", "b")},
        "worship_sites": {
            "a": {"name": "Lieu A", "church": "a", "map": "map_a", "site": "site_a"},
            "b": {"name": "Lieu B", "church": "b", "map": "map_b", "site": "site_b"},
        },
    }
    monkeypatch.setattr(religion, "catalogues", lambda: data)
    monkeypatch.setattr(
        religion,
        "nearby_sites",
        lambda party, player, data: [
            {"id": key, **site}
            for key, site in data["worship_sites"].items()
            if party.get("position") == site["site"]
        ],
    )
    monkeypatch.setattr(economy, "lock_reason", lambda party, player: "")
    monkeypatch.setattr(
        fatigue, "settings", lambda: dict(fatigue.DEFAULT_RULES, enabled=True)
    )
    return data


@pytest.fixture
def party(catalogue):
    data = {
        "characters": {
            "p": {
                "stats": {
                    "hp": {"max": 100, "current": 80},
                    "endurance": {"max": 10, "current": 10},
                },
                "energies": [
                    {"type": kind, "max": 100, "current": 0, "regen": 0.1}
                    for kind in ("Foie", "Mana", "Aura")
                ],
            }
        },
        "position": "site_a",
        "battle": None,
        "mobs": [],
        "ready": {"p": 0},
    }
    fatigue.tick(data, 0, 3, TIME, force=True)
    return data


def choose(party, operation, church="", deity="", now=0):
    return religion.command(
        party,
        "p",
        {"operation": operation, "church": church, "deity": deity},
        now,
        Refusal,
    )


def test_catalogue_and_legacy_empty_catalogue(catalogue):
    religion.validate({})
    religion.validate(catalogue)
    maps = {
        "map_a": {"sites": [{"id": "site_a"}]},
        "map_b": {"sites": [{"id": "site_b"}]},
    }
    religion.validate_references(catalogue, maps)
    with pytest.raises(ValueError):
        religion.validate_references(catalogue, {})


@pytest.mark.parametrize(
    "field,value",
    [
        ("deity", "missing"),
        ("prayer_multiplier", 1),
        ("allegiance_multiplier", 2),
        ("renown", -1),
        ("member_capacity_bonus", True),
        ("service_capacity_bonus", 1),
    ],
)
def test_invalid_church_rules(catalogue, field, value):
    data = deepcopy(catalogue)
    data["churches"]["a"][field] = value
    with pytest.raises(ValueError):
        religion.validate(data)


def test_site_cannot_be_shared_by_two_churches(catalogue):
    catalogue["worship_sites"]["b"].update(map="map_a", site="site_a")
    with pytest.raises(ValueError):
        religion.validate(catalogue)


def test_individual_prayer_and_local_bonus(party):
    private, visitor, member = (deepcopy(party) for _ in range(3))
    choose(private, "pray", deity="a")
    choose(visitor, "pray", church="a", deity="a")
    choose(member, "join", church="a")
    choose(member, "pray", church="a", deity="a")
    for entry in (private, visitor, member):
        fatigue.tick(entry, 30, 3, TIME, force=True)
        assert [e["current"] for e in entry["characters"]["p"]["energies"][1:]] == [
            0,
            0,
        ]
    assert religion.faith(private, "p")["current"] == 10
    assert religion.faith(visitor, "p")["current"] == 20
    assert religion.faith(member, "p")["current"] == 33
    assert religion.record(member, "p")["membership"] == "a"


def test_membership_does_not_restrict_other_prayers(party):
    choose(party, "join", church="a")
    party["position"] = "site_b"
    choose(party, "pray", church="b", deity="b")
    assert religion.prayer_multiplier(party, "p") == 2
    assert religion.record(party, "p")["membership"] == "a"
    assert religion.record(party, "p")["prayer"] == {"deity": "b", "church": "b"}
    before = deepcopy(party)
    with pytest.raises(Refusal) as failure:
        choose(party, "join", church="b")
    assert failure.value.code == "already_member"
    assert party == before


def test_forged_remote_site_or_wrong_deity_never_gives_bonus(party):
    for church, deity in [("b", "b"), ("a", "b"), ("a", "unknown")]:
        before = deepcopy(party)
        with pytest.raises(Refusal):
            choose(party, "pray", church=church, deity=deity)
        assert party == before
    choose(party, "pray", church="a", deity="a")
    party["position"] = "elsewhere"
    assert religion.prayer_multiplier(party, "p") == 1


def test_capacity_bonus_is_idempotent_and_does_not_refill(party):
    energy = religion.faith(party, "p")
    energy["current"] = 20
    choose(party, "join", church="a")
    assert (energy["max"], energy["current"]) == (112, 20)
    for _ in range(3):
        assert not religion.sync_capacity(party, "p")
    energy["max"] += 5
    assert not religion.sync_capacity(party, "p")
    restored = json.loads(json.dumps(party))
    restored_energy = religion.faith(restored, "p")
    restored_energy["current"] = 115
    choose(restored, "leave", church="a")
    assert (restored_energy["max"], restored_energy["current"]) == (105, 105)


def test_service_is_independent_and_only_one_church_can_be_served(party):
    choose(party, "join", church="a")
    religion.assign_service(party, "p", "b", "Émissaire", Refusal)
    personal = religion.record(party, "p")
    assert personal["membership"] == "a"
    assert personal["service"] == "b"
    assert religion.faith(party, "p")["max"] == 122
    before = deepcopy(party)
    with pytest.raises(Refusal):
        religion.assign_service(party, "p", "a", "Saint", Refusal)
    assert party == before
    with pytest.raises(Refusal):
        choose(party, "serve", church="a")
    assert party == before
    religion.release_service(party, "p")
    assert religion.faith(party, "p")["max"] == 112
    assert "service" not in personal


def test_prayer_target_is_cleared_on_interruption(party):
    choose(party, "pray", church="a", deity="a")
    fatigue.interrupt(party, "p")
    assert "prayer" not in religion.record(party, "p")
    assert party["fatigue"]["p"]["mode"] == "idle"
    fatigue.tick(party, 30, 3, TIME, force=True)
    assert religion.faith(party, "p")["current"] == 0
    choose(party, "pray", church="a", deity="a", now=30)
    fatigue.set_mode(party, "p", "prayer", 30, Refusal)
    assert religion.prayer_multiplier(party, "p") == 1


def test_local_view_does_not_reveal_remote_churches_or_map_positions(party):
    projection = religion.view(party, "p")
    assert [item["id"] for item in projection["churches"]] == ["a"]
    assert all(
        "map" not in item and "site" not in item for item in projection["churches"]
    )
    assert {item["id"] for item in projection["deities"]} == {"a", "b"}


def test_player_without_faith_does_not_gain_new_energy_by_joining(party):
    party["characters"]["p"]["energies"] = []
    choose(party, "join", church="a")
    choose(party, "pray", church="a", deity="a")
    fatigue.tick(party, 30, 3, TIME, force=True)
    assert party["characters"]["p"]["energies"] == []


def test_orphaned_membership_can_be_released(party, catalogue):
    choose(party, "join", church="a")
    catalogue["churches"].pop("a")
    catalogue["worship_sites"].pop("a")
    party["position"] = "elsewhere"
    choose(party, "leave", church="a")
    assert "membership" not in religion.record(party, "p")
    assert religion.faith(party, "p")["max"] == 100
