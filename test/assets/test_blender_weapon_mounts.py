"""Check authored weapon axes without importing Blender's bpy runtime."""

import ast
import math
from pathlib import Path

import pytest


class RecordingSculpt:
    def __init__(self):
        self.rods = []
        self.vertices = []

    def rod(self, a, b, radius, color, bone, **kwargs):
        self.rods.append((a, b, radius, bone))
        self.vertices.extend((a, b))

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def weapon_functions():
    source = Path("scripts/blender_rpg_pack.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name in {"weapon", "weapon_grip", "weapon_mount_point"}
    ]
    namespace = {"math": math}
    exec(
        compile(ast.Module(body=functions, type_ignores=[]), source, "exec"), namespace
    )
    return namespace


def test_bow_curve_and_nocked_arrow_point_forward_instead_of_sideways():
    sculpt = RecordingSculpt()
    weapon_functions()["weapon"](sculpt, "bow", "hand.R", (0.45, -0.025, 0.63))
    limbs = sculpt.rods[:8]
    assert all(abs(point[0] - 0.45) < 1e-8 for rod in limbs for point in rod[:2])
    bottom, middle, top = limbs[0][0], limbs[3][1], limbs[-1][1]
    assert middle[1] < bottom[1] - 0.20
    assert middle[1] < top[1] - 0.20
    assert middle[2] == pytest.approx(0.63)
    arrow = [rod for rod in sculpt.rods if rod[2] == 0.012][0]
    assert arrow[1][1] < arrow[0][1] - 0.4
    assert arrow[0][0] == pytest.approx(arrow[1][0])
    string = [rod for rod in sculpt.rods if rod[2] == 0.007]
    assert any(arrow[0] == point for segment in string for point in segment[:2]), (
        "The nocked arrow must touch the bowstring"
    )


@pytest.mark.parametrize(
    "kind",
    [
        "sword",
        "dagger",
        "staff",
        "wand",
        "skull_staff",
        "spear",
        "axe",
        "hammer",
        "pick",
    ],
)
def test_weapon_shaft_encloses_the_declared_palm_grip(kind):
    sculpt = RecordingSculpt()
    palm = (0.45, -0.025, 0.63)
    weapon_functions()["weapon"](sculpt, kind, "hand.R", palm)
    a, b, _, bone = sculpt.rods[0]
    assert bone == "hand.R"
    assert a[0] == b[0] == palm[0]
    assert a[1] == b[1] == palm[1]
    assert a[2] < palm[2] < b[2]


@pytest.mark.parametrize(
    "kind",
    [
        "sword",
        "dagger",
        "staff",
        "wand",
        "skull_staff",
        "spear",
        "axe",
        "hammer",
        "pick",
    ],
)
def test_held_weapons_clear_the_forearm_while_the_grip_stays_in_the_palm(kind):
    mount = weapon_functions()["weapon_mount_point"]
    palm = (-0.45, -0.025, 0.63)
    assert mount(palm, kind, palm) == pytest.approx(palm)
    # A shaft extending up from the palm must project forwards and outwards.
    tip = mount((palm[0], palm[1], palm[2] + 0.6), kind, palm)
    assert tip[1] < palm[1] - 0.15
    assert tip[0] < palm[0] - 0.05
    assert tip[2] > palm[2] + 0.4


def test_bow_mount_preserves_its_existing_forward_arrow_and_vertical_limbs():
    mount = weapon_functions()["weapon_mount_point"]
    point, palm = (0.45, -0.4, 0.9), (0.45, -0.025, 0.63)
    assert mount(point, "bow", palm) == point
