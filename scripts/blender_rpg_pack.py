"""Build original rigged low-poly assets from the project's sprite identities.

Run with Blender, not system Python:
blender --background --python scripts/blender_rpg_pack.py -- --output dist/blender-rpg
"""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parents[1]
FPS = 24
CLIPS = {"Idle": 36, "Walk": 24, "Attack": 18, "Hit": 12, "Death": 24}
HUMANS = {
    "chevalier_original": "knight",
    "garde_original": "guard",
    "marchand_original": "merchant",
    "gobelin_original": "goblin",
    "corps_mage": "mage",
    "corps_archer": "archer",
    "corps_pretre": "priest",
    "corps_necromancer": "necromancer",
    "corps_orc": "orc",
    "corps_kobold": "kobold",
    "corps_troll": "troll",
    "corps_ogre": "ogre",
    "corps_skeleton": "skeleton",
    "corps_liche": "liche",
    "corps_golem": "golem",
}
MATERIAL = None


def linear(hex_color):
    values = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(
        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values
    ) + (1,)


class Sculpt:
    """One vertex-coloured mesh and rigid bone weights, keeping draw calls low."""

    def __init__(self, name, palette):
        self.name, self.palette = name, palette
        self.vertices, self.faces, self.colors, self.weights = [], [], [], []
        self.bones = {"root": ((0, 0, 0), (0, 0, 0.18), None)}

    def bone(self, name, head, tail, parent="spine"):
        self.bones[name] = (head, tail, parent)

    def color(self, value):
        return self.palette[value] if isinstance(value, int) else value

    def poly(self, vertices, faces, color, bone="spine"):
        start = len(self.vertices)
        self.vertices.extend(vertices)
        self.faces.extend(tuple(start + index for index in face) for face in faces)
        self.colors.extend([linear(self.color(color))] * len(vertices))
        self.weights.extend([bone] * len(vertices))

    def box(self, position, size, color, bone="spine"):
        x, y, z = position
        a, b, c = (v / 2 for v in size)
        vertices = [
            (x + dx * a, y + dy * b, z + dz * c)
            for dx, dy, dz in [
                (-1, -1, -1),
                (1, -1, -1),
                (1, 1, -1),
                (-1, 1, -1),
                (-1, -1, 1),
                (1, -1, 1),
                (1, 1, 1),
                (-1, 1, 1),
            ]
        ]
        self.poly(
            vertices,
            [
                (0, 3, 2, 1),
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
            ],
            color,
            bone,
        )

    def ball(self, position, scale, color, bone="spine", sides=10, rings=6):
        center = Vector(position)
        vertices = [tuple(center + Vector((0, 0, scale[2])))]
        for row in range(1, rings):
            theta = row * math.pi / rings
            for column in range(sides):
                phi = column * 2 * math.pi / sides
                vertices.append(
                    tuple(
                        center
                        + Vector(
                            (
                                math.sin(theta) * math.cos(phi) * scale[0],
                                math.sin(theta) * math.sin(phi) * scale[1],
                                math.cos(theta) * scale[2],
                            )
                        )
                    )
                )
        bottom = len(vertices)
        vertices.append(tuple(center - Vector((0, 0, scale[2]))))
        faces = [(0, 1 + column, 1 + (column + 1) % sides) for column in range(sides)]
        for row in range(rings - 2):
            for column in range(sides):
                a, b = 1 + row * sides + column, 1 + row * sides + (column + 1) % sides
                faces.append((a, a + sides, b + sides, b))
        last = 1 + (rings - 2) * sides
        faces.extend(
            (bottom, last + (column + 1) % sides, last + column)
            for column in range(sides)
        )
        self.poly(vertices, faces, color, bone)

    def rod(self, start, end, radius, color, bone="spine", tip=None, sides=8):
        a, b = Vector(start), Vector(end)
        direction = b - a
        rotation = direction.to_track_quat("Z", "Y")
        radius_b = radius if tip is None else max(0.002, tip)
        vertices = []
        for point, r in ((a, radius), (b, radius_b)):
            vertices.extend(
                tuple(
                    point
                    + rotation
                    @ Vector(
                        (
                            math.cos(i * 2 * math.pi / sides) * r,
                            math.sin(i * 2 * math.pi / sides) * r,
                            0,
                        )
                    )
                )
                for i in range(sides)
            )
        faces = [tuple(reversed(range(sides))), tuple(range(sides, sides * 2))]
        faces.extend(
            (i, (i + 1) % sides, (i + 1) % sides + sides, i + sides)
            for i in range(sides)
        )
        self.poly(vertices, faces, color, bone)

    def fin(self, points, color, bone="spine", thickness=0.035):
        vertices = [(x, y - thickness / 2, z) for x, y, z in points] + [
            (x, y + thickness / 2, z) for x, y, z in points
        ]
        n = len(points)
        faces = [tuple(reversed(range(n))), tuple(range(n, n * 2))]
        faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
        self.poly(vertices, faces, color, bone)

    def face(self, center, width=0.28, bone="head", monster=False):
        x, y, z = center
        for sign in (-1, 1):
            self.ball(
                (x + sign * width * 0.42, y, z), (0.041, 0.022, 0.056), 1, bone, 8, 4
            )
            self.ball(
                (x + sign * width * 0.42 - 0.011, y - 0.018, z + 0.018),
                (0.013, 0.009, 0.016),
                15,
                bone,
                6,
                4,
            )
            if monster:
                self.rod(
                    (x + sign * 0.055, y + 0.003, z + 0.075),
                    (x + sign * 0.20, y + 0.025, z + 0.10),
                    0.028,
                    14,
                    bone,
                )

    def finish(self):
        import bmesh

        mesh = bpy.data.meshes.new(self.name + "_mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        attribute = mesh.color_attributes.new(
            name="Color", type="FLOAT_COLOR", domain="POINT"
        )
        for datum, color in zip(attribute.data, self.colors, strict=True):
            datum.color = color
        mesh.materials.append(MATERIAL)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for bone in self.bones:
            group = obj.vertex_groups.new(name=bone)
            indices = [i for i, name in enumerate(self.weights) if name == bone]
            if indices:
                group.add(indices, 1, "REPLACE")
        arm = bpy.data.objects.new(
            self.name + "_rig", bpy.data.armatures.new(self.name + "_skeleton")
        )
        bpy.context.collection.objects.link(arm)
        bpy.context.view_layer.objects.active = arm
        arm.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        for name, (head, tail, parent) in self.bones.items():
            bone = arm.data.edit_bones.new(name)
            bone.head, bone.tail = head, tail
            if parent:
                bone.parent = arm.data.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        modifier = obj.modifiers.new("Skeleton", "ARMATURE")
        modifier.object = arm
        obj.parent = arm
        arm.show_in_front = True
        obj["source_sprite"] = self.name
        obj["license"] = "CC0-1.0; original model derived from project sprite identity"
        arm.select_set(False)
        return arm, obj


