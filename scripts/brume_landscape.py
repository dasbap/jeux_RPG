"""Deterministic terrain primitives for the authored Brume road and coastline."""

import math
from random import Random

from scripts.expand_rosee import decor, room


def carve(data, points, radius=1):
    roads = set(map(tuple, data.get("paths", [])))
    cells = {
        (x + dx, y + dy)
        for x, y in points
        for dx in range(-radius, radius + 1)
        for dy in range(-radius, radius + 1)
        if 0 <= x + dx < data["width"] and 0 <= y + dy < data["height"]
    }
    water = set(map(tuple, data.get("water", [])))
    bridges = set(map(tuple, data.get("bridges", []))) | (cells & water)
    for field in ("cover", "blocked"):
        data[field] = [p for p in data.get(field, []) if tuple(p) not in cells]
    data["decorations"] = [
        d for d in data.get("decorations", []) if tuple(d["position"]) not in cells
    ]
    data["paths"] = [list(p) for p in sorted(roads | cells)]
    data["bridges"] = [list(p) for p in sorted(bridges)]


def line(a, b):
    x, y = a
    tx, ty = b
    return [(px, y) for px in range(min(x, tx), max(x, tx) + 1)] + [
        (tx, py) for py in range(min(y, ty), max(y, ty) + 1)
    ]


def water_cells(data, style):
    width, height = data["width"], data["height"]

    def wet(x, y):
        wave = round(math.sin(y / 5) * 2)
        if style in ("river", "ravine"):
            return abs(x - width // 2 - wave) <= (4 if style == "ravine" else 2)
        if style == "lake":
            return ((x - width * 0.58) / (width * 0.29)) ** 2 + (
                (y - height * 0.48) / (height * 0.34)
            ) ** 2 < 1
        if style == "delta":
            return y > height * 0.68 or abs(x - width // 2 - wave) < 5
        if style in ("beach", "port"):
            return x >= width * (0.65 if style == "port" else 0.7) + wave
        if style in ("ocean", "island"):
            islands = [(width * 0.48, height * 0.52, width * 0.17, height * 0.24)]
            if style == "ocean":
                islands += [
                    (width * 0.79, height * 0.25, 8, 7),
                    (width * 0.82, height * 0.81, 9, 6),
                ]
            else:
                islands = [(width / 2, height / 2, width * 0.37, height * 0.36)]
            return not any(
                ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1
                for cx, cy, rx, ry in islands
            )
        return False

    return [[x, y] for y in range(height) for x in range(width) if wet(x, y)]


def landscape(key, name, zone, width, height, biome, level, style="forest"):
    data = room(key, name, zone, width, height, biome, level)
    data["terrain_version"] = 3
    data["water"] = water_cells(data, style)
    data["blocked"] = [p[:] for p in data["water"]]
    if biome == "cave":
        for y in range(height):
            for x in range(width):
                if x in (0, width - 1) or y in (0, height - 1):
                    decor(data, (x, y), "rock")
    rng = Random("brume-coast-v1:" + key)
    water = set(map(tuple, data["water"]))
    density = 0.13 if biome == "forest" else 0.065
    for y in range(2, height - 2):
        for x in range(2, width - 2):
            if (x, y) in water:
                continue
            if rng.random() < density:
                kind = "rock" if biome in ("cave", "mountain", "ocean") else "tree"
                if style in ("beach", "island", "port"):
                    kind = "rock"
                decor(data, (x, y), kind)
            elif rng.random() < 0.035 and biome == "forest":
                decor(data, (x, y), "flowers", False)
    cy = height // 2
    spine = [
        (x, cy + round(math.sin(x / width * math.pi * 2) * 3)) for x in range(width)
    ]
    if style in ("ocean", "island"):
        spine = [(x, cy) for x in range(width // 2 + 1)]
    carve(data, spine)
    if style == "ravine":
        cliffs(data)
    return data


def cliffs(data):
    roads = set(map(tuple, data["paths"]))
    solids = set(map(tuple, data["cover"]))
    for y in range(2, data["height"] - 2):
        center = data["width"] // 2 + round(math.sin(y / 5) * 2)
        for x in (center - 7, center + 7):
            if (x, y) not in roads | solids:
                decor(data, (x, y), "rock")
                solids.add((x, y))


def connect(maps, source, point, target, target_point):
    for origin, destination, position, arrival in (
        (source, target, point, target_point),
        (target, source, target_point, point),
    ):
        data, other = maps[origin], maps[destination]
        inside = [
            max(2, min(other["width"] - 3, arrival[0])),
            max(2, min(other["height"] - 3, arrival[1])),
        ]
        data["exits"].append(
            {
                "position": list(position),
                "destination": destination,
                "entry": inside,
                "name": other["name"],
                "travel_minutes": 0,
                "world_exit": False,
            }
        )
        carve(data, line(position, (data["width"] // 2, data["height"] // 2)))
        carve(other, line(inside, (other["width"] // 2, other["height"] // 2)))


def seed_creatures(data, mob_id, count=2):
    water = set(map(tuple, data["water"])) - set(map(tuple, data["bridges"]))
    cover = set(map(tuple, data["cover"]))
    candidates = [
        p
        for p in data["paths"]
        if tuple(p) not in water | cover
        and 5 < p[0] < data["width"] - 6
        and 4 < p[1] < data["height"] - 5
    ]
    if not candidates:
        return
    chosen = candidates[:: max(1, len(candidates) // count)][:count]
    for point in chosen:
        data["spawns"].append(point[:])
        data["spawners"].append(
            {"position": point[:], "mob_id": mob_id, "level": data["level"], "count": 1}
        )
