import base64
import json
import math
import re
import struct
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

PACK = Path(__file__).parent / "web" / "models_3d_data.js"
SOLO_CATALOG = Path(__file__).parent / "solo_model_catalog.json"
PREFIX = "asset:"
NAMES = {
    "bank": "Banque",
    "forge": "Forge",
    "house_medieval": "Maison médiévale",
    "town_hall": "Mairie",
}


@lru_cache(maxsize=2)
def _pack(path, stamp):
    source = path.read_text(encoding="utf-8")
    return json.loads(
        source.split("globalThis.RPGModelData=", 1)[1].strip().rstrip(";")
    )


@lru_cache(maxsize=2)
def _catalog(path, stamp):
    data = _pack(path, stamp)
    return {
        alias[4:]: NAMES.get(alias[4:], alias[4:].replace("_", " ").capitalize())
        for alias in sorted(data["aliases"])
        if alias.startswith("env:") and re.fullmatch(r"[a-z0-9_]{1,64}", alias[4:])
    }


def catalog(path=PACK):
    try:
        if path == PACK and not path.exists() and SOLO_CATALOG.is_file():
            return json.loads(SOLO_CATALOG.read_text(encoding="utf-8"))
        return _catalog(path, path.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError, IndexError):
        return {}


def validate_asset(item):
    kind = item.get("kind")
    if not isinstance(kind, str) or not kind.startswith(PREFIX):
        return False
    if kind[len(PREFIX) :] not in catalog():
        raise ValueError(f"Modèle 3D absent du pack : {kind}")
    for key, low, high, default in (
        ("scale", 0.1, 4, 1),
        ("rotation", 0, 360, 0),
        ("elevation", -1, 4, 0),
    ):
        value = item.get(key, default)
        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not low <= value <= high
        ):
            raise ValueError(f"Paramètre de décor invalide : {key}")
    if type(item.get("solid", False)) is not bool:
        raise ValueError("Collision du décor invalide.")
    offsets = item.get("footprint", [[0, 0]])
    if (
        not isinstance(offsets, list)
        or not 1 <= len(offsets) <= 4096
        or any(
            not isinstance(p, list)
            or len(p) != 2
            or any(type(n) is not int or abs(n) > 64 for n in p)
            for p in offsets
        )
        or len({tuple(p) for p in offsets}) != len(offsets)
    ):
        raise ValueError("Emprise du décor invalide.")
    return True


def footprint(item):
    x, y = item["position"]
    return [[x + dx, y + dy] for dx, dy in item.get("footprint", [[0, 0]])]


def asset_offsets(item, path=PACK):
    data = _pack(path, path.stat().st_mtime_ns)
    model = data["models"][data["aliases"]["env:" + item["kind"][len(PREFIX) :]]]
    raw = base64.b64decode(model["vertices"])
    angle = math.radians(item.get("rotation", 0))
    scale = item.get("scale", 1)
    cosine, sine = math.cos(angle), math.sin(angle)
    points = []
    for x, _, z, *_ in struct.iter_unpack("<hhhbbbBBBB", raw):
        points.append(
            (
                (x * cosine + z * sine) * scale / 4096,
                (-x * sine + z * cosine) * scale / 4096,
            )
        )
    if not points:
        raise ValueError("Modèle 3D vide.")
    left, right = min(p[0] for p in points), max(p[0] for p in points)
    top, bottom = min(p[1] for p in points), max(p[1] for p in points)
    return [
        [x, y]
        for y in range(math.floor(top + 0.5), math.ceil(bottom + 0.5))
        for x in range(math.floor(left + 0.5), math.ceil(right + 0.5))
    ] or [[0, 0]]


def check_placement(data, item):
    cells = footprint(item)
    occupied = {
        tuple(cell) for obj in data.get("decorations", []) for cell in footprint(obj)
    }
    occupied.update(
        tuple(obj["position"])
        for field in ("sites", "exits", "spawners")
        for obj in data.get(field, [])
    )
    for field in ("cover", "blocked", "spawns", "water"):
        occupied.update(map(tuple, data.get(field, [])))
    for x, y in cells:
        if not (0 <= x < data["width"] and 0 <= y < data["height"]):
            raise ValueError("Le modèle dépasse de la carte.")
        if (x, y) in occupied:
            raise ValueError("Le modèle chevauche une case occupée.")


def remove_asset(data, item):
    if item.get("solid"):
        cells = footprint(item)
        data["cover"] = [p for p in data.get("cover", []) if p not in cells]
    data["decorations"].remove(item)


def add_asset(data, item):
    check_placement(data, item)
    data.setdefault("decorations", []).append(item)
    if item.get("solid"):
        data.setdefault("cover", []).extend(footprint(item))


def rotate_asset(data, point):
    result = deepcopy(data)
    item = next(
        (
            obj
            for obj in result.get("decorations", [])
            if obj["kind"].startswith(PREFIX) and point in footprint(obj)
        ),
        None,
    )
    if item is None:
        raise ValueError("Cliquez sur un modèle 3D déjà placé.")
    remove_asset(result, item)
    item["rotation"] = (item.get("rotation", 0) + 90) % 360
    item["footprint"] = asset_offsets(item)
    validate_asset(item)
    add_asset(result, item)
    return result
