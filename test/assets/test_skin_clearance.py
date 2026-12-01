"""Check actual humanoid construction without importing Blender into game Python."""

import ast
import math
from pathlib import Path

import pytest


class Shapes:
    def __init__(self):
        self.calls = {}

    def __getattr__(self, kind):
        def record(*args, **kwargs):
            self.calls.setdefault(kind, []).append((args, kwargs))

        return record


@pytest.mark.parametrize("kind", ["archer", "mage", "priest", "necromancer", "liche"])
def test_cape_sits_outside_torso_belt_and_robe(kind):
    source = Path(__file__).resolve().parents[2] / "scripts/blender_rpg_pack.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    functions = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name in {"humanoid", "humanoid_headwear", "head_shell"}
    ]
    scope = {"math": math}
    exec(
        compile(ast.Module(body=functions, type_ignores=[]), str(source), "exec"), scope
    )
    shapes = Shapes()
    scope["humanoid"](shapes, kind)
    cape = next(
        args[0]
        for args, _ in shapes.calls["fin"]
        if len(args[0]) == 4 and args[1] == 14
    )
    top, bottom = cape[0], cape[2]
    for height in (0.4, 0.64, 0.84, 0.98):
        cape_y = bottom[1] + (top[1] - bottom[1]) * (height - bottom[2]) / (
            top[2] - bottom[2]
        )
        rear = 0
        for args, _ in shapes.calls["ball"]:
            center, radius = args[:2]
            if abs(center[0]) < 0.01 and abs(height - center[2]) < radius[2]:
                rear = max(
                    rear,
                    center[1]
                    + radius[1]
                    * math.sqrt(1 - ((height - center[2]) / radius[2]) ** 2),
                )
        for args, kwargs in shapes.calls["rod"]:
            a, b, radius = args[:3]
            if abs(a[0]) + abs(b[0]) + abs(a[1] - b[1]) < 0.01 and min(
                a[2], b[2]
            ) <= height <= max(a[2], b[2]):
                fraction = (height - a[2]) / (b[2] - a[2])
                section = radius + fraction * (kwargs.get("tip", radius) - radius)
                rear = max(rear, a[1] + section)
        assert cape_y - 0.035 / 2 > rear + 0.015, (kind, height, cape_y, rear)
