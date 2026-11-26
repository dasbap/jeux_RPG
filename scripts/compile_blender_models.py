"""Compile the delivered GLB geometry and skeletal clips for the native WebGL client."""

import argparse
import base64
import hashlib
import json
import math
import struct
from pathlib import Path

from scripts.verify_blender_pack import accessor, load_glb

ROOT = Path(__file__).resolve().parents[1]


def srgb(value):
    value = max(0, min(1, value))
    return round(
        255
        * (12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055)
    )


def compile_model(path):
    doc, binary = load_glb(path)
    extras = next(
        (node.get("extras", {}) for node in doc["nodes"] if "mesh" in node), {}
    )
    nodes = []
    joint_nodes = {n for skin in doc.get("skins", []) for n in skin["joints"]}
    for i, node in enumerate(doc["nodes"]):
        if "matrix" in node:
            raise ValueError(f"Explicit node matrices are unsupported: {path}")
        nodes.append(
            {
                "t": node.get("translation", [0, 0, 0]),
                "r": node.get("rotation", [0, 0, 0, 1]),
                "s": node.get("scale", [1, 1, 1]),
                "parent": -1,
                "name": node.get("name", "") if i in joint_nodes else "",
            }
        )
    for i, node in enumerate(doc["nodes"]):
        for child in node.get("children", []):
            nodes[child]["parent"] = i
    geometry, indices, joints = bytearray(), [], []
    for node_index, node in enumerate(doc["nodes"]):
        if "mesh" not in node:
            continue
        first_joint = len(joints)
        if "skin" in node:
            skin = doc["skins"][node["skin"]]
            inverse = accessor(doc, binary, skin["inverseBindMatrices"])
            joints.extend(
                [[n, list(m)] for n, m in zip(skin["joints"], inverse, strict=True)]
            )
        else:
            joints.append(
                [node_index, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]]
            )
        for primitive in doc["meshes"][node["mesh"]]["primitives"]:
            if primitive.get("mode", 4) != 4:
                raise ValueError("Only triangle meshes are supported")
            attrs = primitive["attributes"]
            positions = accessor(doc, binary, attrs["POSITION"])
            normals = accessor(doc, binary, attrs["NORMAL"])
            colors = accessor(doc, binary, attrs["COLOR_0"])
            bones = (
                accessor(doc, binary, attrs["JOINTS_0"])
                if "skin" in node
                else [(0,)] * len(positions)
            )
            weights = (
                accessor(doc, binary, attrs["WEIGHTS_0"])
                if "skin" in node
                else [(1,)] * len(positions)
            )
            start = len(geometry) // 13
            for p, normal, color, bone, weight in zip(
                positions, normals, colors, bones, weights, strict=True
            ):
                influence = max(range(len(weight)), key=weight.__getitem__)
                if abs(weight[influence] - 1) > 0.002:
                    raise ValueError(
                        "This rigid low-poly pack requires one bone per vertex"
                    )
                q = [round(v * 4096) for v in p]
                if any(abs(v) > 32767 for v in q):
                    raise ValueError("Model exceeds quantization bounds")
                geometry.extend(
                    struct.pack(
                        "<hhhbbbBBBB",
                        *q,
                        *(round(max(-1, min(1, v)) * 127) for v in normal),
                        *(srgb(v) for v in color[:3]),
                        first_joint + bone[influence],
                    )
                )
            indices.extend(
                start + row[0] for row in accessor(doc, binary, primitive["indices"])
            )
    clips = {}
    for animation in doc.get("animations", []):
        tracks, duration = [], 0
        for channel in animation["channels"]:
            sample = animation["samplers"][channel["sampler"]]
            if sample.get("interpolation", "LINEAR") not in {"LINEAR", "STEP"}:
                raise ValueError(
                    "Only linear and quaternion interpolation is supported"
                )
            times = [row[0] for row in accessor(doc, binary, sample["input"])]
            values = accessor(doc, binary, sample["output"])
            duration = max(duration, times[-1])
            target, prop = channel["target"]["node"], channel["target"]["path"][0]
            if all(
                all(
                    abs(a - b) < 1e-6
                    for a, b in zip(row, nodes[target][prop], strict=True)
                )
                for row in values
            ):
                continue
            tracks.append(
                [target, prop, times, values, sample.get("interpolation", "LINEAR")]
            )
        clips[animation["name"]] = {"duration": duration, "tracks": tracks}
    return {
        "vertices": base64.b64encode(geometry).decode(),
        "indices": base64.b64encode(
            struct.pack("<" + "H" * len(indices), *indices)
        ).decode(),
        "nodes": nodes,
        "joints": joints,
        "clips": clips,
        "sockets": json.loads(extras.get("rpg_sockets", "{}")),
        "grip": json.loads(extras.get("rpg_grip", "null")),
        "compact": bool(extras.get("rpg_compact", False)),
        "keepUpright": bool(extras.get("rpg_keep_upright", False)),
        "bodyColors": json.loads(extras.get("rpg_body_colors", "null")),
    }


def rounded(value):
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Non-finite model data")
        return round(value, 6)
    if isinstance(value, (list, tuple)):
        return [rounded(item) for item in value]
    if isinstance(value, dict):
        return {key: rounded(item) for key, item in value.items()}
    return value


def build(directory, output):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    pack = {
        "version": 1,
        "source_sha256": manifest["source_sha256"],
        "models": {},
        "aliases": {},
        "entities": {},
        "palettes": {},
        "sources": {},
    }

    def add(alias, relative):
        path = directory / relative
        data = rounded(compile_model(path))
        encoded = json.dumps(data, separators=(",", ":"))
        key = hashlib.sha256(encoded.encode()).hexdigest()[:20]
        pack["models"][key] = data
        pack["aliases"][alias] = key
        pack["sources"][alias] = {
            "file": relative,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        return key

    for name, item in manifest["models"].items():
        add(name, item["file"])
        pack["palettes"][name] = item["palette"]
    for target, item in manifest["entities"].items():
        key = add("entity:" + target, item["file"])
        pack["entities"][target] = {
            "model": key,
            "body": item["source_sprite"],
            "weapon": item["equipment"] or "",
            "color": item["tint"] or pack["palettes"][item["source_sprite"]][3],
        }
    for path in sorted((directory / "environment").glob("*.glb")):
        add("env:" + path.stem, "environment/" + path.name)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        '"use strict";\n// Generated from original Blender GLB; scripts/compile_blender_models.py.\nglobalThis.RPGModelData='
        + json.dumps(pack, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    print(
        f"Blender runtime: {len(pack['aliases'])} assets, {len(pack['models'])} unique models, {output.stat().st_size:,} bytes"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=ROOT / "dist/blender-rpg")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "jeuxRPG/multiplayer/web/models_3d_data.js",
    )
    args = parser.parse_args()
    build(args.directory, args.output)
