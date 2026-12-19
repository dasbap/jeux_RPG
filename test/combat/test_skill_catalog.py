import types
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import is_dataclass
from enum import Enum

import pytest
from test_controller import project

from jeuxRPG._class.character import Character, CharacterMeta
from jeuxRPG.multiplayer import (
    content,
    map_building,
    mob_abilities,
    progression,
    skill_catalog,
    tactics,
    tutorial,
)


def definition():
    return {
        "id": "sentinelle",
        "name": "Sentinelle",
        "base_class": "Knight",
        "energy_capacity": 30,
        "stats": {
            "hp": {"base": 40, "growth": 8},
            "intelligence": {"base": 9, "growth": 3},
        },
        "skills": [
            {"skill_id": "native:Priest:Heal", "level": 1, "range": 0, "cost": 4},
            {"skill_id": "native:Goblin:Stab", "level": 2, "range": 1.5, "cost": 3},
            {
                "skill_id": "native:Necromancien:Low Skull",
                "level": 3,
                "range": 0,
                "cost": 5,
            },
        ],
    }


@pytest.fixture
def catalog(monkeypatch):
    data = deepcopy(content.DEFAULTS)
    data["classes"] = [definition()]
    data["skills"] = []
    monkeypatch.setattr(content, "DATA", data)
    old = CharacterMeta._classes.copy()
    skill_catalog.install(data, map_building.MOBS)
    tutorial.blueprint.cache_clear()
    yield data
    CharacterMeta._classes.clear()
    CharacterMeta._classes.update(old)
    tutorial.blueprint.cache_clear()


def test_human_class_has_level_stats_energies_and_reused_skills(catalog):
    actor = tutorial.blueprint("sentinelle", 3)
    assert actor.char_class == "sentinelle"
    assert actor.hp.value == 56
    assert actor.intelligence.value == 15
    assert set(actor.skills) == {"Heal", "Stab", "Low Skull"}
    assert actor.get_energie(actor.skills["Heal"].energie_target).value == 30
    assert actor.skills["Heal"].energie_cost == 4
    restored = tutorial.unpack(tutorial.pack(actor))
    assert set(restored.skills) == set(actor.skills)
    assert progression.attack_range(restored, restored.skills["Heal"]) == 0
    assert "Stab" not in tutorial.blueprint("sentinelle", 1).skills


def test_native_mob_skills_have_independent_cooldowns():
    native_name = next(iter(skill_catalog.builtins()))
    ability = {"native": native_name}
    first = mob_abilities.native_skill(ability)
    second = mob_abilities.native_skill(ability)

    first.current_cooldown = 5

    assert first is not second
    assert second.current_cooldown == 0
    assert first.effects is second.effects


def test_tutorial_unpack_clones_cached_blueprint_state(catalog):
    party = tutorial.new_party(
        [
            {"id": "blueprint-first", "name": "Premier", "class_name": "sentinelle"},
            {"id": "blueprint-second", "name": "Second", "class_name": "sentinelle"},
        ]
    )
    tutorial.migrate(party, 0)
    first = tutorial.unpack(party["characters"]["blueprint-first"])
    second = tutorial.unpack(party["characters"]["blueprint-second"])
    skill_name = next(iter(first.skills))

    first.hp.current_value -= 1
    first.skills[skill_name].current_cooldown = 7

    assert first.hp is not second.hp
    assert first.skills[skill_name] is not second.skills[skill_name]
    assert second.hp.current_value == second.hp.value
    assert second.skills[skill_name].current_cooldown == 0
    assert first.class_table is not second.class_table
    class_skill_name = next(iter(first.class_table["class_skills_dict"]["level 1"]))
    first_class_skill = first.class_table["class_skills_dict"]["level 1"][
        class_skill_name
    ]
    second_class_skill = second.class_table["class_skills_dict"]["level 1"][
        class_skill_name
    ]
    assert first_class_skill is not second_class_skill


