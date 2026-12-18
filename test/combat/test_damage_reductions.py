"""Damage contracts shared by skill previews and actual HP loss."""

import pytest
from test_advantage_damage import make_damage_skill

from jeuxRPG._class.character import Character
from jeuxRPG._class.res.advantage import Advantage
from jeuxRPG._class.res.character.alteration.alteration import Resistance
from jeuxRPG._class.res.character.stats.basic_stat import Endurance
from jeuxRPG._class.res.classType import DamageType


def test_resistance_accessor_and_equality_preserve_distinct_profiles():
    resistance = Advantage()
    resistance.add_resilience(DamageType.MAGIC)
    assert resistance.get_resilience() == [DamageType.MAGIC]
    assert resistance != Advantage()
    copy = Advantage()
    copy.resilience = [DamageType.MAGIC]
    assert resistance == copy
    copy.get_resilience().clear()
    assert copy.resilience == [DamageType.MAGIC]
    assert resistance != object()


@pytest.mark.parametrize("dtype", list(DamageType))
def test_object_and_mapping_advantages_produce_identical_damage(dtype):
    caster = Character.create("Mage", "caster", "Caster")
    target = Character.create("Knight", "target", "Target")
    target.hp.value = target.hp.current_value = 1000
    advantage = target.class_table["advantage"]
    skill = make_damage_skill("Probe", 100, dtype)
    object_damage = skill.get_true_damage(caster, target)
    target.class_table["advantage"] = {
        "weakness": advantage.weakness,
        "resilience": advantage.resilience,
    }
    assert skill.get_true_damage(caster, target) == object_damage


def test_endurance_buff_reduces_damage_and_expiration_restores_it():
    caster = Character.create("Mage", "caster", "Caster")
    target = Character.create("Knight", "target", "Target")
    target.hp.value = target.hp.current_value = 1000
    skill = make_damage_skill("Probe", 100, DamageType.MAGIC)
    baseline = skill.get_true_damage(caster, target)
    success, _, _ = target.buff_stat(caster, "Fortify", Endurance, 150, 1)
    assert success
    assert skill.get_true_damage(caster, target) < baseline
    target._update_status()
    assert skill.get_true_damage(caster, target) == baseline


@pytest.mark.parametrize("endurance", [0, 150, 1000])
def test_endurance_and_flat_percentage_reductions_stack_without_healing(endurance):
    caster = Character.create("Mage", "caster", "Caster")
    target = Character.create("Knight", "target", "Target")
    target.hp.value = target.hp.current_value = 1000
    target.endurance.current_value = endurance
    target.status["alteration"]["Damage"]["Reduction"] = {
        "+": [10],
        "-": [2],
        "%": [0.5],
    }
    target.lose_hp(caster, 100)
    assert 0 < 1000 - target.hp.current_value <= 46
    target.status["alteration"]["Damage"]["Reduction"]["+"] = [1000]
    before = target.hp.current_value
    target.lose_hp(caster, 100)
    assert target.hp.current_value == before


def test_temporary_protection_reduces_damage_and_expires():
    caster = Character.create("Mage", "caster", "Caster")
    target = Character.create("Knight", "target", "Target")
    target.hp.value = target.hp.current_value = 1000
    target.endurance.current_value = 0
    protection = Resistance("Shield", caster, 10, 1, target)
    target.status["alteration"]["Damage"]["Reduction"]["+"].append(protection)
    target.lose_hp(caster, 100)
    protected = 1000 - target.hp.current_value
    target._update_status()
    assert not target.have_reduction()
    before = target.hp.current_value
    target.lose_hp(caster, 100)
    assert before - target.hp.current_value > protected


@pytest.mark.parametrize("endurance", [0, 150, 1000])
@pytest.mark.parametrize("dtype", list(DamageType))
def test_damage_preview_matches_actual_loss_after_all_reductions(endurance, dtype):
    caster = Character.create("Mage", "caster", "Caster")
    target = Character.create("Knight", "target", "Target")
    target.hp.value = target.hp.current_value = 1000
    target.endurance.current_value = endurance
    target.status["alteration"]["Damage"]["Reduction"] = {
        "+": [5],
        "-": [2],
        "%": [0.8],
    }
    skill = make_damage_skill("Probe", 100, dtype)
    predicted = skill.get_true_damage(caster, target)
    assert target.hp.current_value == 1000
    result = skill.execute(caster, target)
    assert result["effects"]["true_damage"] == predicted
    assert 1000 - target.hp.current_value == predicted
