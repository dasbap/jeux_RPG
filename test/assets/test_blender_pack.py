"""Animation/geometry gates must reject corrupt assets without requiring Blender."""

import json
import struct

import pytest

from scripts.verify_blender_pack import inspect


def fixture_glb(path, *, weight=1.0, loop_end=0.0, quaternion=False):
    binary = bytearray()
    views, accessors = [], []

    def attribute(rows, width, kind, component=5126):
        offset = len(binary)
        code = "f" if component == 5126 else "H"
        for row in rows:
            binary.extend(struct.pack("<" + code * width, *row))
        views.append(
            {"buffer": 0, "byteOffset": offset, "byteLength": len(binary) - offset}
        )
        while len(binary) % 4:
            binary.append(0)
        accessors.append(
            {
                "bufferView": len(views) - 1,
                "componentType": component,
                "count": len(rows),
                "type": kind,
            }
        )
        return len(accessors) - 1

    position = attribute([(0, 0, 0), (1, 0, 0), (0, 1, 0)], 3, "VEC3")
    weights = attribute([(weight, 0, 0, 0)] * 3, 4, "VEC4")
    colors = attribute([(1, 1, 1, 1)] * 3, 4, "VEC4")
    indices = attribute([(0,), (1,), (2,)], 1, "SCALAR", 5123)
    times = attribute([(0,), (0.5,), (1,)], 1, "SCALAR")
    values = (
        [(0, 0, 0, 1), (0.3, 0, 0, 0.9539392), (0, 0, 0, -1)]
        if quaternion
        else [(0, 0, 0), (0, 0.1, 0), (0, loop_end, 0)]
    )
    motion = attribute(values, 4 if quaternion else 3, "VEC4" if quaternion else "VEC3")
    document = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": views,
        "accessors": accessors,
        "nodes": [{"name": "root"}],
        "meshes": [
            {
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": position,
                            "WEIGHTS_0": weights,
                            "COLOR_0": colors,
                        },
                        "indices": indices,
                    }
                ]
            }
        ],
        "animations": [
            {
                "name": "Idle",
                "samplers": [{"input": times, "output": motion}],
                "channels": [
                    {
                        "sampler": 0,
                        "target": {
                            "node": 0,
                            "path": "rotation" if quaternion else "translation",
                        },
                    }
                ],
            }
        ],
    }
    payload = json.dumps(document).encode()
    payload += b" " * (-len(payload) % 4)
    size = 12 + 8 + len(payload) + 8 + len(binary)
    path.write_bytes(
        struct.pack("<4sII", b"glTF", 2, size)
        + struct.pack("<I4s", len(payload), b"JSON")
        + payload
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )
    return path


def test_valid_motion_and_antipodal_quaternions_form_closed_loops(tmp_path):
    for quaternion in (False, True):
        path = fixture_glb(tmp_path / "valid.glb", quaternion=quaternion)
        assert inspect(path, ["Idle"])["triangles"] == 1


def test_unnormalized_skin_weights_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="Skin weights"):
        inspect(fixture_glb(tmp_path / "bad.glb", weight=0.5), ["Idle"])


def test_discontinuous_loop_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Loop endpoints"):
        inspect(fixture_glb(tmp_path / "bad.glb", loop_end=0.4), ["Idle"])


def test_missing_clip_and_truncated_file_are_rejected(tmp_path):
    path = fixture_glb(tmp_path / "bad.glb")
    with pytest.raises(ValueError, match="clips differ"):
        inspect(path, ["Walk"])
    path.write_bytes(path.read_bytes()[:-4])
    with pytest.raises(ValueError, match="header"):
        inspect(path, ["Idle"])
