import json
from copy import deepcopy
from pathlib import Path

import pytest

from jeuxRPG.multiplayer.map_assembly import (
    align,
    draw_grid,
    merge,
    positions,
    snap_to_grid,
)
from jeuxRPG.multiplayer.map_assets import validate


def maps():
    data = json.loads(
        (Path(__file__).resolve().parents[1] / "fixtures" / "fields.json").read_text()
    )
    for key, x in [("assembly_a", 10), ("assembly_b", 18)]:
        data[key] = {
            "id": "field_" + key,
            "name": key,
            "width": 8,
            "height": 6,
            "zone_id": "clearing",
            "world_origin": [x, 10],
            "cover": [],
            "blocked": [],
            "water": [],
            "paths": [],
            "bridges": [],
            "decorations": [],
            "spawns": [],
            "sites": [],
            "spawners": [],
            "exits": [
                {
                    "position": [0, 2],
                    "destination": "clearing",
                    "entry": [1, 10],
                    "name": "Sortie",
                }
            ],
        }
    return data


@pytest.mark.parametrize(
    "direction,gap,expected",
    [
        ("est", 0, [18, 10]),
        ("est", 5, [23, 10]),
        ("ouest", 0, [2, 10]),
        ("sud", 0, [10, 16]),
        ("nord", 0, [10, 4]),
        ("est", -2, [16, 10]),
    ],
)
def test_align_blocks_in_each_direction_with_spacing_and_overlap(
    direction, gap, expected
):
    data = maps()
    before = deepcopy(data)
    result = align(data, "assembly_b", "assembly_a", direction, gap)
    assert result["assembly_b"]["world_origin"] == expected
    assert data == before
    assert result["assembly_b"]["exits"] == data["assembly_b"]["exits"]


def test_merge_offsets_entities_patrols_and_external_arrivals():
    data = maps()
    data["assembly_b"].update(
        spawns=[[3, 3]],
        spawners=[
            {"position": [3, 3], "mob_id": "orc", "level": 5, "patrol": [[4, 3]]}
        ],
        sites=[
            {"position": [4, 4], "id": "guide", "name": "Guide", "dialogue": "Bonjour"}
        ],
    )
    data["clearing"]["exits"].append(
        {
            "position": [0, 10],
            "destination": "assembly_b",
            "entry": [1, 1],
            "name": "Vers bloc",
        }
    )
    before = deepcopy(data)
    result = merge(data, "assembly_a", "assembly_b")
    assert data == before
    assert "assembly_b" not in result
    combined = result["assembly_a"]
    assert (combined["width"], combined["height"]) == (16, 6)
    assert combined["spawns"] == [[11, 3]]
    assert combined["spawners"][0]["patrol"] == [[12, 3]]
    assert combined["sites"][0]["position"] == [12, 4]
    assert result["clearing"]["exits"][-1]["entry"] == [9, 1]
    assert result["clearing"]["exits"][-1]["destination"] == "assembly_a"
    validate(result)


def test_merge_with_negative_origin_offsets_target_and_removes_internal_passages():
    data = maps()
    data["assembly_b"]["world_origin"] = [2, 10]
    data["assembly_a"]["exits"].append(
        {
            "position": [7, 2],
            "destination": "assembly_b",
            "entry": [1, 2],
            "name": "Interne",
        }
    )
    data["clearing"]["exits"].append(
        {
            "position": [0, 10],
            "destination": "assembly_a",
            "entry": [1, 1],
            "name": "Externe",
        }
    )
    result = merge(data, "assembly_a", "assembly_b")
    assert result["assembly_a"]["world_origin"] == [2, 10]
    assert result["clearing"]["exits"][-1]["entry"] == [9, 1]
    assert all(g["destination"] == "clearing" for g in result["assembly_a"]["exits"])


def test_overlap_preserves_target_terrain_and_rejects_conflicting_spawners():
    data = maps()
    data["assembly_b"]["world_origin"] = [14, 10]
    data["assembly_b"].update(
        cover=[[0, 1]], decorations=[{"position": [0, 1], "kind": "tree"}]
    )
    result = merge(data, "assembly_a", "assembly_b")
    assert not result["assembly_a"]["cover"]
    assert not result["assembly_a"]["decorations"]
    data["assembly_a"]["spawns"] = [[5, 3]]
    data["assembly_b"]["spawns"] = [[1, 3]]
    with pytest.raises(ValueError, match="spawners"):
        merge(data, "assembly_a", "assembly_b")


