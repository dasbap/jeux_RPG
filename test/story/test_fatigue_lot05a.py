import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from jeuxRPG.multiplayer import fatigue, progression, tactics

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
        self.status = status


@pytest.fixture
def rules(monkeypatch):
    values = dict(fatigue.DEFAULT_RULES, enabled=True)
    monkeypatch.setattr(fatigue, "settings", lambda: values)
    return values


@pytest.fixture
def party(rules):
    result = {
        "characters": {
            "p": {
                "stats": {
                    "hp": {"max": 100, "current": 20},
                    "endurance": {"max": 10, "current": 10},
                },
                "energies": [
                    {"type": kind, "max": 100, "current": 20, "regen": 0.1}
                    for kind in ("Mana", "Aura", "Foie")
                ],
            },
        },
        "battle": None,
        "mobs": [],
        "ready": {"p": 0},
    }
    fatigue.tick(result, 0, 3, TIME, force=True)
    result["fatigue"]["p"]["current"] = 20
    return result


@pytest.mark.parametrize(
    "mode,expected_hp,expected_stamina,expected_mana,expected_faith",
    [
        ("idle", 21, 21, 22, 20),
        ("rest", 35, 30, 22, 20),
        ("meditation", 21, 24, 30, 20),
        ("prayer", 21, 22, 20, 80),
        ("movement", 21, 20, 21, 20),
        ("combat", 21, 20, 21, 20),
    ],
)
def test_approved_recovery_rates_after_one_real_minute(
    party, mode, expected_hp, expected_stamina, expected_mana, expected_faith
):
    if mode == "movement":
        party["transit"] = {"mode": "walk"}
    elif mode == "combat":
        party["ready"]["p"] = 180
    else:
        party["fatigue"]["p"]["mode"] = mode
    fatigue.tick(party, 180, 3, TIME)
    data = party["characters"]["p"]
    assert data["stats"]["hp"]["current"] == expected_hp
    assert party["fatigue"]["p"]["current"] == pytest.approx(expected_stamina)
    assert [energy["current"] for energy in data["energies"]] == [
        expected_mana,
        expected_mana,
        expected_faith,
    ]
    assert data["stats"]["endurance"]["current"] == 10


def test_fractional_recovery_is_independent_of_poll_frequency(party):
    party["fatigue"]["p"]["mode"] = "rest"
    frequent = deepcopy(party)
    for now in range(3, 181, 3):
        fatigue.tick(frequent, now, 3, TIME)
    fatigue.tick(party, 180, 3, TIME)
    assert frequent["characters"] == party["characters"]
    assert frequent["fatigue"]["p"]["current"] == pytest.approx(
        party["fatigue"]["p"]["current"]
    )


def test_no_duplicate_recovery_at_same_timestamp(party):
    fatigue.tick(party, 180, 3, TIME)
    before = deepcopy(party)
    fatigue.tick(party, 180, 3, TIME, force=True)
    assert party == before


def test_dead_character_never_recovers_and_prayer_is_interrupted(party):
    party["fatigue"]["p"]["mode"] = "prayer"
    party["characters"]["p"]["stats"]["hp"]["current"] = 0
    before = deepcopy(party["characters"]["p"])
    fatigue.tick(party, 180, 3, TIME)
    assert party["characters"]["p"] == before
    assert party["fatigue"]["p"]["current"] == 20
    assert party["fatigue"]["p"]["mode"] == "idle"


def test_damage_interrupts_rest_before_granting_its_bonus(party):
    party["fatigue"]["p"]["mode"] = "rest"
    party["characters"]["p"]["stats"]["hp"]["current"] = 15
    fatigue.tick(party, 180, 3, TIME)
    assert party["fatigue"]["p"]["mode"] == "idle"
    assert party["characters"]["p"]["stats"]["hp"]["current"] == 16
    assert party["fatigue"]["p"]["current"] == pytest.approx(21)