def humanoid(s, kind):
    heavy = kind in {"orc", "troll", "ogre", "golem"}
    robe = kind in {"mage", "priest", "necromancer", "liche"}
    bones = kind in {"skeleton", "liche"}
    skin = 8 if bones else 3 if kind in {"goblin", "orc", "troll", "kobold"} else 5
    width = 0.34 if heavy else 0.25
    s.bone("spine", (0, 0, 0.55), (0, 0, 1.02), "root")
    s.bone("head", (0, 0, 1.08), (0, 0, 1.64))
    for sign, side in ((-1, "R"), (1, "L")):
        x = sign * 0.145
        s.bone("leg." + side, (x, 0, 0.56), (x, 0, 0.12), "root")
        arm_x = sign * (width + 0.06)
        s.bone("arm." + side, (arm_x, 0, 0.99), (sign * (width + 0.20), -0.025, 0.66))
        s.bone(
            "hand." + side,
            (sign * (width + 0.20), -0.025, 0.66),
            (sign * (width + 0.20), -0.08, 0.57),
            "arm." + side,
        )
        s.rod(
            (x, 0, 0.54),
            (x, 0, 0.18),
            0.085,
            8 if bones else 2,
            "leg." + side,
            tip=0.07,
        )
        s.ball((x, -0.05, 0.105), (0.12, 0.17, 0.105), 6, "leg." + side, 8, 4)
        s.rod(
            (arm_x, 0, 0.94),
            (sign * (width + 0.20), -0.025, 0.68),
            0.09,
            skin if bones else 3,
            "arm." + side,
            tip=0.07,
        )
        s.ball(
            (sign * (width + 0.20), -0.025, 0.63),
            (0.085, 0.075, 0.09),
            skin,
            "hand." + side,
            8,
            4,
        )
    if kind == "golem":
        s.ball((0, 0, 0.83), (0.37, 0.24, 0.36), 3)
        for sign, side in ((-1, "R"), (1, "L")):
            s.ball((sign * 0.39, 0, 0.88), (0.19, 0.20, 0.21), 4, "arm." + side, 6, 4)
        s.ball((0, 0, 1.34), (0.36, 0.29, 0.29), 3, "head", 8, 4)
        s.face((0, -0.275, 1.37), 0.33, monster=True)
        s.fin([(-0.06, -0.251, 0.97), (0.07, -0.251, 0.86), (-0.05, -0.251, 0.72)], 13)
        return
    if bones:
        s.rod((0, 0, 0.55), (0, 0, 1.02), 0.055, 8)
        for z in (0.71, 0.81, 0.91):
            s.rod((-0.19, -0.025, z), (0.19, -0.025, z), 0.032, 8)
    else:
        s.ball((0, 0, 0.84), (width, 0.19, 0.28), 3)
    if robe:
        s.rod((0, 0, 0.33), (0, 0, 0.93), 0.31, 3, tip=0.22, sides=12)
        s.rod((0, 0, 0.32), (0, 0, 0.37), 0.315, 11, tip=0.31, sides=12)
    s.rod((0, 0, 0.61), (0, 0, 0.67), width + 0.012, 6, tip=width + 0.015, sides=12)
    s.box((0, -0.205, 0.65), (0.11, 0.045, 0.09), 11)
    if kind in {"knight", "guard"}:
        s.ball((0, -0.035, 0.88), (width + 0.015, 0.20, 0.23), 9)
        s.box((0, -0.232, 0.88), (0.12, 0.025, 0.15), 11)
        s.ball((0, -0.253, 0.90), (0.035, 0.02, 0.035), 15, sides=6, rings=4)
        for sign, side in ((-1, "R"), (1, "L")):
            s.ball((sign * 0.30, 0, 1.0), (0.15, 0.19, 0.10), 9, "arm." + side, 8, 4)
            s.rod(
                (sign * 0.145, -0.015, 0.39),
                (sign * 0.145, -0.025, 0.17),
                0.095,
                9,
                "leg." + side,
                tip=0.08,
            )
            s.ball(
                (sign * 0.145, -0.08, 0.41),
                (0.10, 0.065, 0.095),
                9,
                "leg." + side,
                8,
                4,
            )
            s.rod(
                (sign * (width + 0.15), -0.02, 0.79),
                (sign * (width + 0.19), -0.025, 0.69),
                0.10,
                9,
                "arm." + side,
                tip=0.08,
            )
            s.ball(
                (sign * 0.145, -0.09, 0.59), (0.12, 0.16, 0.105), 9, sides=8, rings=4
            )
    if robe or kind == "archer":
        for sign in (-1, 1):
            s.rod((sign * 0.14, 0.10, 1.02), (sign * 0.22, 0.23, 1.04), 0.026, 14)
        s.fin(
            [
                (-0.26, 0.23, 1.04),
                (0.26, 0.23, 1.04),
                (0.33, 0.39, 0.37),
                (-0.33, 0.39, 0.37),
            ],
            14,
        )
    s.ball(
        (0, 0, 1.32), (0.35 if not heavy else 0.39, 0.285, 0.35), skin, "head", 12, 8
    )
    if kind in {"goblin", "orc", "kobold", "troll"}:
        for sign in (-1, 1):
            s.fin(
                [
                    (sign * 0.25, -0.005, 1.50),
                    (sign * 0.62, 0.015, 1.52),
                    (sign * 0.35, -0.035, 1.25),
                ],
                skin,
                "head",
                0.10,
            )
            s.fin(
                [
                    (sign * 0.34, -0.065, 1.44),
                    (sign * 0.51, -0.045, 1.47),
                    (sign * 0.37, -0.075, 1.34),
                ],
                4,
                "head",
            )
    if bones:
        for sign in (-1, 1):
            s.ball((sign * 0.115, -0.268, 1.36), (0.075, 0.025, 0.075), 1, "head", 8, 4)
        s.box((0, -0.26, 1.16), (0.23, 0.07, 0.10), 8, "head")
        for x in (-0.075, 0, 0.075):
            s.box((x, -0.299, 1.17), (0.014, 0.012, 0.055), 2, "head")
    else:
        s.face((0, -0.274, 1.36), 0.28, monster=heavy or kind == "goblin")
        s.ball(
            (0, -0.288, 1.265),
            (0.05 if not heavy else 0.08, 0.065, 0.05),
            skin,
            "head",
            8,
            4,
        )
        s.rod((-0.06, -0.265, 1.20), (0.06, -0.265, 1.20), 0.013, 6, "head", sides=6)
    humanoid_headwear(s, kind)


