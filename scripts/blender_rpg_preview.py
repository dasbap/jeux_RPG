"""Create an original isometric scene and motion previews from the Blender pack."""

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import blender_rpg_pack as pack  # noqa: E402


def prop(name, kind, palette):
    s = pack.Sculpt(name, palette)
    s.bone("spine", (0, 0, 0), (0, 0, 0.1), "root")
    if kind == "tree":
        s.rod((0, 0, 0), (0, 0, 1.8), 0.12, "#705a3e", tip=0.08)
        for position, scale, color in [
            ((0, 0, 1.9), (0.68, 0.62, 0.56), "#688755"),
            ((-0.38, -0.04, 1.65), (0.46, 0.45, 0.45), "#76945c"),
            ((0.35, 0.12, 1.73), (0.45, 0.44, 0.48), "#5e8056"),
        ]:
            s.ball(position, scale, color, sides=9, rings=5)
    elif kind == "cypress":
        s.rod((0, 0, 0), (0, 0, 1.6), 0.08, "#705a3e")
        s.rod((0, 0, 0.65), (0, 0, 2.65), 0.36, "#557f63", tip=0.03, sides=7)
    elif kind == "rock":
        for position, scale in [
            ((0, 0, 0.25), (0.45, 0.35, 0.35)),
            ((0.4, 0.1, 0.13), (0.26, 0.25, 0.23)),
            ((-0.3, -0.2, 0.1), (0.20, 0.23, 0.15)),
        ]:
            s.ball(position, scale, "#aaa98e", sides=7, rings=4)
    elif kind == "bridge":
        for i in range(15):
            s.box((-1.4 + i * 0.2, 0, 0.25), (0.18, 1.25, 0.13), "#c29b65")
        for x in (-1.35, 0, 1.35):
            for y in (-0.65, 0.65):
                s.box((x, y, 0.55), (0.10, 0.10, 0.90), "#8c704e")
        for y in (-0.65, 0.65):
            s.rod((-1.5, y, 0.80), (1.5, y, 0.80), 0.045, "#b2915e")
            s.rod((-1.5, y, 0.48), (1.5, y, 0.48), 0.04, "#b2915e")
    elif kind == "tower":
        s.rod((0, 0, 0), (0, 0, 2.35), 0.68, "#d4c8a3", sides=12)
        for z in (0.12, 0.80, 1.50, 2.25):
            s.rod((0, 0, z), (0, 0, z + 0.10), 0.72, "#c0b38f", sides=12)
        for i in range(10):
            angle = i * math.tau / 10
            s.box(
                (math.cos(angle) * 0.62, math.sin(angle) * 0.62, 2.52),
                (0.22, 0.22, 0.43),
                "#d8cda8",
            )
        s.box((0, -0.685, 0.45), (0.39, 0.06, 0.82), "#796048")
        s.ball((0, -0.69, 0.86), (0.19, 0.035, 0.18), "#796048", sides=10, rings=4)
        for x, y in [(0.68, 0), (0, -0.69), (-0.68, 0)]:
            s.box(
                (x, y, 1.72),
                (0.10 if x == 0 else 0.04, 0.04 if x == 0 else 0.10, 0.30),
                "#71694e",
            )
        s.rod((0, 0, 2.4), (0, 0, 3.30), 0.025, "#705a3e")
        s.fin([(0, 0, 3.27), (0.45, 0, 3.12), (0, 0, 2.98)], "#bf6064")
    elif kind == "house":
        s.box((0, 0, 0.62), (1.5, 1.3, 1.24), "#e1d4ad")
        s.poly(
            [
                (-0.9, -0.8, 1.20),
                (0.9, -0.8, 1.20),
                (0.9, 0.8, 1.20),
                (-0.9, 0.8, 1.20),
                (-0.9, 0, 1.95),
                (0.9, 0, 1.95),
            ],
            [(0, 1, 5, 4), (4, 5, 2, 3), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)],
            "#a76e58",
        )
        s.box((0, -0.66, 0.40), (0.36, 0.055, 0.80), "#725b41")
        for x in (-0.50, 0.50):
            s.box((x, -0.665, 0.80), (0.26, 0.04, 0.33), "#647f80")
            s.box((x, -0.69, 0.80), (0.03, 0.03, 0.33), "#d5be85")
        for x in (-0.72, 0.72):
            s.box((x, -0.67, 0.62), (0.065, 0.04, 1.23), "#a38963")
    elif kind == "flowers":
        rng = random.Random(91)
        for _ in range(7):
            x, y = rng.uniform(-0.30, 0.30), rng.uniform(-0.25, 0.25)
            height = rng.uniform(0.16, 0.36)
            s.rod((x, y, 0), (x, y, height), 0.010, "#788d50", sides=5)
            s.ball(
                (x, y, height),
                (0.052, 0.052, 0.025),
                rng.choice(["#d96659", "#ad93bc", "#e4cf80"]),
                sides=6,
                rings=4,
            )
    else:
        s.rod((0, 0, 0), (0, 0, 0.80), 0.045, "#8e7754")
        s.box((0, 0, 0.69), (0.64, 0.10, 0.26), "#c6b48b")
        s.rod((-0.22, -0.06, 0.7), (0.22, -0.06, 0.7), 0.018, "#756849")
    return s.finish()


