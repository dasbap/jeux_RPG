import json
import math
import re
from functools import lru_cache
from pathlib import Path

PACK = Path(__file__).parent / "web" / "models_3d_data.js"
PREFIX = "asset:"
NAMES = {
    "bank": "Banque",
    "forge": "Forge",
    "house_medieval": "Maison médiévale",
    "town_hall": "Mairie",
}


@lru_cache(maxsize=2)
def _catalog(path, stamp):
    source = path.read_text(encoding="utf-8")
    data = json.loads(source.split("globalThis.RPGModelData=", 1)[1].strip().rstrip(";"))
    return {
        alias[4:]: NAMES.get(alias[4:], alias[4:].replace("_", " ").capitalize())
        for alias in sorted(data["aliases"])
        if alias.startswith("env:") and re.fullmatch(r"[a-z0-9_]{1,64}", alias[4:])
    }


def catalog(path=PACK):
    try:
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
    return True