@pytest.mark.parametrize("change", ["size", "zone", "core"])
def test_invalid_merge_is_atomic(change):
    data = maps()
    if change == "size":
        data["assembly_b"]["world_origin"] = [200, 10]
    elif change == "zone":
        data["assembly_b"]["zone_id"] = "rosee"
    before = deepcopy(data)
    with pytest.raises(ValueError):
        merge(data, "assembly_a", "clearing" if change == "core" else "assembly_b")
    assert before == data


def test_default_layout_is_stable_and_does_not_mutate():
    data = maps()
    del data["assembly_b"]["world_origin"]
    assert positions(data) == positions(data)
    assert "world_origin" not in data["assembly_b"]


def test_drag_snap_saves_one_undo_snapshot_and_keeps_local_data():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow

    data = maps()
    history, moves = [], []
    window = AssemblyWindow.__new__(AssemblyWindow)
    window.editor = SimpleNamespace(
        maps=data, remember=lambda: history.append(deepcopy(data))
    )
    window.selected = "assembly_a"
    window.scale = 8
    window.dragging = (0, 0, [10, 10], False)
    window.canvas = SimpleNamespace(
        canvasx=lambda x: x, canvasy=lambda y: y, move=lambda *args: moves.append(args)
    )
    window.drag(SimpleNamespace(x=17, y=7))
    window.drag(SimpleNamespace(x=25, y=17))
    assert len(history) == 1
    assert data["assembly_a"]["world_origin"] == [13, 12]
    assert data["assembly_a"]["exits"] == history[0]["assembly_a"]["exits"]
    assert moves[-1] == ("map:assembly_a", 8, 8)
    window.draw = lambda: None
    window.release(None)
    assert window.dragging is None
    assert window.last_dx == window.last_dy == 0


def test_press_selects_map_under_overlapping_connection_line():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow

    data = maps()
    items = [17, 23]
    tags = {17: ("map:assembly_a",), 23: ()}
    window = AssemblyWindow.__new__(AssemblyWindow)
    window.editor = SimpleNamespace(maps=data)
    window.canvas = SimpleNamespace(
        canvasx=lambda x: x,
        canvasy=lambda y: y,
        find_overlapping=lambda *coords: items,
        gettags=lambda item: tags[item],
    )
    window.link_source = None
    window.selected = "assembly_b"
    window.dragging = None
    window.info = SimpleNamespace(set=lambda value: None)

    window.press(SimpleNamespace(x=12, y=12))

    assert window.selected == "assembly_a"
    assert window.dragging == (12, 12, [10, 10], False)


def test_merge_preserves_implicit_spawner_level():
    data = maps()
    data["assembly_b"].update(level=8, spawns=[[3, 3]])
    result = merge(data, "assembly_a", "assembly_b")
    assert result["assembly_a"]["spawners"][0]["level"] == 8


@pytest.mark.parametrize(
    "biome,ground,cover",
    [
        ("cave", "#374250", "#48505a"),
        ("forest", "#294b35", "#344934"),
        ("village", "#667356", "#344934"),
    ],
)
def test_assembly_draw_uses_map_biome(biome, ground, cover):
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow

    rectangles = []
    data = {
        "room": {
            "name": "Salle",
            "width": 4,
            "height": 4,
            "biome": biome,
            "exits": [],
            "cover": [[1, 1]],
        }
    }
    window = AssemblyWindow.__new__(AssemblyWindow)
    window.editor = SimpleNamespace(maps=data)
    window.selected = "room"
    window.scale = 8
    window.choice = SimpleNamespace(configure=lambda **kwargs: None)
    window.selection = SimpleNamespace(set=lambda value: None)
    window.canvas = SimpleNamespace(
        delete=lambda value: None,
        create_rectangle=lambda *args, **kwargs: rectangles.append(kwargs),
        create_text=lambda *args, **kwargs: None,
        configure=lambda **kwargs: None,
        bbox=lambda value: (0, 0, 32, 32),
    )
    window.draw()
    assert [rectangle["fill"] for rectangle in rectangles] == [ground, cover]
    assert rectangles[0]["outline"] == "#ffdc83"


def test_world_grid_is_visible_at_cell_resolution_and_snapping_is_integer():
    from types import SimpleNamespace

    lines = []
    canvas = SimpleNamespace(
        create_line=lambda *args, **kwargs: lines.append((args, kwargs))
    )
    draw_grid(canvas, 16, (0, 0, 2, 2))
    assert len(lines) == 6
    assert all(value % 16 == 0 for args, _ in lines for value in args)
    assert snap_to_grid(12.6) == 13
    assert snap_to_grid(-12.6) == -13


