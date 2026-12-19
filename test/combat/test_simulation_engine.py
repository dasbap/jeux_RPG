import json
import types
from copy import deepcopy
from dataclasses import fields as dataclass_fields
from dataclasses import is_dataclass
from enum import Enum

import pytest

from jeuxRPG.multiplayer import fields, forge, map_building, tutorial
from jeuxRPG.multiplayer.simulation_contracts import SimulationState, TickContext
from jeuxRPG.multiplayer.simulation_engine import SimulationEngine
from jeuxRPG.multiplayer.simulation_rng import SimulationRNG


def battle_party():
    party = tutorial.new_party(
        [{"id": "player-1", "name": "Test", "class_name": "Knight"}]
    )
    tutorial.migrate(party, 0)
    tutorial.spawn(party, 0, lambda: 0.0, [], origin="explore")
    return party


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def test_extracted_engine_matches_the_legacy_tick_and_random_stream():
    legacy_party = battle_party()
    extracted_party = deepcopy(legacy_party)
    legacy_rng = SimulationRNG.from_state(None, "parity-session")
    extracted_rng = SimulationRNG.from_state(None, "parity-session")

    legacy_messages = tutorial.advance(legacy_party, 0.6, legacy_rng)
    state = SimulationState(
        session_id="parity-session",
        revision=0,
        tick=0,
        game_time=0.0,
        data={"party": extracted_party},
    )
    transition = SimulationEngine().advance(
        state,
        TickContext(
            tick=1,
            game_time=0.6,
            delta=0.6,
            random_source=extracted_rng,
        ),
    )

    assert canonical(transition.state.data["party"]) == canonical(legacy_party)
    assert transition.messages == tuple(legacy_messages)
    assert extracted_rng.export_state() == legacy_rng.export_state()
    assert transition.state.revision == state.revision
    assert transition.state.tick == 1
    assert transition.state.game_time == 0.6


def _wide_party(player_id, class_name):
    party = tutorial.new_party(
        [{"id": player_id, "name": player_id, "class_name": class_name}]
    )
    tutorial.migrate(party, 0)
    tutorial.spawn(party, 0, lambda: 0.5, [], origin="explore")
    party["field_mode"] = True
    party["inventory"][player_id] = {"potion": 2, "wood": 3}
    equipment_recipe = next(
        (
            recipe
            for recipe, definition in forge.RECIPES.items()
            if definition.get("slot") == "weapon"
        ),
        next(iter(forge.RECIPES)),
    )
    equipment_slot = forge.RECIPES[equipment_recipe]["slot"]
    party["equipment"][player_id] = {equipment_slot: forge.piece(equipment_recipe)}
    packed = party["characters"][player_id]
    packed["cooldowns"] = dict.fromkeys(packed["cooldowns"], 0.6)
    actor = tutorial.unpack(packed)
    actor.hp.current_value = max(1, actor.hp.value - 5)
    party["characters"][player_id] = tutorial.pack(actor)
    unit = party["battle"]["players"][player_id]
    mob = map_building.create_mob(
        {"clearing": {"level": 1}},
        "clearing",
        {"mob_id": "goblin", "level": 1},
        0,
    )
    mob.update(
        combat_id=f"wide-mob-{player_id}",
        position=[unit["position"][0] + 1, unit["position"][1]],
        hostile=True,
        next_attack=0,
        next_move=0,
        calling_until=None,
        needs_call=False,
        alerted=False,
        last_known=None,
        windup_until=None,
        previous_distance=None,
        search_until=None,
        known_dead=[],
        state="chase",
        target=player_id,
    )
    party["mobs"] = [mob]
    party["mob"] = None
    return party