def scene_preview(directory):
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / "projects/3d/sprite_pack.blend"))
    for obj in bpy.data.objects:
        obj.hide_render = True
    pack.material()
    pack.render_setup()
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
    scene.cycles.samples = 48
    scene.render.film_transparent = False
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (
        0.62,
        0.79,
        0.81,
        1,
    )
    scene.camera.location = (11, -15, 13)
    scene.camera.rotation_euler = (
        (Vector((0, 0, 0.65)) - scene.camera.location)
        .to_track_quat("-Z", "Y")
        .to_euler()
    )
    scene.camera.data.ortho_scale = 16
    palette = [
        None,
        "#202435",
        "#414958",
        "#739747",
        "#a2c791",
        "#e2b58c",
        "#755039",
        "#f0d269",
        "#e4dcc0",
        "#b7ced9",
        "#93694b",
        "#d69e45",
        "#bf6064",
        "#9476bb",
        "#304e43",
        "#f4f4e9",
    ]
    environment = directory / "environment"
    environment.mkdir(exist_ok=True)
    prototypes = {}
    for kind in (
        "tree",
        "cypress",
        "rock",
        "bridge",
        "tower",
        "house",
        "flowers",
        "sign",
    ):
        arm, obj = prop("env_" + kind, kind, palette)
        pack.export_glb(arm, obj, environment / (kind + ".glb"))
        obj.hide_render = True
        prototypes[kind] = (arm, obj)

    def place(prototype, position, rotation=0, scale=1, name=None):
        original_arm, original_obj = prototype
        arm, obj = original_arm.copy(), original_obj.copy()
        scene.collection.objects.link(arm)
        scene.collection.objects.link(obj)
        obj.parent = arm
        obj.hide_render = False
        obj.modifiers["Skeleton"].object = arm
        arm.location, arm.rotation_euler.z, arm.scale = position, rotation, (scale,) * 3
        if name:
            arm.name, obj.name = name + "_rig", name
        return arm, obj

    floor = pack.Sculpt("River_Meadow", palette)
    floor.bone("spine", (0, 0, 0), (0, 0, 0.1), "root")
    floor.box((0, 0, -0.20), (12, 8, 0.35), "#b9bf72")
    floor.box((-0.8, 0, -0.012), (1.65, 8.02, 0.04), "#6bb7bc")
    for x in (-1.67, 0.07):
        floor.box((x, 0, 0.012), (0.13, 8.02, 0.06), "#ddd2a6")
    for x, width in [(-3.8, 3.9), (3.05, 5.8)]:
        floor.box((x, -0.85, 0.008), (width, 1.15, 0.025), "#d8ca9d")
    floor.box((2.45, 1.10, 0.015), (3.1, 2.6, 0.03), "#cbd08a")
    rng = random.Random(23)
    for _i in range(24):
        y, x = rng.uniform(-3.8, 3.8), rng.uniform(-1.4, -0.3)
        floor.rod((x, y, 0.022), (x + 0.26, y + 0.10, 0.022), 0.009, "#a0d1cf", sides=5)
    floor.finish()
    place(prototypes["bridge"], (-0.8, -0.85, -0.02))
    place(prototypes["tower"], (2.65, 1.05, 0), -0.16)
    place(prototypes["house"], (-3.5, 1.85, 0), 0.05)
    for x, y, kind, scale in [
        (-5.1, 2.9, "tree", 1.1),
        (-4.9, -2.4, "tree", 0.9),
        (-2.2, 3.1, "tree", 0.95),
        (4.7, 2.6, "tree", 1.15),
        (5.2, 0, "cypress", 0.95),
        (-5.2, 0.7, "tree", 0.9),
        (-1.9, -3.1, "cypress", 0.8),
        (0.8, 3.2, "tree", 0.8),
    ]:
        place(prototypes[kind], (x, y, 0), rng.uniform(-1, 1), scale)
    for _ in range(35):
        x, y = rng.uniform(-5.6, 5.6), rng.uniform(-3.5, 3.5)
        if (
            -1.9 < x < 0.3
            or abs(y + 0.85) < 0.70
            or math.hypot(x - 2.65, y - 1.05) < 1.1
        ):
            continue
        place(prototypes["flowers"], (x, y, 0.02), rng.random() * math.tau)
    for x, y in [(4.6, -1.9), (-2.4, -2.2), (0.7, 2.3), (-4.7, 0.2)]:
        place(prototypes["rock"], (x, y, 0), rng.random(), 0.6)
    place(prototypes["sign"], (0.4, -0.15, 0))
    for name, x, y, angle in [
        ("entity_class_knight", 0.7, -1.4, -0.4),
        ("entity_class_mage", 1.7, -0.9, 0.4),
        ("entity_class_archer", 3.8, -0.8, -0.6),
        ("entity_ambient_merchant", -3.5, -0.7, -0.4),
        ("entity_mob_garde_gobelin", 3.0, -2.7, 0.4),
        ("entity_mob_loup_gris", -3.4, -2.4, -0.5),
    ]:
        arm, obj = bpy.data.objects[name + "_rig"], bpy.data.objects[name]
        place((arm, obj), (x, y, 0.03), angle, 0.78, "Scene_" + name)
    scene.frame_set(1)
    scene.render.filepath = str(directory / "rosee_diorama.png")
    bpy.ops.render.render(write_still=True)
    for obj in scene.objects:
        obj.hide_set(obj.hide_render or obj.type == "ARMATURE")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.shading.type = "SOLID"
                area.spaces.active.shading.color_type = "VERTEX"
                area.spaces.active.overlay.show_overlays = False
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "projects/3d/rosee_diorama.blend"))


