import json
import random

from jeuxRPG.multiplayer import tutorial


def battle_party():
    party = tutorial.new_party(
        [{"id": "p", "name": "Test", "class_name": "Knight"}]
    )
    tutorial.migrate(party, 0)
    tutorial.spawn(party, 0, lambda: 0.0, [], origin="explore")
    return party


def advance(party, source, instants):
    for instant in instants:
        tutorial.advance(party, instant, source.random)


def canonical(party):
    return json.dumps(party, sort_keys=True, separators=(",", ":"), allow_nan=False)


def test_same_initial_state_commands_and_rng_produce_same_simulation_state():
    first = battle_party()
    second = battle_party()
    first_rng = random.Random(741)
    second_rng = random.Random(741)

    advance(first, first_rng, (0.6, 1.2, 1.8, 2.4, 3.0, 3.6))
    advance(second, second_rng, (0.6, 1.2, 1.8, 2.4, 3.0, 3.6))

    assert canonical(first) == canonical(second)
    assert first_rng.getstate() == second_rng.getstate()


def test_rng_state_and_json_snapshot_restore_the_same_tick_replay():
    uninterrupted = battle_party()
    resumed = battle_party()
    uninterrupted_rng = random.Random(9127)
    resumed_rng = random.Random(9127)
    first_ticks = (0.6, 1.2, 1.8)
    second_ticks = (2.4, 3.0, 3.6, 4.2, 4.8)

    advance(uninterrupted, uninterrupted_rng, first_ticks)
    advance(resumed, resumed_rng, first_ticks)

    snapshot = json.loads(canonical(resumed))
    restored_rng = random.Random()
    restored_rng.setstate(resumed_rng.getstate())

    advance(uninterrupted, uninterrupted_rng, second_ticks)
    advance(snapshot, restored_rng, second_ticks)

    assert canonical(snapshot) == canonical(uninterrupted)
    assert restored_rng.getstate() == uninterrupted_rng.getstate()