def _mutable_object_ids(value, found=None, visited=None):
    found = set() if found is None else found
    visited = set() if visited is None else visited
    if value is None or isinstance(
        value,
        (
            str,
            bytes,
            int,
            float,
            bool,
            type,
            Enum,
            types.FunctionType,
            types.BuiltinFunctionType,
            types.MethodType,
            types.BuiltinMethodType,
        ),
    ):
        return found
    if id(value) in visited:
        return found
    visited.add(id(value))
    if isinstance(value, dict):
        found.add(id(value))
        for key, nested in value.items():
            _mutable_object_ids(key, found, visited)
            _mutable_object_ids(nested, found, visited)
        return found
    if isinstance(value, (list, set)):
        found.add(id(value))
        for nested in value:
            _mutable_object_ids(nested, found, visited)
        return found
    if isinstance(value, (tuple, frozenset)):
        for nested in value:
            _mutable_object_ids(nested, found, visited)
        return found
    parameters = getattr(type(value), "__dataclass_params__", None)
    if is_dataclass(value) and parameters and parameters.frozen:
        return found
    attributes = getattr(value, "__dict__", None)
    if attributes is not None:
        found.add(id(value))
        for nested in attributes.values():
            _mutable_object_ids(nested, found, visited)
        return found
    slots = getattr(type(value), "__slots__", ())
    if isinstance(slots, str):
        slots = (slots,)
    if slots:
        found.add(id(value))
        for name in slots:
            if name not in ("__dict__", "__weakref__") and hasattr(value, name):
                _mutable_object_ids(getattr(value, name), found, visited)
    return found


def _assert_clone_equivalent(left, right, seen=None):
    if left is right:
        return
    if type(left) in (str, bytes, int, float, bool, complex, type) or isinstance(
        left, Enum
    ):
        assert left == right
        return
    seen = set() if seen is None else seen
    pair = (id(left), id(right))
    if pair in seen:
        return
    seen.add(pair)
    if isinstance(left, dict):
        assert left.keys() == right.keys()
        for key in left:
            _assert_clone_equivalent(left[key], right[key], seen)
        return
    if isinstance(left, (list, tuple)):
        assert len(left) == len(right)
        for left_item, right_item in zip(left, right, strict=True):
            _assert_clone_equivalent(left_item, right_item, seen)
        return
    if isinstance(left, (set, frozenset)):
        assert left == right
        return
    left_attributes = getattr(left, "__dict__", None)
    right_attributes = getattr(right, "__dict__", None)
    if left_attributes is not None or right_attributes is not None:
        assert left_attributes is not None and right_attributes is not None
        _assert_clone_equivalent(left_attributes, right_attributes, seen)
        return
    slots = []
    for cls in type(left).__mro__:
        declared = cls.__dict__.get("__slots__", ())
        if isinstance(declared, str):
            declared = (declared,)
        slots.extend(declared)
    if slots:
        for name in slots:
            if name not in ("__dict__", "__weakref__") and hasattr(left, name):
                assert hasattr(right, name)
                _assert_clone_equivalent(
                    getattr(left, name), getattr(right, name), seen
                )
        return
    assert left == right


def test_blueprint_clone_matches_deepcopy_and_isolates_character_graph(catalog):
    model = tutorial._cached_blueprint("sentinelle", 3)
    cloned = tutorial._clone_blueprint(model)
    expected = deepcopy(model)

    assert tutorial.pack(cloned) == tutorial.pack(expected)
    assert _mutable_object_ids(cloned).isdisjoint(_mutable_object_ids(model))
    _assert_clone_equivalent(cloned.class_table, expected.class_table)
    assert cloned.combat_profile == expected.combat_profile
    assert cloned.status == expected.status
    assert cloned.class_table is not model.class_table
    assert cloned.combat_profile is not model.combat_profile
    assert cloned.status is not model.status
    assert cloned.energie is not model.energie
    assert all(
        left is not right
        for left, right in zip(cloned.energie, model.energie, strict=True)
    )
    for name in ("hp", "force", "endurance", "intelligence", "sagesse"):
        assert getattr(cloned, name) is not getattr(model, name)
    for name, skill in cloned.skills.items():
        source = model.skills[name]
        assert skill is not source
        assert skill.effects is not source.effects
    for level, skills in cloned.class_table["class_skills_dict"].items():
        for name, skill in skills.items():
            assert skill is not model.class_table["class_skills_dict"][level][name]

    cloned.hp.current_value -= 1
    skill_name = next(iter(cloned.skills))
    effect_name = next(iter(cloned.skills[skill_name].effects))
    cloned.skills[skill_name].effects[effect_name].value += 1
    assert model.hp.current_value == model.hp.value
    assert (
        model.skills[skill_name].effects[effect_name].value
        != cloned.skills[skill_name].effects[effect_name].value
    )

    model.hp.current_value -= 1
    model.skills[skill_name].effects[effect_name].value += 1
    assert cloned.hp.current_value == expected.hp.current_value - 1
    assert (
        cloned.skills[skill_name].effects[effect_name].value
        != model.skills[skill_name].effects[effect_name].value
    )