def animation_preview(directory, samples=12):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pack.render_setup()
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 384, 384
    scene.cycles.samples = 16
    bpy.ops.import_scene.gltf(
        filepath=str(directory / "entities/entity_class_knight.glb")
    )
    arm = next(obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")
    scene.render.film_transparent = True
    frames = directory / "motion"
    frames.mkdir(exist_ok=True)
    results = {}
    for clip in ("Idle", "Walk", "Attack", "Hit", "Death"):
        tracks = [
            track for track in arm.animation_data.nla_tracks if clip in track.name
        ]
        if not tracks:
            raise RuntimeError("Imported GLB has no " + clip + " track")
        arm.animation_data.action = None
        for track in arm.animation_data.nla_tracks:
            track.mute = track not in tracks
        duration = round(tracks[0].strips[0].frame_end)
        results[clip] = []
        for i in range(samples):
            frame = 1 + round((duration - 1) * i / (samples - 1))
            scene.frame_set(frame)
            name = f"{clip.lower()}_{i:02}.png"
            scene.render.filepath = str(frames / name)
            bpy.ops.render.render(write_still=True)
            results[clip].append(name)
    (frames / "frames.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Imported GLB: five animated clips rendered", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", default="dist/blender-rpg")
    parser.add_argument("--motion", action="store_true")
    parser.add_argument("--frames", type=int, default=12, choices=range(4, 25))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    directory = (ROOT / args.directory).resolve()
    if args.motion:
        animation_preview(directory, args.frames)
    else:
        scene_preview(directory)


if __name__ == "__main__":
    main()