def _mutable_node_ids(value, seen=None, visited=None):
    seen = set() if seen is None else seen
    visited = set() if visited is None else visited
    if (
        value is None
        or isinstance(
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
        )
        or id(value) in visited
    ):
        return seen
    visited.add(id(value))
    if isinstance(value, dict):
        seen.add(id(value))
        for key, nested in value.items():
            _mutable_node_ids(key, seen, visited)
            _mutable_node_ids(nested, seen, visited)
    elif isinstance(value, (list, set)):
        seen.add(id(value))
        for nested in value:
            _mutable_node_ids(nested, seen, visited)
    elif isinstance(value, (tuple, frozenset)):
        for nested in value:
            _mutable_node_ids(nested, seen, visited)
    elif is_dataclass(value):
        parameters = getattr(type(value), "__dataclass_params__", None)
        if not (parameters and parameters.frozen):
            seen.add(id(value))
            for field in dataclass_fields(value):
                _mutable_node_ids(getattr(value, field.name), seen, visited)
    elif hasattr(value, "__dict__"):
        seen.add(id(value))
        for nested in vars(value).values():
            _mutable_node_ids(nested, seen, visited)
    else:
        slots = getattr(type(value), "__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        if slots:
            seen.add(id(value))
            for name in slots:
                if name not in ("__dict__", "__weakref__") and hasattr(value, name):
                    _mutable_node_ids(getattr(value, name), seen, visited)
    return seen


def test_engine_matches_reference_across_four_active_combat_sessions():
    classes = ("Knight", "Mage", "Archer", "Priest")
    engine = SimulationEngine()
    cases = []
    for index, class_name in enumerate(classes):
        session_id = f"wide-session-{index}"
        direct_party = _wide_party(f"wide-player-{index}", class_name)
        cases.append(
            {
                "index": index,
                "direct_party": direct_party,
                "engine_state": SimulationState(
                    session_id,
                    0,
                    0,
                    0.0,
                    {"party": deepcopy(direct_party)},
                ),
                "direct_rng": SimulationRNG.from_state(None, session_id),
                "engine_rng": SimulationRNG.from_state(None, session_id),
            }
        )

    for tick in range(1, 101):
        game_time = tick * 0.6
        for case in cases:
            direct_party = case["direct_party"]
            engine_state = case["engine_state"]
            if tick == 50 and case["index"] == 0:
                fields.enter(direct_party, "rosee", [44, 1], game_time)
                fields.enter(engine_state.data["party"], "rosee", [44, 1], game_time)

            direct_messages = tutorial.advance(
                direct_party, game_time, case["direct_rng"]
            )
            transition = engine.advance(
                engine_state,
                TickContext(tick, game_time, 0.6, case["engine_rng"]),
            )

            assert canonical(transition.state.data["party"]) == canonical(direct_party)
            assert transition.messages == tuple(direct_messages)
            assert (
                case["engine_rng"].export_state() == case["direct_rng"].export_state()
            )
            case["engine_state"] = transition.state

    for case in cases:
        assert case["engine_state"].tick == 100
        assert case["engine_state"].game_time == 60.0
        assert canonical(case["engine_state"].data["party"]) == canonical(
            case["direct_party"]
        )


def test_two_simulation_sessions_never_share_mutable_nodes_after_ticks():
    shared_party = _wide_party("shared-player", "Knight")
    states = [
        SimulationState(
            f"shared-session-{index}",
            0,
            0,
            0.0,
            {"party": shared_party},
        )
        for index in range(4)
    ]
    engine = SimulationEngine()
    transitions = [
        engine.advance(
            state,
            TickContext(
                1,
                0.6,
                0.6,
                SimulationRNG.from_state(None, state.session_id),
            ),
        )
        for state in states
    ]
    mutable_nodes = [
        _mutable_node_ids(transition.state.data) for transition in transitions
    ]

    for index, current in enumerate(mutable_nodes):
        for other in mutable_nodes[index + 1 :]:
            assert current.isdisjoint(other)


def test_extracted_engine_rejects_non_monotonic_ticks_and_time():
    state = SimulationState("parity-session", 4, 4, 10.0, {"party": battle_party()})
    engine = SimulationEngine()

    with pytest.raises(ValueError, match="tick"):
        engine.advance(state, TickContext(4, 10.0, 0.0, lambda: 0.5))

    with pytest.raises(ValueError, match="horloge"):
        engine.advance(state, TickContext(5, 9.0, 0.0, lambda: 0.5))


def test_extracted_engine_rejects_a_missing_party():
    state = SimulationState("parity-session", 0, 0, 0.0, {})

    with pytest.raises(ValueError, match="groupe"):
        SimulationEngine().advance(
            state,
            TickContext(1, 0.1, 0.1, lambda: 0.5),
        )


class DeterministicRules:
    def execute(self, party, player_id, action, params, now, error, random):
        party["counter"] = party.get("counter", 0) + 1
        party["last_command"] = [player_id, action, params, now, random()]
        return ["command applied"], False

    def advance(self, party, now, random):
        party["counter"] = party.get("counter", 0) + 1
        party["last_tick"] = [now, random()]
        return ["tick applied"]


def test_engine_injects_rules_and_keeps_input_state_isolated(monkeypatch):
    original = {"party": {"counter": 0}, "metadata": {"owner": "host"}}
    state = SimulationState("isolated-session", 2, 2, 4.0, original)
    engine = SimulationEngine(DeterministicRules())

    def forbidden_deepcopy(*args, **kwargs):
        raise AssertionError("SimulationEngine ne doit pas appeler deepcopy.")

    monkeypatch.setattr(
        "jeuxRPG.multiplayer.simulation_engine.deepcopy",
        forbidden_deepcopy,
        raising=False,
    )

    transition = engine.advance(
        state,
        TickContext(3, 5.0, 1.0, lambda: 0.25),
    )

    assert original == {"party": {"counter": 0}, "metadata": {"owner": "host"}}
    assert transition.state.data["party"]["counter"] == 1
    assert transition.state.data["metadata"] == {"owner": "host"}
    assert transition.state.data["metadata"] is not original["metadata"]
    transition.state.data["metadata"]["owner"] = "client"
    assert original["metadata"]["owner"] == "host"
    assert transition.messages == ("tick applied",)


def test_engine_command_uses_injected_rules_and_rejects_mismatched_tick():
    from jeuxRPG.multiplayer.simulation_contracts import Command

    original = {"party": {"counter": 0}}
    state = SimulationState("command-session", 2, 2, 4.0, original)
    engine = SimulationEngine(DeterministicRules())

    transition = engine.execute_command(
        state,
        Command("cmd-1", "player-1", "interact", {"target": "npc"}),
        TickContext(2, 4.0, 0.0, lambda: 0.5),
        ValueError,
    )

    assert original["party"]["counter"] == 0
    assert transition.state.data["party"]["counter"] == 1
    assert transition.messages == ("command applied",)

    with pytest.raises(ValueError, match="tick de commande"):
        engine.execute_command(
            state,
            Command("cmd-2", "player-1", "interact", {}),
            TickContext(3, 4.0, 0.0, lambda: 0.5),
            ValueError,
        )


def test_extracted_engine_replays_a_complete_tick_sequence():
    first = SimulationState(
        "sequence-session",
        0,
        0,
        0.0,
        {"party": battle_party()},
    )
    second = SimulationState(
        "sequence-session",
        0,
        0,
        0.0,
        {"party": battle_party()},
    )
    first_rng = SimulationRNG.from_state(None, "sequence-session")
    second_rng = SimulationRNG.from_state(None, "sequence-session")
    first_engine = SimulationEngine()
    second_engine = SimulationEngine()

    for tick in range(1, 13):
        first_transition = first_engine.advance(
            first,
            TickContext(tick, tick * 0.6, 0.6, first_rng),
        )
        second_transition = second_engine.advance(
            second,
            TickContext(tick, tick * 0.6, 0.6, second_rng),
        )

        assert canonical(first_transition.state.data) == canonical(
            second_transition.state.data
        )
        assert first_transition.messages == second_transition.messages
        assert first_rng.export_state() == second_rng.export_state()
        first = first_transition.state
        second = second_transition.state

    assert first.tick == second.tick == 12
    assert first.game_time == second.game_time
    assert first.game_time == pytest.approx(7.2)