def test_blueprint_results_are_isolated_and_cache_is_deterministic(catalog):
    first = tutorial.blueprint("sentinelle", 3)
    expected = tutorial.pack(first)
    first.hp.current_value = 1
    first.skills[next(iter(first.skills))].current_cooldown = 9

    second = tutorial.blueprint("sentinelle", 3)

    assert second.hp.current_value == second.hp.value
    assert all(skill.current_cooldown == 0 for skill in second.skills.values())
    assert tutorial.pack(second) == expected


def test_blueprint_cache_key_tracks_class_tables_and_map_source(catalog, monkeypatch):
    tutorial.blueprint.cache_clear()
    first = tutorial.blueprint("sentinelle", 3)
    first_hp = first.hp.value
    initial_size = len(tutorial._BLUEPRINTS)

    catalog["classes"][0]["stats"]["hp"]["growth"] = 10
    skill_catalog.install(catalog, map_building.MOBS)
    second = tutorial.blueprint("sentinelle", 3)

    assert second.hp.value != first_hp
    assert len(tutorial._BLUEPRINTS) == initial_size + 1

    monkeypatch.setattr(map_building, "source", "/tmp/rpg-maps-a.json")
    tutorial.blueprint("sentinelle", 3)
    first_source_size = len(tutorial._BLUEPRINTS)
    monkeypatch.setattr(map_building, "source", "/tmp/rpg-maps-b.json")
    tutorial.blueprint("sentinelle", 3)

    assert len(tutorial._BLUEPRINTS) == first_source_size + 1


def test_blueprint_results_match_with_cache_disabled(catalog, monkeypatch):
    cached = tutorial.pack(tutorial.blueprint("sentinelle", 3))

    def build_without_cache(class_name, level):
        actor = progression.configure(
            Character.create(class_name, "blueprint", "Modèle")
        )
        if level > 1:
            actor.gain_exp(
                sum(progression.required(value) for value in range(1, level))
            )
        return actor

    monkeypatch.setattr(tutorial, "_cached_blueprint", build_without_cache)
    uncached = tutorial.pack(tutorial.blueprint("sentinelle", 3))

    assert uncached == cached


def test_blueprint_cache_uses_a_bounded_lru_policy(catalog):
    tutorial.blueprint.cache_clear()
    tutorial.blueprint("sentinelle", 1)
    tutorial.blueprint("sentinelle", 2)
    least_recent = tutorial._blueprint_key("sentinelle", 2)
    recently_used = tutorial._blueprint_key("sentinelle", 1)
    tutorial.blueprint("sentinelle", 1)

    for index in range(127):
        tutorial._store_blueprint(("cache-test", index, "version"), object())

    assert len(tutorial._BLUEPRINTS) == 128
    assert least_recent not in tutorial._BLUEPRINTS
    assert recently_used in tutorial._BLUEPRINTS
    tutorial.blueprint.cache_clear()