def test_grid_major_lines_repeat_every_ten_cells_across_negative_coordinates():
    from types import SimpleNamespace

    lines = []
    canvas = SimpleNamespace(
        create_line=lambda *args, **kwargs: lines.append((args, kwargs))
    )
    draw_grid(canvas, 16, (-10, -10, 10, 10))
    vertical_major = [
        args[0] / 16
        for args, kwargs in lines
        if args[0] == args[2] and kwargs["fill"] == "#405166"
    ]
    horizontal_major = [
        args[1] / 16
        for args, kwargs in lines
        if args[1] == args[3] and kwargs["fill"] == "#405166"
    ]
    assert vertical_major == [-10, 0, 10]
    assert horizontal_major == [-10, 0, 10]


def test_drag_from_negative_origin_keeps_saved_and_displayed_positions_on_cells():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow

    data = maps()
    data["assembly_a"]["world_origin"] = [-10, -20]
    moves = []
    window = AssemblyWindow.__new__(AssemblyWindow)
    window.editor = SimpleNamespace(maps=data, remember=lambda: None)
    window.selected = "assembly_a"
    window.scale = 8
    window.dragging = (0, 0, [-10, -20], False)
    window.canvas = SimpleNamespace(
        canvasx=lambda x: x,
        canvasy=lambda y: y,
        move=lambda *args: moves.append(args),
    )
    window.drag(SimpleNamespace(x=-17, y=-25))
    assert data["assembly_a"]["world_origin"] == [-12, -23]
    assert moves == [("map:assembly_a", -16, -24)]


@pytest.mark.parametrize(
    "origin",
    [[100000, -100000], [-100000, 100000], [1000000, -1000000]],
)
def test_drag_snap_preserves_large_positive_and_negative_world_coordinates(origin):
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow

    data = maps()
    data["assembly_a"]["world_origin"] = list(origin)
    window = AssemblyWindow.__new__(AssemblyWindow)
    window.editor = SimpleNamespace(maps=data, remember=lambda: None)
    window.selected = "assembly_a"
    window.scale = 8
    window.dragging = (0, 0, list(origin), False)
    window.canvas = SimpleNamespace(
        canvasx=lambda x: x,
        canvasy=lambda y: y,
        move=lambda *args: None,
    )
    window.drag(SimpleNamespace(x=16, y=16))
    assert data["assembly_a"]["world_origin"] == [origin[0] + 2, origin[1] + 2]


def test_visible_grid_bounds_are_clipped_to_the_canvas_viewport():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow

    window = AssemblyWindow.__new__(AssemblyWindow)
    window.scale = 16
    window.bounds = (-10000, -10000, 10000, 10000)
    window.canvas = SimpleNamespace(
        canvasx=lambda x: 3200 + x,
        canvasy=lambda y: -1600 + y,
        winfo_width=lambda: 800,
        winfo_height=lambda: 800,
    )
    assert window._visible_grid_bounds() == (200, -100, 250, -50)


def test_grid_redraw_cost_depends_on_viewport_not_total_assembly_extent():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow, draw_grid

    window = AssemblyWindow.__new__(AssemblyWindow)
    window.scale = 16
    window.bounds = (-1000000, -1000000, 1000000, 1000000)
    window.canvas = SimpleNamespace(
        canvasx=lambda x: 3200 + x,
        canvasy=lambda y: -1600 + y,
        winfo_width=lambda: 800,
        winfo_height=lambda: 800,
    )
    lines = []
    canvas = SimpleNamespace(
        create_line=lambda *args, **kwargs: lines.append((args, kwargs))
    )
    draw_grid(canvas, window.scale, window._visible_grid_bounds())
    assert len(lines) == 102
    assert all(
        -1000000 <= coordinate / window.scale <= 1000000
        for args, _ in lines
        for coordinate in args
    )


