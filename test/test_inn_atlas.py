import json
from pathlib import Path

from jeuxRPG.multiplayer.world_topology import compile_world


def test_city_service_points_do_not_overlap_existing_atlas_landmarks():
    root = Path(__file__).resolve().parents[1]
    maps = json.loads(
        (root / "projects/authored/world.json").read_text(encoding="utf-8")
    )
    inns = {
        s["id"] for data in maps.values() for s in data.get("sites", []) if s.get("inn")
    }
    places, *_ = compile_world(maps)
    for zone, place in places.items():
        if not any(point["id"] in inns for point in place["points"]):
            continue
        for i, a in enumerate(place["points"]):
            for b in place["points"][i + 1 :]:
                assert abs(a["x"] - b["x"]) >= 80 or abs(a["y"] - b["y"]) >= 70, (
                    zone,
                    a["id"],
                    b["id"],
                )