def test_blueprint_cache_is_safe_for_concurrent_reads(catalog):
    tutorial.blueprint.cache_clear()
    with ThreadPoolExecutor(max_workers=8) as executor:
        actors = list(
            executor.map(lambda _: tutorial.blueprint("sentinelle", 3), range(24))
        )

    assert len({id(actor) for actor in actors}) == len(actors)
    assert all(tutorial.pack(actor) == tutorial.pack(actors[0]) for actor in actors)
    assert len(tutorial._BLUEPRINTS) == 1


def test_zero_range_excludes_other_entities_even_on_same_cell(catalog):
    p = tutorial.new_party(
        [
            {"id": "p", "name": "Un", "class_name": "sentinelle"},
            {"id": "q", "name": "Deux", "class_name": "Knight"},
        ]
    )
    tutorial.migrate(p, 0)
    tutorial.spawn(p, 0, lambda: 0.5, [], origin="explore")
    actor = tutorial.unpack(p["characters"]["p"])
    other = tutorial.unpack(p["characters"]["q"])
    actor.hp.current_value -= 1
    other.hp.current_value -= 1
    skill = actor.skills["Heal"]
    assert tutorial.can_target(actor, skill, actor, None)
    assert not tutorial.can_target(actor, skill, other, None)
    p["battle"]["players"]["q"]["position"] = p["battle"]["players"]["p"]["position"][:]
    assert tactics.allowed(p, "p", "p", 0)
    assert not tactics.allowed(p, "p", "q", 0)


def test_custom_class_reuses_mob_and_shared_abilities(tmp_path):
    p = project(tmp_path)
    p.content["skills"] = [
        {
            "id": "restauration",
            "name": "Restauration",
            "type": "heal",
            "level": 1,
            "power": 8,
            "growth": 2,
            "cooldown": 3,
            "cast": 0.5,
            "range": 0,
            "duration": 2,
            "concentration": True,
        }
    ]
    p.mobs["goblin"]["abilities"] = [
        {
            "name": "Impact",
            "type": "damage",
            "level": 1,
            "power": 4,
            "growth": 1,
            "cooldown": 3,
            "cast": 0.2,
            "range": 2,
            "duration": 2,
        }
    ]
    p.content["classes"] = [
        {
            **definition(),
            "skills": [
                {"skill_id": "mob:goblin:Impact", "level": 1, "range": 2},
                {"skill_id": "skill:restauration", "level": 1, "range": 0},
            ],
        }
    ]
    p.save()
    available = skill_catalog.validate(p.content, p.mobs)
    assert (
        skill_catalog.make_skill(
            available["skill:restauration"], {"range": 0}
        ).can_target_others
        is False
    )
    assert skill_catalog.make_skill(available["mob:goblin:Impact"], {}).name == "Impact"
    p.rename("skills", "restauration", "restauration_2")
    assert p.content["classes"][0]["skills"][1]["skill_id"] == "skill:restauration_2"


def test_mob_can_use_native_human_damage(monkeypatch):
    mobs = deepcopy(map_building.MOBS)
    mobs["goblin"]["abilities"] = [
        {"skill_id": "native:Mage:Fire Ball", "level": 1, "range": 6, "cost": 1}
    ]
    skill_catalog.validate(content.DATA, mobs)
    monkeypatch.setattr(map_building, "MOBS", mobs)
    p = tutorial.new_party([{"id": "p", "name": "Test", "class_name": "Knight"}])
    tutorial.migrate(p, 0)
    tutorial.spawn(p, 0, lambda: 0.5, [], origin="explore")
    mob = map_building.create_mob(
        {"clearing": {"level": 1}}, "clearing", {"mob_id": "goblin", "level": 1}, 0
    )
    mob.update(position=[9, 4], next_attack=0)
    unit = p["battle"]["players"]["p"]
    unit["position"] = [9, 5]
    actors = {"p": tutorial.unpack(p["characters"]["p"])}
    preset = tactics.PRESETS[p["battle"]["preset"]]
    before = actors["p"].hp.current_value
    assert mob_abilities.advance(p, mob, "p", actors, {"p": unit}, preset, 0, [])
    assert mob_abilities.advance(p, mob, "p", actors, {"p": unit}, preset, 10, [])
    assert actors["p"].hp.current_value < before


