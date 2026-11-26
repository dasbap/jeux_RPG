"""Inspect exported GLB geometry, skeletons, motion and catalogue coverage."""

import argparse
import hashlib
import json
import math
import struct
from pathlib import Path

COMPONENTS = {
    5120: ("b", 1),
    5121: ("B", 1),
    5122: ("h", 2),
    5123: ("H", 2),
    5125: ("I", 4),
    5126: ("f", 4),
}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load_glb(path):
    raw = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", raw)
    if magic != b"glTF" or version != 2 or length != len(raw):
        raise ValueError(f"Invalid GLB header: {path}")
    position, document, binary = 12, None, b""
    while position < len(raw):
        size, kind = struct.unpack_from("<I4s", raw, position)
        if position + 8 + size > len(raw):
            raise ValueError("GLB chunk exceeds file")
        chunk = raw[position + 8 : position + 8 + size]
        if kind == b"JSON":
            document = json.loads(chunk)
        elif kind == b"BIN\x00":
            binary = chunk
        position += 8 + size
    if document is None:
        raise ValueError("No glTF JSON")
    return document, binary


def accessor(document, binary, index):
    item = document["accessors"][index]
    view = document["bufferViews"][item["bufferView"]]
    code, size = COMPONENTS[item["componentType"]]
    width = WIDTHS[item["type"]]
    start = view.get("byteOffset", 0) + item.get("byteOffset", 0)
    stride = view.get("byteStride", width * size)
    if (
        item["count"]
        and start + (item["count"] - 1) * stride + width * size
        > view.get("byteOffset", 0) + view["byteLength"]
    ):
        raise ValueError("Accessor exceeds buffer view")
    result = [
        struct.unpack_from("<" + code * width, binary, start + i * stride)
        for i in range(item["count"])
    ]
    if item.get("normalized"):
        maximum = {5120: 127, 5121: 255, 5122: 32767, 5123: 65535}[
            item["componentType"]
        ]
        result = [tuple(max(-1, value / maximum) for value in row) for row in result]
    if any(not math.isfinite(value) for row in result for value in row):
        raise ValueError("Non-finite accessor")
    return result


def inspect(path, expected_clips):
    doc, binary = load_glb(path)
    if any("uri" in buffer for buffer in doc.get("buffers", [])) or doc.get("images"):
        raise ValueError("Pack must be self-contained and texture-free")
    vertices = triangles = 0
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attributes = primitive["attributes"]
            points = accessor(doc, binary, attributes["POSITION"])
            weights = accessor(doc, binary, attributes["WEIGHTS_0"])
            if any(abs(sum(row) - 1) > 0.002 for row in weights):
                raise ValueError("Skin weights do not sum to one")
            if "COLOR_0" not in attributes:
                raise ValueError("Sprite palette vertex colors missing")
            indices = [row[0] for row in accessor(doc, binary, primitive["indices"])]
            if max(indices) >= len(points) or len(indices) % 3:
                raise ValueError("Invalid triangle indices")
            for i in range(0, len(indices), 3):
                a, b, c = (points[indices[i + j]] for j in range(3))
                ab, ac = (
                    [b[j] - a[j] for j in range(3)],
                    [c[j] - a[j] for j in range(3)],
                )
                cross = (
                    ab[1] * ac[2] - ab[2] * ac[1],
                    ab[2] * ac[0] - ab[0] * ac[2],
                    ab[0] * ac[1] - ab[1] * ac[0],
                )
                if sum(v * v for v in cross) < 1e-16:
                    raise ValueError("Degenerate triangle")
            vertices += len(points)
            triangles += len(indices) // 3
    if triangles > 8000:
        raise ValueError(f"Triangle budget exceeded: {triangles}")
    names = [animation.get("name") for animation in doc.get("animations", [])]
    if sorted(names) != sorted(expected_clips):
        raise ValueError(f"Animation clips differ: {names}")
    for animation in doc.get("animations", []):
        moves = False
        for channel in animation["channels"]:
            sampler = animation["samplers"][channel["sampler"]]
            times = accessor(doc, binary, sampler["input"])
            values = accessor(doc, binary, sampler["output"])
            if any(a[0] >= b[0] for a, b in zip(times, times[1:], strict=False)):
                raise ValueError("Animation time is not increasing")
            if len(times) != len(values):
                raise ValueError("Animation sample counts differ")
            moves |= any(
                any(abs(a - b) > 1e-5 for a, b in zip(row, values[0], strict=True))
                for row in values[1:]
            )
            if animation["name"] in {"Idle", "Walk"}:
                # Opposite quaternion signs can represent the same rotation.
                if channel["target"]["path"] == "rotation":
                    dot = sum(a * b for a, b in zip(values[0], values[-1], strict=True))
                    matches = abs(abs(dot) - 1) < 0.0001
                else:
                    matches = all(
                        abs(a - b) < 0.0001
                        for a, b in zip(values[0], values[-1], strict=True)
                    )
                if not matches:
                    raise ValueError("Loop endpoints differ")
        if not moves:
            raise ValueError("Clip contains no motion")
    return {
        "file": str(path),
        "vertices": vertices,
        "triangles": triangles,
        "skins": len(doc.get("skins", [])),
        "clips": names,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", default="dist/blender-rpg")
    args = parser.parse_args()
    root = Path(args.directory)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    reports = []
    entries = (
        list(manifest["models"].values())
        + list(manifest.get("entities", {}).values())
        + list(manifest.get("environment", {}).values())
    )
    for entry in entries:
        path = root / entry["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Hash mismatch: {path}")
        reports.append(inspect(path, entry["clips"]))
    if manifest.get("entities") and set(manifest["entities"]) != set(
        manifest["bindings"]
    ):
        raise ValueError("An existing entity binding has no model")
    result = {
        "files": len(reports),
        "animations": sum(len(row["clips"]) for row in reports),
        "max_triangles": max(row["triangles"] for row in reports),
        "reports": reports,
    }
    (root / "validation.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {key: value for key, value in result.items() if key != "reports"}, indent=2
        )
    )


if __name__ == "__main__":
    main()