def head_shell(s, color):
    """Enclose the scalp and nape, leaving a forward opening for the face."""
    profiles = (
        (1.70, 0.04),
        (1.64, 0.58),
        (1.51, 0.92),
        (1.40, 1.02),
        (1.26, 0.99),
        (1.10, 0.80),
    )
    sides = 16
    vertices = [
        (
            math.sin(i * 2 * math.pi / sides) * 0.38 * radius,
            -math.cos(i * 2 * math.pi / sides) * 0.325 * radius,
            z,
        )
        for z, radius in profiles
        for i in range(sides)
    ]
    faces = [tuple(reversed(range(sides)))]
    for row in range(len(profiles) - 1):
        for i in range(sides):
            angle = (i + 0.5) * 2 * math.pi / sides
            if row >= 2 and math.cos(angle) > math.cos(math.radians(55)):
                continue
            a, b = row * sides + i, row * sides + (i + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    s.poly(vertices, faces, color, "head")


def humanoid_headwear(s, kind):
    if kind in {"knight", "guard"}:
        head_shell(s, 9)
        s.box((0, -0.302, 1.49), (0.56, 0.05, 0.055), 11, "head")
        # Raised eye opening, nose guard and lower visor keep the helmet readable.
        s.box((0, -0.316, 1.25), (0.40, 0.065, 0.19), 9, "head")
        s.box((0, -0.352, 1.37), (0.045, 0.045, 0.24), 11, "head")
        for sign in (-1, 1):
            s.ball((sign * 0.277, -0.215, 1.28), (0.075, 0.085, 0.17), 9, "head", 6, 4)
            s.ball((sign * 0.31, -0.19, 1.46), (0.026, 0.025, 0.026), 11, "head", 6, 4)
            for x in (0.09, 0.15):
                s.box((sign * x, -0.352, 1.24), (0.015, 0.012, 0.06), 2, "head")
        s.rod((0, 0.07, 1.62), (0, 0.16, 1.83), 0.055, 12, "head", tip=0.015)
    elif kind == "mage":
        s.rod((0, 0.015, 1.57), (0, 0.015, 1.62), 0.43, 3, "head", sides=12)
        s.rod(
            (0, 0.015, 1.60), (0.075, 0.07, 2.03), 0.27, 3, "head", tip=0.035, sides=10
        )
        s.rod((0, 0.015, 1.62), (0, 0.025, 1.68), 0.26, 11, "head", tip=0.23, sides=10)
    elif kind in {"priest", "necromancer", "liche", "archer"}:
        head_shell(s, 3)
        if kind == "priest":
            s.box((0, -0.215, 0.91), (0.065, 0.025, 0.18), 11)
            s.box((0, -0.22, 0.94), (0.18, 0.025, 0.05), 11)
    elif kind == "merchant":
        s.rod((0, 0, 1.59), (0, 0, 1.64), 0.39, 6, "head", sides=12)
        s.ball((0, 0.03, 1.65), (0.25, 0.24, 0.14), 10, "head", 10, 4)
        s.ball((0.25, -0.03, 0.63), (0.12, 0.12, 0.14), 10)
        s.fin([(-0.12, -0.26, 1.24), (0.12, -0.26, 1.24), (0, -0.27, 1.09)], 6, "head")
    elif kind in {"ogre", "troll", "orc"}:
        for sign in (-1, 1):
            s.rod(
                (sign * 0.14, -0.26, 1.14),
                (sign * 0.18, -0.31, 1.26),
                0.045,
                8,
                "head",
                tip=0.008,
            )


def quadruped(s, kind):
    small = kind == "rat"
    scale = 0.75 if small else 1
    height = 0.43 if kind == "lizard" else 0.54
    s.bone("spine", (0, 0.25, height), (0, -0.35, height), "root")
    s.bone("head", (0, -0.40, height), (0, -0.72, height + 0.17))
    s.bone("tail", (0, 0.45, height), (0, 1.0, height + 0.10))
    body = (
        (0.24, 0.48, 0.20)
        if small
        else (0.32, 0.53, 0.30)
        if kind == "boar"
        else (0.26, 0.51, 0.25)
    )
    if kind == "lizard":
        body = (0.26, 0.58, 0.17)
    s.ball((0, 0.03, height), body, 3, sides=12, rings=6)
    for sign, side in ((-1, "R"), (1, "L")):
        for y, pair in ((-0.30, "front"), (0.35, "rear")):
            name = pair + "." + side
            x = sign * (0.27 if kind == "lizard" else 0.20)
            s.bone(name, (x, y, height), (x, y, 0.10), "spine")
            s.rod(
                (x, y, height),
                (x * 1.15, y - 0.03, 0.12),
                0.07 * scale,
                3,
                name,
                tip=0.05,
            )
            s.ball((x * 1.15, y - 0.07, 0.085), (0.09, 0.13, 0.07), 2, name, 8, 4)
    head_z = height + (0.12 if kind != "lizard" else 0.06)
    s.ball((0, -0.54, head_z), (0.24, 0.27, 0.24), 3, "head", 10, 6)
    s.ball(
        (0, -0.77, head_z - 0.045),
        (0.15, 0.23, 0.13),
        4 if kind == "wolf" else 3,
        "head",
        8,
        4,
    )
    s.ball((0, -0.95, head_z - 0.04), (0.08, 0.055, 0.06), 1, "head", 8, 4)
    s.face((0, -0.745, head_z + 0.07), 0.37)
    for sign in (-1, 1):
        if small:
            s.ball(
                (sign * 0.21, -0.48, head_z + 0.20),
                (0.13, 0.08, 0.14),
                12,
                "head",
                8,
                4,
            )
        elif kind != "lizard":
            s.fin(
                [
                    (sign * 0.11, -0.53, head_z + 0.10),
                    (sign * 0.23, -0.48, head_z + 0.43),
                    (sign * 0.29, -0.43, head_z + 0.12),
                ],
                3,
                "head",
                0.09,
            )
        if kind == "boar":
            s.rod(
                (sign * 0.13, -0.83, head_z - 0.10),
                (sign * 0.22, -0.91, head_z + 0.10),
                0.045,
                8,
                "head",
                tip=0.008,
            )
    tail_end = (0, 1.22 if kind == "lizard" else 0.95, 0.40 if small else 0.72)
    s.rod(
        (0, 0.43, height),
        tail_end,
        0.12 if kind in {"wolf", "dragon", "griffon"} else 0.045,
        12 if small else 3,
        "tail",
        tip=0.008,
    )
    if kind in {"lizard", "dragon"}:
        for y in (-0.25, 0, 0.25, 0.5):
            s.fin(
                [
                    (-0.015, y - 0.10, height + 0.15),
                    (0, y, height + 0.36),
                    (0.015, y + 0.10, height + 0.15),
                ],
                11,
            )
    if kind == "dragon":
        for sign in (-1, 1):
            s.rod(
                (sign * 0.16, -0.43, head_z + 0.18),
                (sign * 0.27, -0.28, head_z + 0.44),
                0.055,
                8,
                "head",
                tip=0.004,
            )
        wings(s, kind, height + 0.10)
    if kind == "griffon":
        s.ball((0, -0.59, head_z + 0.02), (0.23, 0.25, 0.24), 8, "head", 10, 6)
        s.rod((0, -0.80, head_z), (0, -1.0, head_z - 0.10), 0.10, 11, "head", tip=0.015)
        s.face((0, -0.79, head_z + 0.08), 0.34)
        wings(s, kind, height + 0.10)


def wings(s, kind, z):
    for sign, side in ((-1, "R"), (1, "L")):
        name = "wing." + side
        s.bone(name, (sign * 0.18, 0, z), (sign * 0.9, 0, z + 0.15))
        points = [
            (sign * 0.16, 0.08, z),
            (sign * 0.59, -0.06, z + 0.36),
            (sign * 1.0, 0.10, z + 0.27),
            (sign * 0.80, 0.35, z - 0.03),
            (sign * 0.30, 0.30, z - 0.12),
        ]
        s.fin(points, 12 if kind in {"bat", "dragon"} else 4, name, 0.045)
        if kind in {"bat", "dragon"}:
            for p in points[2:]:
                s.rod(points[0], p, 0.025, 6, name, tip=0.012)
        else:
            for i in range(6):
                x = 0.32 + i * 0.10
                s.rod(
                    (sign * x, 0.15, z + 0.13),
                    (sign * (x + 0.18), 0.48, z - 0.08 - i * 0.012),
                    0.065,
                    3 if i % 2 else 4,
                    name,
                    tip=0.02,
                )


def bird(s, kind):
    s.bone("spine", (0, 0, 0.50), (0, 0, 0.90), "root")
    s.bone("head", (0, -0.11, 0.90), (0, -0.12, 1.25))
    s.ball((0, 0, 0.75), (0.24, 0.22, 0.34), 3)
    s.ball(
        (0, -0.10, 1.06), (0.27, 0.23, 0.25), 5 if kind == "harpy" else 3, "head", 10, 6
    )
    s.face((0, -0.32, 1.09), 0.33)
    if kind == "bat":
        for sign in (-1, 1):
            s.fin(
                [
                    (sign * 0.10, -0.06, 1.18),
                    (sign * 0.28, 0, 1.56),
                    (sign * 0.30, 0.02, 1.12),
                ],
                3,
                "head",
                0.08,
            )
    else:
        s.rod((0, -0.28, 1.02), (0, -0.52, 0.99), 0.08, 11, "head", tip=0.006)
    for sign in (-1, 1):
        s.rod((sign * 0.1, 0, 0.49), (sign * 0.12, -0.04, 0.25), 0.025, 11)
        s.rod((sign * 0.12, -0.04, 0.25), (sign * 0.12, -0.18, 0.23), 0.025, 11)
    wings(s, kind, 0.90)


def insect(s, kind):
    s.bone("spine", (0, 0.3, 0.4), (0, -0.25, 0.4), "root")
    s.bone("head", (0, -0.30, 0.4), (0, -0.60, 0.4))
    firefly = kind == "firefly"
    compact_legs = kind in {"beetle", "firefly"}
    s.ball(
        (0, 0.28 if firefly else 0.22, 0.43),
        (
            0.25 if firefly else 0.32,
            0.48 if firefly else 0.38,
            0.24 if firefly else 0.30,
        ),
        3,
        sides=12,
        rings=6,
    )
    if firefly:
        s.ball((0, 0.59, 0.39), (0.22, 0.19, 0.19), "#ece39a", sides=10, rings=5)
    s.ball(
        (0, -0.27, 0.38),
        (0.23, 0.23, 0.20),
        2 if kind == "spider" else 3,
        "head",
        10,
        6,
    )
    pairs = 3 if compact_legs else 4
    for sign, side in ((-1, "R"), (1, "L")):
        for i in range(pairs):
            y = -0.28 + i * 0.19
            name = f"leg{i}.{side}"
            start, knee, end = (
                (sign * 0.16, y, 0.40),
                (
                    sign * (0.36 if compact_legs else 0.54),
                    y + (i - 1.5) * 0.09,
                    0.40 if compact_legs else 0.49,
                ),
                (
                    sign * (0.48 if compact_legs else 0.72),
                    y + (i - 1.5) * (0.10 if compact_legs else 0.20),
                    0.045,
                ),
            )
            s.bone(name, start, knee)
            s.rod(start, knee, 0.043, 6, name, tip=0.035, sides=6)
            s.rod(knee, end, 0.035, 3, name, tip=0.012, sides=6)
        s.ball((sign * 0.09, -0.466, 0.44), (0.055, 0.025, 0.06), 1, "head", 8, 4)
        s.ball((sign * 0.09, -0.485, 0.46), (0.018, 0.012, 0.02), 7, "head", 6, 4)
    if compact_legs:
        s.rod((0, 0.02, 0.70), (0, 0.45, 0.66), 0.018, 11)
        for sign in (-1, 1):
            s.rod(
                (sign * 0.12, -0.42, 0.50),
                (sign * 0.23, -0.66, 0.74),
                0.018,
                11,
                "head",
                tip=0.01,
            )
    if kind == "scorpion":
        for sign, side in ((-1, "R"), (1, "L")):
            name = "claw." + side
            s.bone(name, (sign * 0.2, -0.26, 0.4), (sign * 0.45, -0.68, 0.34))
            s.rod((sign * 0.2, -0.26, 0.4), (sign * 0.48, -0.62, 0.30), 0.07, 3, name)
            s.ball((sign * 0.47, -0.73, 0.32), (0.13, 0.18, 0.10), 3, name, 8, 4)
            for dx in (-0.07, 0.07):
                s.rod(
                    (sign * 0.47 + dx, -0.78, 0.32),
                    (sign * 0.47 + dx * 0.5, -0.98, 0.32),
                    0.04,
                    11,
                    name,
                    tip=0.008,
                )
        points = [
            (0, 0.43, 0.46),
            (0, 0.67, 0.68),
            (0, 0.72, 0.96),
            (0, 0.52, 1.17),
            (0, 0.28, 1.10),
        ]
        s.bone("tail", points[0], points[1])
        for i in range(len(points) - 1):
            s.rod(
                points[i],
                points[i + 1],
                0.09 - 0.013 * i,
                3,
                "tail",
                tip=0.08 - 0.014 * i,
            )
        s.rod(points[-1], (0, 0.18, 0.91), 0.045, 2, "tail", tip=0.004)


def magical(s, kind):
    s.bone("spine", (0, 0, 0.15), (0, 0, 0.75), "root")
    s.bone("head", (0, 0, 0.75), (0, 0, 1.25))
    if kind == "slime":
        s.ball((0, 0, 0.38), (0.48, 0.38, 0.37), 3, sides=14, rings=8)
        s.face((0, -0.348, 0.42), 0.48, "spine")
        s.ball((-0.15, -0.28, 0.59), (0.10, 0.018, 0.05), 4)
    elif kind == "mushroom":
        s.ball((0, 0, 0.39), (0.18, 0.15, 0.30), 8)
        s.ball((0, 0, 0.83), (0.49, 0.40, 0.25), 12, "head", 14, 6)
        s.rod((0, 0, 0.76), (0, 0, 0.80), 0.43, 8, "head", sides=14)
        for x, y, z in [
            (-0.23, -0.15, 0.98),
            (0.17, -0.20, 1.0),
            (0.22, 0.12, 1.01),
            (-0.14, 0.18, 1.04),
        ]:
            s.ball((x, y, z), (0.07, 0.07, 0.025), 8, "head", 8, 4)
        s.face((0, -0.14, 0.42), 0.22, "spine")
        for sign in (-1, 1):
            s.ball((sign * 0.15, -0.02, 0.07), (0.11, 0.14, 0.07), 3, sides=8, rings=4)
    elif kind == "plant":
        s.rod((0, 0, 0.08), (0, 0, 0.85), 0.08, 6)
        for sign in (-1, 1):
            for z in (0.32, 0.56, 0.80):
                s.fin(
                    [
                        (0, 0, z),
                        (sign * 0.49, 0.04, z + 0.17),
                        (sign * 0.33, -0.03, z - 0.09),
                    ],
                    3,
                )
        s.ball((0, 0, 1.01), (0.29, 0.22, 0.27), 3, "head", 10, 6)
        s.face((0, -0.21, 1.03), 0.30)
    else:
        s.ball((0, 0, 0.86), (0.30, 0.25, 0.34), 3)
        s.rod((0, 0, 0.30), (0, 0, 0.90), 0.035, 3, tip=0.28, sides=12)
        s.ball((0, 0, 1.19), (0.29, 0.24, 0.29), 4, "head", 10, 6)
        s.face((0, -0.23, 1.22), 0.30)
        if kind == "flame":
            for sign in (-1, 1):
                s.rod(
                    (sign * 0.16, 0, 1.32),
                    (sign * 0.22, 0.025, 1.68),
                    0.13,
                    3,
                    "head",
                    tip=0.003,
                )
            s.rod((0, 0, 1.4), (0, 0, 1.85), 0.18, 4, "head", tip=0.003)
        elif kind == "spirit":
            for sign in (-1, 1):
                s.rod(
                    (sign * 0.16, 0.03, 1.37),
                    (sign * 0.40, 0.04, 1.67),
                    0.035,
                    6,
                    "head",
                    tip=0.01,
                )
                s.ball((sign * 0.36, 0.04, 1.62), (0.14, 0.06, 0.08), 3, "head", 8, 4)


def weapon_grip(kind):
    return 0.32 if kind == "bow" else 0.095


def weapon_mount_point(point, kind, anchor):
    """Keep the grip fixed while clearing the forearm in front and to the right."""
    if kind == "bow":
        return point
    forward = math.radians(20 if kind in {"staff", "skull_staff", "spear"} else 30)
    outward = math.radians(12)
    x, y, z = (point[i] - anchor[i] for i in range(3))
    x, z = (
        x * math.cos(outward) - z * math.sin(outward),
        x * math.sin(outward) + z * math.cos(outward),
    )
    y, z = (
        y * math.cos(forward) - z * math.sin(forward),
        y * math.sin(forward) + z * math.cos(forward),
    )
    return (anchor[0] + x, anchor[1] + y, anchor[2] + z)


def weapon(s, kind, bone="spine", anchor=(0, 0, 0.12)):
    start = len(s.vertices)
    weapon_end = None
    x, y, z = anchor
    z -= weapon_grip(kind)

    def rod(a, b, r, c, tip=None):
        s.rod(
            (a[0] + x, a[1] + y, a[2] + z),
            (b[0] + x, b[1] + y, b[2] + z),
            r,
            c,
            bone,
            tip=tip,
        )

    if kind in {"sword", "sword_shield", "dagger"}:
        length = 0.30 if kind == "dagger" else 0.55
        rod((0, 0, 0), (0, 0, 0.19), 0.035, 6)
        s.box((x, y, z + 0.18), (0.24, 0.06, 0.04), 11, bone)
        s.fin(
            [
                (-0.055 + x, y, z + 0.21),
                (x, y, z + 0.21 + length),
                (0.055 + x, y, z + 0.21),
            ],
            9,
            bone,
            0.045,
        )
        if kind == "sword_shield":
            weapon_end = len(s.vertices)
            s.fin(
                [
                    (x + 0.36, y, z + 0.45),
                    (x + 0.59, y, z + 0.35),
                    (x + 0.55, y, z + 0.04),
                    (x + 0.36, y, z - 0.06),
                    (x + 0.18, y, z + 0.04),
                    (x + 0.14, y, z + 0.35),
                ],
                3,
                bone,
                0.10,
            )
            s.rod(
                (x + 0.36, y - 0.065, z + 0.10),
                (x + 0.36, y - 0.065, z + 0.33),
                0.025,
                11,
                bone,
            )
    elif kind == "bow":
        points = [
            (x, y + 0.24 * (1 - math.sin(i * math.pi / 8)), z + 0.64 * i / 8)
            for i in range(9)
        ]
        for a, b in zip(points, points[1:], strict=False):
            s.rod(a, b, 0.027, 10, bone)
        rod((0, 0, 0.26), (0, 0, 0.38), 0.038, 6)
        nock = (x - 0.04, y + 0.24, z + 0.345)
        s.rod(points[0], nock, 0.007, 8, bone, sides=6)
        s.rod(nock, points[-1], 0.007, 8, bone, sides=6)
        rod((-0.04, 0.24, 0.345), (-0.04, -0.38, 0.345), 0.012, 10)
        rod((-0.04, -0.38, 0.345), (-0.04, -0.48, 0.345), 0.035, 9, 0.003)
    else:
        length = 0.45 if kind in {"wand", "hammer", "pick", "axe"} else 1.02
        rod((0, 0, 0), (0, 0, length), 0.027, 10)
        if kind in {"staff", "wand", "skull_staff"}:
            s.ball(
                (x, y, z + length + 0.07),
                (0.12, 0.10, 0.12),
                8 if kind == "skull_staff" else 13,
                bone,
                8,
                4,
            )
            if kind == "skull_staff":
                s.face((x, y - 0.092, z + length + 0.08), 0.14, bone)
            else:
                rod((-0.10, 0, length), (0, 0, length + 0.24), 0.018, 11)
        elif kind == "spear":
            rod((0, 0, length), (0, 0, length + 0.24), 0.07, 9, 0.003)
        elif kind == "hammer":
            s.box((x, y, z + length), (0.34, 0.18, 0.20), 9, bone)
        elif kind == "pick":
            rod((-0.26, 0, length - 0.04), (0.24, 0, length + 0.06), 0.05, 9, 0.015)
        elif kind == "axe":
            s.fin(
                [
                    (x, y, z + length),
                    (x + 0.23, y, z + length + 0.10),
                    (x + 0.26, y, z + length - 0.20),
                    (x, y, z + length - 0.11),
                ],
                9,
                bone,
                0.08,
            )
    for i in range(start, weapon_end if weapon_end is not None else len(s.vertices)):
        s.vertices[i] = weapon_mount_point(s.vertices[i], kind, anchor)


def build_sprite(
    identifier, sprite, *, model_name=None, equipment=None, tint=None, variant=None
):
    palette = list(sprite["palette"])
    if tint:
        palette[3] = tint
        palette[4] = "#" + "".join(
            f"{round(int(tint[i : i + 2], 16) * 0.7 + 255 * 0.3):02x}"
            for i in (1, 3, 5)
        )
    s = Sculpt(model_name or identifier, palette)
    kind = HUMANS.get(
        identifier, identifier.removeprefix("corps_").removeprefix("arme_")
    )
    if identifier == "corps_beetle" and variant == "mob:luciole_cuirassee":
        kind = "firefly"
    if identifier.startswith("arme_"):
        s.bone("spine", (0, 0, 0.1), (0, 0, 0.8), "root")
        weapon(s, kind)
    elif identifier.startswith("objet_"):
        s.bone("spine", (0, 0, 0.1), (0, 0, 0.6), "root")
        if identifier == "objet_book":
            s.box((0, 0, 0.15), (0.54, 0.37, 0.20), 8)
            for z in (0.04, 0.26):
                s.box((0, 0, z), (0.58, 0.41, 0.035), 12)
            s.box((0, -0.21, 0.17), (0.10, 0.02, 0.20), 11)
        elif identifier == "objet_cargo":
            s.box((0, 0, 0.28), (0.65, 0.55, 0.55), 10)
            for x in (-0.25, 0.25):
                s.box((x, -0.28, 0.28), (0.055, 0.025, 0.57), 6)
            s.rod((-0.28, -0.30, 0.05), (0.28, -0.30, 0.53), 0.035, 6)
        else:
            s.box((0, 0, 0.12), (0.65, 0.50, 0.24), 3)
            s.ball((0, 0, 0.49), (0.25, 0.18, 0.42), 3, sides=8, rings=4)
            s.box((0, -0.18, 0.56), (0.16, 0.03, 0.03), 11)
    elif kind in HUMANS.values():
        humanoid(s, kind)
    elif kind in {"rat", "wolf", "boar", "lizard", "dragon", "griffon"}:
        quadruped(s, kind)
    elif kind in {"crow", "bat", "harpy"}:
        bird(s, kind)
    elif kind in {"spider", "beetle", "scorpion", "firefly"}:
        insect(s, kind)
    else:
        magical(s, kind)
    if equipment and kind in HUMANS.values() and kind != "golem":
        equipment_id, equipment_sprite = equipment
        s.palette = equipment_sprite["palette"]
        equipment_kind = equipment_id.removeprefix("arme_")
        hand = s.bones["hand.R"][0]
        anchor = (hand[0], -0.025, 0.63)
        weapon(
            s,
            "sword" if equipment_kind == "sword_shield" else equipment_kind,
            "hand.R",
            anchor,
        )
        if equipment_kind == "sword_shield":
            x = s.bones["hand.L"][0][0]
            s.fin(
                [
                    (x, -0.20, 0.97),
                    (x + 0.20, -0.20, 0.85),
                    (x + 0.15, -0.20, 0.54),
                    (x, -0.20, 0.43),
                    (x - 0.15, -0.20, 0.54),
                    (x - 0.20, -0.20, 0.85),
                ],
                3,
                "hand.L",
                0.09,
            )
            s.rod((x, -0.255, 0.57), (x, -0.255, 0.85), 0.025, 11, "hand.L")
            s.rod(
                (x - 0.10, -0.255, 0.75), (x + 0.10, -0.255, 0.75), 0.025, 11, "hand.L"
            )
            s.rod((x, -0.025, 0.56), (x, -0.025, 0.70), 0.030, 6, "hand.L")
            for height in (0.56, 0.70):
                s.rod((x, -0.155, height), (x, -0.025, height), 0.022, 6, "hand.L")
    if kind in HUMANS.values():
        # Compact the legs while preserving the original head volume: chibi scale.
        def compact(v):
            return (v[0], v[1], v[2] * 0.74 if v[2] <= 0.62 else v[2] - 0.1612)

        s.vertices = [compact(v) for v in s.vertices]
        s.bones = {
            name: (compact(head), compact(tail), parent)
            for name, (head, tail, parent) in s.bones.items()
        }
    result = s.finish()
    result[1]["source_sprite"] = identifier
    if kind in HUMANS.values():
        result[1]["rpg_sockets"] = json.dumps(
            {
                "hand." + side: {
                    "position": [s.bones["hand." + side][0][0], 0.63, 0.025]
                }
                for side in ("R", "L")
                if "hand." + side in s.bones
            }
        )
        result[1]["rpg_compact"] = True
    if identifier.startswith("arme_"):
        result[1]["rpg_grip"] = json.dumps([0, 0.12, 0])
        result[1]["rpg_keep_upright"] = kind == "bow"
    result[1]["rpg_body_colors"] = json.dumps([palette[3], palette[4]])
    return result, kind


def pose_action(arm, clip, t, equipment=None, family=None):
    wave, pulse = math.sin(t * math.tau), math.sin(t * math.pi)
    root, spine = arm.pose.bones["root"], arm.pose.bones.get("spine")
    translation = (0, 0, 0)
    if clip == "Idle":
        translation = (0, 0, 0.012 * wave)
        if spine:
            spine.scale = (1 + 0.015 * wave, 1 + 0.015 * wave, 1 + 0.02 * wave)
    elif clip == "Walk":
        translation = (0, 0, 0.025 * (1 - math.cos(t * 2 * math.tau)))
        for bone in arm.pose.bones:
            if "leg" in bone.name or "front" in bone.name or "rear" in bone.name:
                sign = -1 if bone.name.endswith("R") else 1
                if "rear" in bone.name:
                    sign *= -1
                bone.rotation_euler.x = sign * 0.48 * wave
            elif bone.name.startswith("arm."):
                bone.rotation_euler.x = (
                    0.55 if bone.name.endswith("R") else -0.55
                ) * wave
    elif clip == "Attack":
        translation = (0, -0.08 * pulse, 0)
        if spine:
            spine.rotation_euler.x = 0.17 * pulse
        for name in ("arm.R", "head", "claw.L", "claw.R"):
            bone = arm.pose.bones.get(name)
            if bone:
                bone.rotation_euler.x = (-1.4 if name == "arm.R" else -0.35) * pulse
    elif clip == "Hit":
        translation = (0, 0.09 * pulse, 0)
        if spine:
            spine.rotation_euler.x = -0.30 * pulse
    else:
        upright = family in set(HUMANS.values()) | {
            "mushroom",
            "plant",
            "ghost",
            "spirit",
            "flame",
        }
        rotation = Quaternion(
            Vector((1, 0, 0)) if upright else Vector((0, 1, 0)),
            (-math.pi / 2 if upright else math.pi) * t,
        )
        basis = root.bone.matrix_local.to_quaternion()
        root.rotation_euler = (basis.inverted() @ rotation @ basis).to_euler("XYZ")
        root.scale = (1, 1, 1) if upright else (1, 1 - 0.35 * t, 1)
        for bone in arm.pose.bones:
            if bone.name.startswith("leg") and not upright:
                bone.scale = (1, 1 - 0.35 * t, 1 - 0.25 * t)
    root.location = root.bone.matrix_local.to_3x3().inverted() @ Vector(translation)
    if equipment == "arme_bow" and clip != "Death":
        if clip == "Attack":
            arm.pose.bones["arm.R"].rotation_euler.x = -0.45 * pulse
        bpy.context.view_layer.update()
        hand = arm.pose.bones.get("hand.R")
        if hand:
            hand.matrix = (
                Matrix.Translation(hand.head)
                @ hand.bone.matrix_local.to_quaternion().to_matrix().to_4x4()
            )


def animate(arm, kind, equipment=None):
    arm.animation_data_create()
    for clip, duration in CLIPS.items():
        action = bpy.data.actions.new(arm.name + "_" + clip)
        arm.animation_data.action = action
        frames = sorted(set(range(1, duration + 2, 3)) | {duration + 1})
        for frame in frames:
            t = (frame - 1) / duration
            wave, pulse = math.sin(t * math.tau), math.sin(t * math.pi)
            for bone in arm.pose.bones:
                bone.rotation_mode = "XYZ"
                bone.rotation_euler = (0, 0, 0)
                bone.location = (0, 0, 0)
                bone.scale = (1, 1, 1)
            pose_action(arm, clip, t, equipment, kind)
            for bone in arm.pose.bones:
                if bone.name.startswith("wing") and clip in {"Idle", "Walk", "Attack"}:
                    bone.rotation_euler.x = (0.22 if clip == "Idle" else 0.55) * wave
                if bone.name == "tail" and clip != "Death":
                    bone.rotation_euler.z = 0.18 * wave
                if (
                    kind == "slime"
                    and bone.name == "spine"
                    and clip in {"Walk", "Attack"}
                ):
                    amount = 0.12 * wave if clip == "Walk" else -0.20 * pulse
                    bone.scale = (1 - amount / 2, 1 - amount / 2, 1 + amount)
                for path in ("location", "rotation_euler", "scale"):
                    bone.keyframe_insert(data_path=path, frame=frame, group=bone.name)
        arm.animation_data.action = None
        track = arm.animation_data.nla_tracks.new()
        track.name = clip
        strip = track.strips.new(clip, 1, action)
        strip.name = clip
        track.mute = clip != "Idle"
    bpy.context.scene.frame_set(1)


def material():
    global MATERIAL
    MATERIAL = bpy.data.materials.new("RPG_Matte_VertexColor")
    MATERIAL.use_nodes = True
    nodes = MATERIAL.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = 0.86
    shader.inputs["Metallic"].default_value = 0
    shader.inputs["Specular IOR Level"].default_value = 0.20
    vertex = nodes.new("ShaderNodeVertexColor")
    vertex.layer_name = "Color"
    MATERIAL.node_tree.links.new(vertex.outputs["Color"], shader.inputs["Base Color"])


def export_glb(arm, obj, destination):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    # glTF skinning uses joint world matrices. Keep the mesh at scene root so
    # consumers cannot mistakenly rely on an ignored parent transform.
    parent, world = obj.parent, obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = world
    try:
        bpy.ops.export_scene.gltf(
            filepath=str(destination),
            export_format="GLB",
            use_selection=True,
            export_animations=True,
            export_animation_mode="NLA_TRACKS",
            export_force_sampling=True,
            export_frame_range=False,
            export_extras=True,
            export_cameras=False,
            export_lights=False,
        )
    finally:
        obj.parent = parent
        obj.matrix_world = world


def render_setup():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = True
    scene.world = bpy.data.worlds.new("Pastel_Studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (
        0.55,
        0.63,
        0.72,
        1,
    )
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.45
    scene.view_settings.view_transform = "Standard"
    for position, energy, size in [((3, -4, 6), 450, 5), ((-4, -2, 3), 170, 4)]:
        data = bpy.data.lights.new("Softbox", "AREA")
        data.energy, data.shape, data.size = energy, "DISK", size
        light = bpy.data.objects.new("Softbox", data)
        scene.collection.objects.link(light)
        light.location = position
        light.rotation_euler = (
            (Vector((0, 0, 0.8)) - light.location).to_track_quat("-Z", "Y").to_euler()
        )
    camera = bpy.data.objects.new(
        "Preview_Camera", bpy.data.cameras.new("Preview_Camera")
    )
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.location = (3.4, -6, 3.2)
    camera.rotation_euler = (
        (Vector((0, 0, 0.85)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.55


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="dist/blender-rpg")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args(
        sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    )
    output = (ROOT / args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    source = ROOT / "projects/authored/content.json"
    catalog = json.loads(source.read_text(encoding="utf-8"))["content"]["sprites"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    bpy.context.preferences.filepaths.save_version = 0
    material()
    models, entries, entity_entries = [], {}, {}
    for identifier, sprite in catalog["assets"].items():
        if args.only and identifier not in args.only:
            continue
        (arm, obj), family = build_sprite(identifier, sprite)
        animated = not identifier.startswith(("arme_", "objet_"))
        if animated:
            animate(arm, family)
        destination = output / (identifier + ".glb")
        export_glb(arm, obj, destination)
        entries[identifier] = {
            "name": sprite["name"],
            "family": family,
            "file": destination.name,
            "source_sprite": identifier,
            "palette": sprite["palette"],
            "vertices": len(obj.data.vertices),
            "triangles": sum(len(p.vertices) - 2 for p in obj.data.polygons),
            "bones": len(arm.data.bones),
            "clips": list(CLIPS) if animated else [],
            "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        }
        models.append((arm, obj))
        obj.hide_render = True
    if not args.only:
        (output / "entities").mkdir(exist_ok=True)
        for target, identifier in catalog["bindings"].items():
            model_name = "entity_" + target.lower().replace(":", "_")
            weapon_id = catalog["equipment"].get(target)
            equipment = (weapon_id, catalog["assets"][weapon_id]) if weapon_id else None
            (arm, obj), family = build_sprite(
                identifier,
                catalog["assets"][identifier],
                model_name=model_name,
                equipment=equipment,
                tint=catalog["colors"].get(target),
                variant=target,
            )
            animated = not identifier.startswith("objet_")
            if animated:
                animate(arm, family, weapon_id)
            destination = output / "entities" / (model_name + ".glb")
            export_glb(arm, obj, destination)
            entity_entries[target] = {
                "file": "entities/" + destination.name,
                "source_sprite": identifier,
                "equipment": weapon_id,
                "tint": catalog["colors"].get(target),
                "clips": list(CLIPS) if animated else [],
                "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
            }
            models.append((arm, obj))
            obj.hide_render = True
    if args.render:
        render_setup()
        for _arm, obj in models:
            if obj.name.startswith("entity_") and obj.name not in {
                "entity_class_knight",
                "entity_class_mage",
                "entity_class_archer",
                "entity_class_priest",
                "entity_class_necromancien",
                "entity_ambient_merchant",
                "entity_mob_garde_gobelin",
            }:
                continue
            obj.hide_render = False
            bpy.context.scene.frame_set(1)
            bpy.context.scene.render.filepath = str(output / (obj.name + ".png"))
            bpy.ops.render.render(write_still=True)
            obj.hide_render = True
    # Keep an editable gallery. Exported meshes above retain a local origin.
    for i, (arm, obj) in enumerate(models):
        arm.location = ((i % 8) * 2.8, (i // 8) * 3.0, 0)
        obj.hide_render = False
    source_dir = ROOT / "projects/3d"
    source_dir.mkdir(parents=True, exist_ok=True)
    blend = source_dir / (
        "sprite_pack_pilot.blend" if args.only else "sprite_pack.blend"
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    manifest = {
        "blender": bpy.app.version_string,
        "source": "projects/authored/content.json#content.sprites",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "fps": FPS,
        "style": "Original chibi low-poly, matte sprite palettes, orthographic fantasy",
        "license": "CC0-1.0",
        "axes": {"Blender": "Z-up, forward -Y", "glTF": "Y-up, forward +Z"},
        "scale": "1 Blender unit = 1 metre; standard chibi humanoid approximately 1.5 m",
        "models": entries,
        "bindings": catalog["bindings"],
        "equipment": catalog["equipment"],
        "colors": catalog["colors"],
        "entities": entity_entries,
        "runtime_imported": True,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"RPG_PACK_READY {len(entries)} sprite models + {len(entity_entries)} equipped/tinted entities; {blend}",
        flush=True,
    )


if __name__ == "__main__":
    main()