@pytest.mark.parametrize("change", ["range", "missing", "duplicate", "reserved"])
def test_invalid_class_catalog_rejected(change):
    data = deepcopy(content.DEFAULTS)
    item = definition()
    if change == "range":
        item["skills"][0]["range"] = -1
    elif change == "missing":
        item["skills"][0]["skill_id"] = "missing"
    elif change == "duplicate":
        item["skills"].append(deepcopy(item["skills"][0]))
    else:
        item["id"] = "mage"
    data["classes"] = [item]
    with pytest.raises(ValueError):
        skill_catalog.validate(data, map_building.MOBS)


def test_imported_invocation_and_self_heal_execute(catalog):
    actor = deepcopy(tutorial.blueprint("sentinelle", 3))
    actor.hp.current_value -= 10
    assert actor.use_skill("Heal", actor)[0]
    assert actor.hp.current_value > actor.hp.value - 10
    assert actor.use_skill("Low Skull", actor)[0]
    assert actor.invocations.get_all()
    from jeuxRPG._class.sub_character.invocations.invocation import Invocation

    for invocation in actor.invocations.get_all():
        if invocation in Invocation.all_invocation:
            Invocation.all_invocation.remove(invocation)


def test_class_rename_keeps_old_saved_character_readable(tmp_path):
    p = project(tmp_path)
    p.content["classes"] = [definition()]
    p.rename("classes", "sentinelle", "sentinelle_2")
    assert p.content["classes"][0]["previous_ids"] == ["sentinelle"]
    old = CharacterMeta._classes.copy()
    try:
        skill_catalog.install(p.content, p.mobs)
        actor = Character.create("sentinelle", "p", "Test")
        assert actor.char_class == "sentinelle_2"
    finally:
        CharacterMeta._classes.clear()
        CharacterMeta._classes.update(old)


def test_fractional_stat_growth_matches_formula(catalog):
    catalog["classes"][0]["stats"]["hp"] = {"base": 40, "growth": 1.5}
    skill_catalog.install(catalog, map_building.MOBS)
    tutorial.blueprint.cache_clear()
    assert tutorial.blueprint("sentinelle", 4).hp.value == 44


def test_custom_class_is_listed_and_registerable_over_http(catalog, tmp_path):
    import threading

    from test_multiplayer import request

    from jeuxRPG.multiplayer.server import RPGServer
    from jeuxRPG.multiplayer.service import GameService

    game = GameService(tmp_path / "game.sqlite3")
    server = RPGServer(("127.0.0.1", 0), game, log_directory=tmp_path / ".logs")
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        status, available = request(server, "/api/classes")
        assert status == 200
        assert {"id": "sentinelle", "name": "Sentinelle"} in available
        status, registered = request(
            server,
            "/api/register",
            {"name": "Sentinelle test", "class_name": "sentinelle"},
        )
        assert status == 201
        assert registered["player"]["class_name"] == "sentinelle"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
        game.close()


def test_arbitrary_native_reference_cannot_bypass_catalog_validation():
    mobs = deepcopy(map_building.MOBS)
    mobs["goblin"]["abilities"] = [
        {
            "name": "Test",
            "type": "heal",
            "level": 1,
            "power": 2,
            "growth": 0,
            "cooldown": 1,
            "cast": 0,
            "range": 0,
            "native": "untrusted",
        }
    ]
    with pytest.raises(ValueError, match="skill_id"):
        skill_catalog.validate(content.DATA, mobs)


def test_imported_late_energy_is_not_duplicated_at_original_unlock_level(catalog):
    catalog["classes"][0]["skills"] = [
        {"skill_id": "native:Knight:Holy Strike", "level": 1, "range": 1.5, "cost": 5}
    ]
    skill_catalog.install(catalog, map_building.MOBS)
    tutorial.blueprint.cache_clear()
    actor = tutorial.blueprint("sentinelle", 21)
    target = actor.skills["Holy Strike"].energie_target
    assert sum(isinstance(energy, target) for energy in actor.energie) == 1
