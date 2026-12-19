import random
from copy import deepcopy
from dataclasses import dataclass, fields, is_dataclass

from jeuxRPG.multiplayer.simulation_copy import clone_simulation_tree


@dataclass
class MutableNode:
    values: list


@dataclass(frozen=True)
class ImmutableNode:
    label: str


class SlottedNode:
    __slots__ = ("values",)

    def __init__(self, values):
        self.values = values

    def __eq__(self, other):
        return isinstance(other, SlottedNode) and self.values == other.values


def _mutable_ids(value, seen=None):
    seen = set() if seen is None else seen
    if isinstance(value, dict):
        seen.add(id(value))
        for key, nested in value.items():
            _mutable_ids(key, seen)
            _mutable_ids(nested, seen)
    elif isinstance(value, (list, set)):
        seen.add(id(value))
        for nested in value:
            _mutable_ids(nested, seen)
    elif isinstance(value, (tuple, frozenset)):
        for nested in value:
            _mutable_ids(nested, seen)
    elif is_dataclass(value):
        parameters = getattr(type(value), "__dataclass_params__", None)
        if not (parameters and parameters.frozen):
            seen.add(id(value))
            for field in fields(value):
                _mutable_ids(getattr(value, field.name), seen)
    elif hasattr(value, "__dict__"):
        seen.add(id(value))
        for nested in vars(value).values():
            _mutable_ids(nested, seen)
    else:
        slots = getattr(type(value), "__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        if slots:
            seen.add(id(value))
            for name in slots:
                if name not in ("__dict__", "__weakref__") and hasattr(value, name):
                    _mutable_ids(getattr(value, name), seen)
    return seen


def _random_tree(randomizer, depth=0):
    def scalar():
        return randomizer.choice((None, True, False, 0, 1, -3, 1.25, "rpg", ""))

    if depth >= 4:
        return scalar()
    kind = randomizer.randrange(7)
    if kind == 0:
        return scalar()
    if kind == 1:
        return [
            _random_tree(randomizer, depth + 1) for _ in range(randomizer.randrange(5))
        ]
    if kind == 2:
        return {
            f"key-{index}": _random_tree(randomizer, depth + 1)
            for index in range(randomizer.randrange(5))
        }
    if kind == 3:
        return tuple(
            _random_tree(randomizer, depth + 1) for _ in range(randomizer.randrange(5))
        )
    if kind == 4:
        return {randomizer.randrange(-5, 6) for _ in range(randomizer.randrange(5))}
    if kind == 5:
        return frozenset(
            randomizer.randrange(-5, 6) for _ in range(randomizer.randrange(5))
        )
    return {"mixed": [_random_tree(randomizer, depth + 1)], "flag": True}


def test_simulation_tree_clone_matches_deepcopy_and_isolates_all_mutable_nodes():
    original = {
        "mapping": {"nested": [{"value": 1}, {"value": 2}]},
        "list": [[1, 2], {"values": [3, 4]}],
        "tuple": ({"mutable": [5]}, ("immutable", 6)),
        "set": {1, 2, 3},
        "frozen_set": frozenset({4, 5, 6}),
        "cooldowns": {"fireball": 1.5, "heal": 0.0},
        "inventory": {"potion": 2, "materials": {"wood": 3}},
        "effects": [{"group": "buff", "values": [{"stat": "hp", "value": 2}]}],
        "scalar": "unchanged",
    }
    expected = deepcopy(original)
    cloned = clone_simulation_tree(original)

    assert cloned == expected
    assert _mutable_ids(cloned).isdisjoint(_mutable_ids(original))

    cloned["mapping"]["nested"][0]["value"] = 99
    cloned["list"][1]["values"].append(7)
    cloned["tuple"][0]["mutable"].append(8)
    cloned["set"].add(7)
    assert original["mapping"]["nested"][0]["value"] == 1
    assert original["list"][1]["values"] == [3, 4]
    assert original["tuple"][0]["mutable"] == [5]
    assert original["set"] == {1, 2, 3}

    original["mapping"]["nested"][1]["value"] = 88
    original["list"][0].append(9)
    original["tuple"][0]["mutable"].append(10)
    original["set"].add(8)
    assert cloned["mapping"]["nested"][1]["value"] == 2
    assert cloned["list"][0] == [1, 2]
    assert cloned["tuple"][0]["mutable"] == [5, 8]
    assert cloned["set"] == {1, 2, 3, 7}


def test_simulation_tree_clone_matches_deepcopy_for_seeded_valid_trees():
    randomizer = random.Random(20261214)
    for _ in range(256):
        original = _random_tree(randomizer)
        expected = deepcopy(original)
        cloned = clone_simulation_tree(original)

        assert cloned == expected
        assert _mutable_ids(cloned).isdisjoint(_mutable_ids(original))


def test_simulation_tree_clone_preserves_nested_immutable_values():
    original = {
        "text": "immutable",
        "number": 42,
        "ratio": 1.25,
        "enabled": True,
        "empty": None,
        "tuple": ("a", 1, (False, None)),
        "frozen": frozenset({"a", "b"}),
    }
    cloned = clone_simulation_tree(original)

    assert cloned == original
    assert cloned["text"] is original["text"]
    assert cloned["number"] is original["number"]
    assert cloned["tuple"] == original["tuple"]
    assert cloned["frozen"] == original["frozen"]


def test_clone_copies_mutable_objects_and_keeps_frozen_values():
    shared = [{"value": 1}]
    frozen = ImmutableNode("catalogue")
    original = {
        "dataclass": MutableNode(shared),
        "list": shared,
        "slots": SlottedNode(shared),
        "frozen": frozen,
    }
    expected = deepcopy(original)
    cloned = clone_simulation_tree(original)

    assert cloned == expected
    assert _mutable_ids(cloned).isdisjoint(_mutable_ids(original))
    assert cloned["dataclass"] is not original["dataclass"]
    assert cloned["slots"] is not original["slots"]
    assert cloned["dataclass"].values is cloned["list"]
    assert cloned["slots"].values is cloned["list"]
    assert cloned["frozen"] is frozen

    cloned["dataclass"].values[0]["value"] = 2
    assert original["list"][0]["value"] == 1

    original["slots"].values[0]["value"] = 3
    assert cloned["list"][0]["value"] == 2


def test_simulation_tree_clone_preserves_cycles_through_tuples():
    original_list = []
    original = (original_list,)
    original_list.append(original)

    expected = deepcopy(original)
    cloned = clone_simulation_tree(original)

    assert expected[0][0] is expected
    assert cloned[0][0] is cloned
    assert cloned[0] is not original[0]


def test_clone_preserves_shared_references_across_nested_containers():
    shared = {"values": [1, 2]}
    original = {
        "first": shared,
        "second": [shared],
        "third": (shared,),
    }

    cloned = clone_simulation_tree(original)

    assert cloned["first"] is cloned["second"][0]
    assert cloned["first"] is cloned["third"][0]
    assert cloned["first"] is not shared
    cloned["second"][0]["values"].append(3)
    assert original["first"]["values"] == [1, 2]