def test_pan_redraws_grid_for_the_new_visible_world_region():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow

    offset = {"x": 3200, "y": -1600}
    calls = []
    canvas = SimpleNamespace(
        scan_dragto=lambda x, y, gain: (
            offset.update(x=4800, y=0),
            calls.append("pan"),
        ),
        canvasx=lambda x: offset["x"] + x,
        canvasy=lambda y: offset["y"] + y,
        winfo_width=lambda: 800,
        winfo_height=lambda: 800,
        delete=lambda tag: calls.append(("delete", tag)),
        create_line=lambda *args, **kwargs: calls.append(("line", args, kwargs)),
        tag_lower=lambda tag: calls.append(("lower", tag)),
    )
    window = AssemblyWindow.__new__(AssemblyWindow)
    window.canvas = canvas
    window.scale = 16
    window.bounds = (-10000, -10000, 10000, 10000)
    window.pan(SimpleNamespace(x=10, y=20))
    assert calls[0] == "pan"
    assert calls[1] == ("delete", "grid")
    assert calls[-1] == ("lower", "grid")
    first_line = next(
        call for call in calls if isinstance(call, tuple) and call[0] == "line"
    )
    assert first_line[1][0] == 300 * 16


def test_horizontal_scrollbar_redraws_grid_for_the_new_visible_world_region():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow

    data = maps()
    before = deepcopy(data)
    offset = {"x": 3200, "y": -1600}
    calls = []

    def xview(*args):
        calls.append(("xview", args))
        offset["x"] = 4800

    canvas = SimpleNamespace(
        xview=xview,
        yview=lambda *args: calls.append(("yview", args)),
        canvasx=lambda x: offset["x"] + x,
        canvasy=lambda y: offset["y"] + y,
        winfo_width=lambda: 800,
        winfo_height=lambda: 800,
        delete=lambda tag: calls.append(("delete", tag)),
        create_line=lambda *args, **kwargs: calls.append(("line", args, kwargs)),
        tag_lower=lambda tag: calls.append(("lower", tag)),
    )
    window = AssemblyWindow.__new__(AssemblyWindow)
    window.canvas = canvas
    window.scale = 16
    window.bounds = (-10000, -10000, 10000, 10000)
    window.editor = SimpleNamespace(maps=data)

    window.scroll_x("moveto", 0.515)

    assert calls[0] == ("xview", ("moveto", 0.515))
    assert not any(call[0] == "yview" for call in calls)
    assert calls[1] == ("delete", "grid")
    assert calls[-1] == ("lower", "grid")
    lines = [call[1] for call in calls if call[0] == "line"]
    assert len(lines) == 102
    assert min(args[0] for args in lines) == 300 * 16
    assert max(args[0] for args in lines) == 350 * 16
    assert min(args[1] for args in lines) == -100 * 16
    assert max(args[1] for args in lines) == -50 * 16
    assert window._visible_grid_bounds() == (300, -100, 350, -50)
    assert window.bounds == (-10000, -10000, 10000, 10000)
    assert data == before


def test_resize_redraws_grid_for_recalculated_viewport_without_moving_maps():
    from types import SimpleNamespace

    from jeuxRPG.multiplayer.map_assembly import AssemblyWindow

    data = maps()
    before = deepcopy(data)
    size = {"width": 800, "height": 800}
    calls = []
    canvas = SimpleNamespace(
        canvasx=lambda x: 3200 + x,
        canvasy=lambda y: -1600 + y,
        winfo_width=lambda: size["width"],
        winfo_height=lambda: size["height"],
        delete=lambda tag: calls.append(("delete", tag)),
        create_line=lambda *args, **kwargs: calls.append(("line", args, kwargs)),
        tag_lower=lambda tag: calls.append(("lower", tag)),
    )
    window = AssemblyWindow.__new__(AssemblyWindow)
    window.canvas = canvas
    window.scale = 16
    window.bounds = (-10000, -10000, 10000, 10000)
    window.editor = SimpleNamespace(maps=data)
    assert window._visible_grid_bounds() == (200, -100, 250, -50)

    size.update(width=1600, height=1200)
    calls.clear()
    window.viewport_changed(SimpleNamespace(width=1600, height=1200))

    assert window._visible_grid_bounds() == (200, -100, 300, -25)
    assert calls[0] == ("delete", "grid")
    assert calls[-1] == ("lower", "grid")
    lines = [call[1] for call in calls if call[0] == "line"]
    assert len(lines) == 101 + 76
    assert (min(args[0] for args in lines), max(args[0] for args in lines)) == (
        200 * 16,
        300 * 16,
    )
    assert (min(args[1] for args in lines), max(args[1] for args in lines)) == (
        -100 * 16,
        -25 * 16,
    )
    assert window.bounds == (-10000, -10000, 10000, 10000)
    assert data == before