def test_movement_cost_depends_on_actual_distance_not_number_of_reports(party):
    many = deepcopy(party)
    fatigue.walk(party, "p", 20, 0)
    for _ in range(200):
        fatigue.walk(many, "p", 0.1, 0)
    assert party["fatigue"]["p"]["current"] == pytest.approx(19)
    assert many["fatigue"]["p"]["current"] == pytest.approx(19)
    before = deepcopy(many)
    fatigue.walk(many, "p", 0, 0)
    assert many == before


def test_physical_costs_and_exhaustion_refusal_are_atomic(party):
    knight = SimpleNamespace(combat_profile={"attack_stat": "force"})
    mage = SimpleNamespace(combat_profile={"attack_stat": "intelligence"})
    physical = SimpleNamespace(DamageType=SimpleNamespace(name="PHYSICAL"))
    magical = SimpleNamespace(DamageType=SimpleNamespace(name="MAGICAL"))
    fatigue.spend_attack(party, "p", knight, None, 0, Refusal)
    fatigue.spend_attack(party, "p", knight, physical, 0, Refusal)
    assert party["fatigue"]["p"]["current"] == 12
    fatigue.spend_attack(party, "p", mage, None, 0, Refusal)
    fatigue.spend_attack(party, "p", mage, magical, 0, Refusal)
    assert party["fatigue"]["p"]["current"] == 12
    party["fatigue"]["p"]["current"] = 2
    before = deepcopy(party)
    with pytest.raises(Refusal) as failure:
        fatigue.spend_attack(party, "p", knight, None, 0, Refusal)
    assert failure.value.code == "stamina_empty"
    assert party == before


def test_tactical_action_cooldown_scales_with_remaining_stamina(party):
    tactics.schedule_action(party, "p", 10)
    factor = fatigue.duration_factor(party, "p")
    assert party["ready"]["p"] == pytest.approx(
        10 + progression.ACTION_SECONDS * progression.RATIO * factor
    )
    party["fatigue"]["p"]["current"] = party["fatigue"]["p"]["max"]
    tactics.schedule_action(party, "p", 20)
    assert party["ready"]["p"] == pytest.approx(
        20 + progression.ACTION_SECONDS * progression.RATIO
    )


def test_fatigue_curve_keeps_slow_movement_possible(party):
    for remaining, expected in ((100, 1), (50, 1.5), (0, 3)):
        party["fatigue"]["p"]["current"] = remaining
        assert fatigue.duration_factor(party, "p") == pytest.approx(expected)
        assert fatigue.speed_factor(party, "p") == pytest.approx(1 / expected)
    fatigue.walk(party, "p", 100, 0)
    assert party["fatigue"]["p"]["current"] == 0


def test_state_survives_roundtrip_and_capacity_increase_does_not_refill(party):
    restored = json.loads(json.dumps(party))
    restored["characters"]["p"]["stats"]["endurance"]["max"] = 12
    fatigue.tick(restored, 0, 3, TIME, force=True)
    assert restored["fatigue"]["p"]["max"] == 110
    assert restored["fatigue"]["p"]["current"] == 20
    assert fatigue.view(restored, "p")["type"] == "Stamina"


def test_mode_switch_accounts_only_for_elapsed_time(party):
    party["fatigue"]["p"]["mode"] = "rest"
    fatigue.tick(party, 90, 3, TIME, force=True)
    party["fatigue"]["p"]["mode"] = "meditation"
    fatigue.tick(party, 180, 3, TIME, force=True)
    assert party["fatigue"]["p"]["current"] == pytest.approx(27)
    assert party["characters"]["p"]["stats"]["hp"]["current"] == 28
    assert party["characters"]["p"]["energies"][0]["current"] == 26


def test_legacy_catalog_without_enabled_rules_is_not_changed(party, monkeypatch):
    monkeypatch.setattr(fatigue, "settings", lambda: None)
    before = deepcopy(party)
    assert not fatigue.tick(party, 180, 3, TIME)
    fatigue.walk(party, "p", 100, 180)
    assert fatigue.duration_factor(party, "p") == 1
    assert party == before
