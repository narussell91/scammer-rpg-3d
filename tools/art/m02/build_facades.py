"""Footprint-edge facades for the Broome / Orchard slice.

Each wall is built on the classified edge. The shell is not a rectangle rotated
onto the lot. Windows, doors and fire escapes live in that edge's frame:
tangent along the edge, up, and the outward normal from the classifier.

Decorative geometry is visual only. Collision stays on the surveyed meshes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))

from meshlib import TILE_M, UP, City, godot_from_en, length, unit, write_glb, yaw_for_plus_z
from textures import material_specs, write_textures

ROOT = Path(__file__).resolve().parents[3]
REGISTER = ROOT / "world" / "buildings" / "generated" / "m02" / "BUILDING_STYLE_REGISTER.json"
BUILDINGS = ROOT / "world" / "geography" / "normalized" / "buildings.geojson"
STAGING = ROOT / "world" / "buildings" / "generated" / "m02" / "staging"
OUTPUT = ROOT / "world" / "buildings" / "generated" / "m02" / "facades.glb"


def layout_windows(length: float, win_w: float, margin: float, max_n: int, pairs: bool) -> tuple[list[float], float]:
    """Return window centers and the width actually used.

    Even counts are two close windows, then a wider gap, matching the
    approved four-bay tenement rather than a single even grid.
    """
    usable = length - 2 * margin
    if usable < 0.75:
        return [], win_w
    inner = 0.40
    between0 = 1.05
    best = None
    limit = max_n
    for count in range(1, limit + 1):
        if pairs and count % 2 == 0:
            pair_count = count // 2
            total = count * win_w + pair_count * inner + max(0, pair_count - 1) * between0
            kind = "pairs"
        else:
            if pairs and count > 1 and count % 2:
                continue
            gap = 0.72
            total = count * win_w + max(0, count - 1) * gap
            kind = "row"
        if total <= usable + 1e-6:
            best = (count, total, kind)
    if best is None:
        shrunk = min(win_w, max(0.7, usable * 0.62))
        return [length * 0.5], shrunk
    count, total, kind = best
    extra = usable - total
    if kind == "pairs":
        pair_count = count // 2
        gaps = pair_count - 1
        if gaps <= 0:
            side = margin + extra * 0.5
            between = 0.0
        else:
            grow = min(extra * 0.65, gaps * 1.15)
            between = between0 + grow / gaps
            side = margin + (extra - grow) * 0.5
        centers = []
        x = side
        for pair in range(pair_count):
            centers.append(x + win_w * 0.5)
            x += win_w + inner
            centers.append(x + win_w * 0.5)
            x += win_w
            if pair < pair_count - 1:
                x += between
        return centers, win_w
    gap = 0.72
    gaps = count - 1
    if gaps:
        gap += extra / gaps
    side = margin
    centers = []
    x = side
    for _ in range(count):
        centers.append(x + win_w * 0.5)
        x += win_w + gap
    return centers, win_w


def _frame(edge):
    start = godot_from_en(edge["a"][0], edge["a"][1], 0.0)
    end = godot_from_en(edge["b"][0], edge["b"][1], 0.0)
    tangent = unit(end - start)
    outward = unit(godot_from_en(edge["outward_en"][0], edge["outward_en"][1], 0.0))
    span = float(edge["length_m"])
    return start, tangent, outward, span


def _point(origin, tangent, outward, u, y, n=0.0):
    return origin + tangent * u + UP * y + outward * n


def _window_size(archetype: str, floor_h: float) -> tuple[float, float, float]:
    if archetype == "commercial_loft":
        width, height = 1.55, min(2.15, floor_h - 0.7)
    elif archetype == "narrow_tenement":
        width, height = 0.92, min(1.55, floor_h - 0.75)
    elif archetype == "exception":
        width, height = 1.25, min(1.6, floor_h - 0.8)
    else:
        width, height = 1.12, min(1.7, floor_h - 0.7)
    height = max(1.15, height)
    sill = max(0.72, min(0.98, floor_h * 0.30))
    if sill + height > floor_h - 0.28:
        height = floor_h - 0.28 - sill
    return width, height, sill


def _add_opening_depth(city, node, origin, tangent, outward, u0, u1, y0, y1, recess, glass, stone, full: bool):
    # Jambs close the hole so the opening reads as a recess, not a missing polygon.
    city.add_panel(node, stone, origin, tangent, -tangent, y0, y1, u0 - recess, u0, 1.0, 0.0) if False else None
    # Left jamb faces +tangent (into the opening). Rebuild with explicit quads.
    def corner(u, y, n):
        return _point(origin, tangent, outward, u, y, n)

    faces = [
        (tangent, [corner(u0, y0, 0), corner(u0, y1, 0), corner(u0, y1, -recess), corner(u0, y0, -recess)]),
        (-tangent, [corner(u1, y0, -recess), corner(u1, y1, -recess), corner(u1, y1, 0), corner(u1, y0, 0)]),
        (-UP, [corner(u0, y1, 0), corner(u1, y1, 0), corner(u1, y1, -recess), corner(u0, y1, -recess)]),
        (UP, [corner(u0, y0, -recess), corner(u1, y0, -recess), corner(u1, y0, 0), corner(u0, y0, 0)]),
    ]
    for hint, corners in faces:
        city.add_quad(node, stone, corners, [(0, 0), (1, 0), (1, 1), (0, 1)], hint)
    glass_n = -recess + 0.012
    city.add_quad(
        node,
        glass,
        [corner(u0 + 0.03, y0 + 0.03, glass_n), corner(u1 - 0.03, y0 + 0.03, glass_n), corner(u1 - 0.03, y1 - 0.03, glass_n), corner(u0 + 0.03, y1 - 0.03, glass_n)],
        [(0, 0), (1, 0), (1, 1), (0, 1)],
        outward,
    )
    if not full:
        return
    # Stone surround and a projecting sill, proud of the brick so they catch the light.
    city.add_box(
        node,
        stone,
        corner((u0 + u1) * 0.5, y0, 0.07),
        tangent,
        outward,
        UP,
        (u1 - u0) + 0.22,
        0.30,
        0.12,
    )
    frame = 0.07
    city.add_box(node, stone, corner((u0 + u1) * 0.5, y1 + frame * 0.4, 0.03), tangent, UP, outward, (u1 - u0) + 0.16, frame, 0.06)
    for u in (u0 - frame * 0.35, u1 + frame * 0.35):
        city.add_box(node, stone, corner(u, (y0 + y1) * 0.5, 0.03), tangent, UP, outward, frame, (y1 - y0) + 0.08, 0.06)


def _tenant_entry(city, node, origin, tangent, outward, u0, u1, ground_h):
    door_top = min(2.28, ground_h - 0.85)
    transom_top = min(ground_h - 0.35, door_top + 0.42)
    recess = 0.32
    _add_opening_depth(city, node, origin, tangent, outward, u0, u1, 0.04, transom_top, recess, "glass", "stone", False)
    def corner(u, y, n):
        return _point(origin, tangent, outward, u, y, n)
    city.add_box(node, "door", corner((u0 + u1) * 0.5, door_top * 0.48, -recess + 0.04), tangent, UP, outward, (u1 - u0) - 0.16, door_top * 0.86, 0.05)
    city.add_box(node, "glass", corner((u0 + u1) * 0.5, door_top * 0.72, -recess + 0.07), tangent, UP, outward, (u1 - u0) - 0.42, 0.55, 0.02)
    city.add_box(node, "glass", corner((u0 + u1) * 0.5, (door_top + transom_top) * 0.5, -recess + 0.05), tangent, UP, outward, (u1 - u0) - 0.18, transom_top - door_top - 0.06, 0.02)
    city.add_box(node, "brass", corner(u1 - 0.18, 1.05, -recess + 0.09), tangent, UP, outward, 0.04, 0.16, 0.06)
    city.add_box(node, "stone", corner((u0 + u1) * 0.5, 0.05, -0.08), tangent, outward, UP, (u1 - u0) + 0.1, 0.42, 0.12)
    for u in (u0 - 0.06, u1 + 0.06):
        city.add_box(node, "stone", corner(u, transom_top * 0.5, 0.04), tangent, UP, outward, 0.14, transom_top, 0.16)


def _shop_interval(city, node, origin, tangent, outward, u0, u1, ground_h, shop, tier):
    """Return wall holes, then draw the storefront into them. Door is off-center."""
    sign_y = max(2.5, ground_h - 0.52)
    door_w = 1.08 if u1 - u0 > 4.2 else 0.96
    door_c = u0 + (u1 - u0) * 0.36
    door_c = min(max(door_c, u0 + door_w * 0.5 + 0.28), u1 - door_w * 0.5 - 0.28)
    holes = [{"u0": door_c - door_w * 0.5, "u1": door_c + door_w * 0.5, "y0": 0.02, "y1": sign_y - 0.08, "kind": "door"}]
    if holes[0]["u0"] - u0 > 0.9:
        holes.append({"u0": u0 + 0.14, "u1": holes[0]["u0"] - 0.12, "y0": 0.42, "y1": sign_y - 0.12, "kind": "glass"})
    if u1 - holes[0]["u1"] > 0.9:
        holes.append({"u0": holes[0]["u1"] + 0.12, "u1": u1 - 0.14, "y0": 0.42, "y1": sign_y - 0.12, "kind": "glass"})
    city.add_panel(node, shop, origin, tangent, outward, u0, u1, sign_y, ground_h - 0.02, 2.0, 0.035)
    door = holes[0]
    _add_opening_depth(city, node, origin, tangent, outward, door["u0"], door["u1"], door["y0"], door["y1"], 0.1, "glass", shop, False)
    city.add_box(
        node,
        "door",
        _point(origin, tangent, outward, door_c, door["y1"] * 0.46, -0.04),
        tangent,
        UP,
        outward,
        door_w - 0.14,
        door["y1"] * 0.78,
        0.05,
    )
    for hole in holes[1:]:
        _add_opening_depth(city, node, origin, tangent, outward, hole["u0"], hole["u1"], hole["y0"], hole["y1"], 0.08, "glass", shop, False)
        city.add_box(
            node,
            "stone",
            _point(origin, tangent, outward, (hole["u0"] + hole["u1"]) * 0.5, 0.22, 0.06),
            tangent,
            outward,
            UP,
            hole["u1"] - hole["u0"],
            0.24,
            0.26,
        )
    if tier == 0 and u1 - u0 > 2.4 and ground_h > 3.15:
        awn_y = sign_y - 0.02
        inner = _point(origin, tangent, outward, (u0 + u1) * 0.5, awn_y, 0.05)
        outer = _point(origin, tangent, outward, (u0 + u1) * 0.5, awn_y - 0.22, 0.82)
        axis = unit(outer - inner)
        side = tangent
        city.add_box(node, shop, (inner + outer) * 0.5, side, UP, axis, (u1 - u0) - 0.2, 0.06, length(outer - inner))
        city.add_box(
            node,
            shop,
            _point(origin, tangent, outward, (u0 + u1) * 0.5, awn_y - 0.38, 0.82),
            tangent,
            UP,
            outward,
            (u1 - u0) - 0.2,
            0.22,
            0.04,
        )
    return holes


def _fire_escape(city, node, origin, tangent, outward, u0, u1, levels, host_en, neighbors) -> bool:
    if len(levels) < 2 or u1 - u0 < 3.4:
        return False
    margin = 0.25
    span0, span1 = u0 + margin, u1 - margin
    if span1 - span0 < 3.2:
        return False
    run = min(3.5, (span1 - span0) * 0.48)
    stair_u0 = span0 + 0.35
    stair_u1 = stair_u0 + run
    opening_u0 = stair_u0 + run * 0.42
    opening_u1 = min(span1 - 0.2, stair_u1 + 0.15)
    rear0, rear1 = 0.16, 0.58
    outer0, outer1 = 0.78, 1.42
    # Reject the escape if the platform cuts a neighboring footprint.
    a = np.array(host_en[0], dtype=np.float64)
    b = np.array(host_en[1], dtype=np.float64)
    normal = np.array(host_en[2], dtype=np.float64)
    length_edge = float(np.linalg.norm(b - a)) or 1.0
    tangent_en = (b - a) / length_edge

    def en(u, n):
        return a + tangent_en * u + normal * n

    footprint = Polygon([en(span0, 0.12), en(span1, 0.12), en(span1, outer1), en(span0, outer1)])
    for other in neighbors:
        overlap = other.intersection(footprint)
        if not overlap.is_empty and overlap.area > 0.2:
            return False

    def center(u, y, n):
        return _point(origin, tangent, outward, u, y, n)

    for index, y in enumerate(levels):
        city.add_box(node, "iron", center((span0 + span1) * 0.5, y, (rear0 + rear1) * 0.5), tangent, outward, UP, span1 - span0, rear1 - rear0, 0.08)
        if index == 0:
            city.add_box(node, "iron", center((span0 + span1) * 0.5, y, (outer0 + outer1) * 0.5), tangent, outward, UP, span1 - span0, outer1 - outer0, 0.08)
        else:
            if opening_u0 - span0 > 0.3:
                city.add_box(node, "iron", center((span0 + opening_u0) * 0.5, y, (outer0 + outer1) * 0.5), tangent, outward, UP, opening_u0 - span0, outer1 - outer0, 0.08)
            if span1 - opening_u1 > 0.3:
                city.add_box(node, "iron", center((opening_u1 + span1) * 0.5, y, (outer0 + outer1) * 0.5), tangent, outward, UP, span1 - opening_u1, outer1 - outer0, 0.08)
        rail_y = y + 0.92
        city.add_box(node, "iron", center((span0 + span1) * 0.5, rail_y, outer1), tangent, UP, outward, span1 - span0, 0.05, 0.05)
        posts = max(2, int((span1 - span0) / 0.85))
        for p in range(posts + 1):
            u = span0 + (span1 - span0) * p / posts
            if index > 0 and opening_u0 < u < opening_u1:
                continue
            city.add_box(node, "iron", center(u, y + 0.46, outer1), tangent, UP, outward, 0.04, 0.9, 0.04)
        if index == len(levels) - 1:
            continue
        next_y = levels[index + 1]
        rise = next_y - y
        steps = max(8, int(round(rise / 0.18)))
        for step in range(steps):
            t = (step + 0.5) / steps
            city.add_box(
                node,
                "iron",
                center(stair_u0 + run * t, y + rise * t, (outer0 + outer1) * 0.5 - 0.05),
                tangent,
                outward,
                UP,
                run / steps + 0.02,
                0.62,
                0.05,
            )
        start = center(stair_u0, y + 0.2, (outer0 + outer1) * 0.5)
        finish = center(stair_u1, next_y + 0.15, (outer0 + outer1) * 0.5)
        direction = finish - start
        axis = unit(direction)
        side = unit(np.cross(axis, outward))
        city.add_box(node, "iron", (start + finish) * 0.5, side, outward, axis, 0.06, 0.04, length(direction))
    return True


def _roof_tank(city, node, rings, height, seed: int) -> None:
    """Generic low-confidence rooftop tank. Not a survey of actual tanks."""
    if seed % 5 != 0 or height < 12:
        return
    polygon = Polygon(rings[0])
    if polygon.area < 80 or polygon.boundary.distance(polygon.centroid) < 2.2:
        return
    center = polygon.centroid
    base = godot_from_en(center.x, center.y, height)
    city.add_box(node, "iron", base + UP * 0.55, np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), UP, 0.12, 0.12, 1.1)
    city.add_box(node, "iron", base + UP * 1.7, np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), UP, 1.5, 1.5, 1.3)


def _roof(city, node, rings, height, material):
    import mapbox_earcut as earcut

    verts = []
    ends = []
    for ring in rings:
        for east, north in ring:
            verts.append([east, north])
        ends.append(len(verts))
    array = np.asarray(verts, dtype=np.float32)
    indices = earcut.triangulate_float32(array, np.asarray(ends, dtype=np.uint32))
    for i in range(0, len(indices), 3):
        tri = []
        uvs = []
        for k in indices[i : i + 3]:
            east, north = float(array[k][0]), float(array[k][1])
            tri.append(godot_from_en(east, north, height))
            uvs.append((east / 4.0, north / 4.0))
        city.add_triangle(node, material, tri[0], tri[1], tri[2], uvs[0], uvs[1], uvs[2], UP)


def build_building(city: City, spec: dict, rings: list, neighbors: list[Polygon], store_nodes: dict, slots: list) -> dict:
    node = city.add_node(f"bin_{spec['bin']}")
    brick = spec["brick"]
    ground_h = float(spec["ground_height_m"])
    floors = int(spec["upper_floors"])
    floor_h = float(spec["upper_floor_height_m"]) or 0.0
    height = float(spec["height_m"])
    archetype = spec["archetype"]
    tier = int(spec["tier"])
    full = tier == 0 and archetype != "exception"
    _roof(city, node, rings, height, "roof")
    # Courtyard floors keep a hole from reading as a missing building.
    if len(rings) > 1:
        _roof(city, node, rings[1:], 0.04, "concrete")
    _roof_tank(city, node, rings, height, int(spec["bin"]))

    corner_posts = {}
    for edge in spec["edges"]:
        if edge["class"] != "street" or not edge["draw_wall"]:
            continue
        for key in (tuple(edge["a"]), tuple(edge["b"])):
            corner_posts.setdefault(key, []).append(edge["outward_en"])

    for edge_index, edge in enumerate(spec["edges"]):
        if not edge["draw_wall"]:
            continue
        origin, tangent, outward, span = _frame(edge)
        kind = edge["class"]
        holes = []
        centers: list[float] = []
        win_w = 1.0
        sill = 0.85
        allow_windows = kind == "street" or (kind in {"exposed", "courtyard"} and edge["clearance_m"] >= 2.4)
        if allow_windows and floors > 0 and span >= 2.4:
            win_w, win_h, sill = _window_size(archetype, floor_h)
            max_n = 3 if archetype == "narrow_tenement" or span < 7.5 else 8
            centers, win_w = layout_windows(span, win_w, 0.48, max_n, archetype != "exception")
            for floor in range(floors):
                y0 = ground_h + floor * floor_h + sill
                if y0 + win_h > height - 0.25:
                    continue
                for center in centers:
                    holes.append({"u0": center - win_w * 0.5, "u1": center + win_w * 0.5, "y0": y0, "y1": y0 + win_h})
        ground_holes = []
        if kind == "street" and span >= 2.0:
            ground_holes = _ground_floor(
                city, node, origin, tangent, outward, span, ground_h, edge, spec, full, store_nodes, slots
            ) or []
        city.fill_with_holes(node, brick, origin, tangent, outward, 0.0, span, 0.0, height, holes + ground_holes, TILE_M)
        for hole in holes:
            _add_opening_depth(city, node, origin, tangent, outward, hole["u0"], hole["u1"], hole["y0"], hole["y1"], 0.12, "glass", "stone", full)
        if kind == "party":
            continue
        city.add_box(
            node,
            brick,
            _point(origin, tangent, outward, span * 0.5, height + 0.14, 0.0),
            tangent,
            outward,
            UP,
            span,
            0.12,
            0.28,
        )
        if kind == "street":
            city.add_box(
                node,
                "stone",
                _point(origin, tangent, outward, span * 0.5, height - 0.08, 0.1),
                tangent,
                outward,
                UP,
                span,
                0.22,
                0.18,
            )
            if full and edge_index == spec.get("fire_escape_edge") and len(centers) >= 2 and floors >= 2:
                levels = [ground_h + floor * floor_h + max(0.35, sill * 0.45) for floor in range(floors)]
                group0 = max(0.3, min(centers) - win_w)
                group1 = min(span - 0.3, max(centers) + win_w)
                _fire_escape(
                    city,
                    node,
                    origin,
                    tangent,
                    outward,
                    group0,
                    group1,
                    levels,
                    (edge["a"], edge["b"], edge["outward_en"]),
                    neighbors,
                )

    for vertex, normals in corner_posts.items():
        if len(normals) < 2:
            continue
        outward = unit(godot_from_en(sum(n[0] for n in normals), sum(n[1] for n in normals), 0.0))
        base = godot_from_en(vertex[0], vertex[1], height - 0.2)
        city.add_box(node, "stone", base + outward * 0.08 + UP * 0.16, np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), UP, 0.36, 0.36, 0.32)

    return {"bin": spec["bin"], "triangles": node.triangles, "archetype": archetype, "tier": tier}


def _storefront_slot(spec, origin, tangent, outward, u0, u1, ground_h, shop, business_id) -> dict:
    mid = _point(origin, tangent, outward, (u0 + u1) * 0.5, 0.0, 0.0)
    facing = unit(outward)
    yaw = yaw_for_plus_z(float(facing[0]), float(facing[2]))
    return {
        "business_id": business_id,
        "bin": spec["bin"],
        "anchor_xyz": [round(float(mid[0]), 4), 0.0, round(float(mid[2]), 4)],
        "yaw_y": round(float(yaw), 6),
        "width_m": round(float(u1 - u0), 3),
        "height_m": round(float(ground_h), 3),
        "front": "+Z",
        "anchor": "frontage_midpoint_ground",
        "shop_material": shop,
        "node": f"storefront_{business_id}",
    }


def _ground_floor(city, node, origin, tangent, outward, span, ground_h, edge, spec, full, store_nodes, slots):
    """Street-level doors and shops. Returned holes are cut out of the brick wall."""
    archetype = spec["archetype"]
    businesses = edge["businesses"]
    retail = archetype in {"midblock_mixed_use", "corner_mixed_use", "commercial_loft", "narrow_tenement"} and span >= 4.2
    if archetype == "narrow_tenement" and span < 5.5:
        retail = False
    if archetype in {"residential_tenement", "exception"}:
        retail = False
    margin = 0.28
    holes = []

    def add_entry(u0, u1, top):
        _tenant_entry(city, node, origin, tangent, outward, u0, u1, top)
        holes.append({"u0": u0, "u1": u1, "y0": 0.04, "y1": min(top - 0.3, 2.75)})

    if not retail:
        if span >= 3.2 and archetype != "exception":
            door_w = 1.15
            if int(spec["bin"]) % 2 == 0:
                u0, u1 = span - margin - door_w, span - margin
            else:
                u0, u1 = margin, margin + door_w
            add_entry(u0, u1, ground_h)
        elif span >= 2.2:
            door_w = 1.0
            add_entry((span - door_w) * 0.5, (span + door_w) * 0.5, min(ground_h, 3.2))
        return holes
    if len(businesses) < 2 and span >= 8.2 and archetype != "commercial_loft":
        door_w = 1.45
        if int(spec["bin"]) % 2 == 0:
            entry = (span - margin - door_w, span - margin)
            retail_span = (margin, entry[0] - 0.18)
        else:
            entry = (margin, margin + door_w)
            retail_span = (entry[1] + 0.18, span - margin)
        add_entry(entry[0], entry[1], ground_h)
    else:
        retail_span = (margin, span - margin)
    if retail_span[1] - retail_span[0] < 2.0:
        return holes
    for u0, u1, shop, business_id in _intervals(retail_span, businesses, edge):
        target = node
        if business_id:
            target = store_nodes.get(business_id)
            if target is None:
                target = city.add_node(f"storefront_{business_id}")
                store_nodes[business_id] = target
            slots.append(_storefront_slot(spec, origin, tangent, outward, u0, u1, ground_h, shop, business_id))
        holes.extend(_shop_interval(city, target, origin, tangent, outward, u0, u1, ground_h, shop, 0 if full else 1))
    return holes


def _intervals(span, businesses, edge):
    """Return (u0, u1, shop material, business id or None)."""
    u0, u1 = span
    if not businesses:
        return [(u0, u1, edge.get("shop_fallback") or "shop_green", None)]
    if len(businesses) == 1:
        return [(u0, u1, businesses[0]["shop"], businesses[0].get("id"))]
    ordered = sorted(businesses, key=lambda item: item["t"])
    # Split the frontage at the midpoints between marker parameters.
    cuts = [u0]
    length = u1 - u0
    ts = [item["t"] for item in ordered]
    for left, right in zip(ts, ts[1:]):
        cuts.append(u0 + length * ((left + right) * 0.5))
    cuts.append(u1)
    intervals = []
    for item, a, b in zip(ordered, cuts, cuts[1:]):
        if b - a > 1.4:
            intervals.append((a, b, item["shop"], item.get("id")))
    if not intervals:
        intervals.append((u0, u1, ordered[0]["shop"], ordered[0].get("id")))
    return intervals


def _rings(feature) -> list[list[tuple[float, float]]]:
    rings = []
    for ring in feature["geometry"]["coordinates"]:
        points = [(float(p[0]), float(p[1])) for p in ring]
        if len(points) > 1 and points[0] == points[-1]:
            points = points[:-1]
        rings.append(points)
    return rings


def build(only: set[str] | None = None) -> dict:
    register = json.loads(REGISTER.read_text())
    features = {feat["properties"]["bin"]: feat for feat in json.loads(BUILDINGS.read_text())["features"]}
    shapes = {}
    for bin_id, feature in features.items():
        rings = _rings(feature)
        shapes[bin_id] = Polygon(rings[0], rings[1:])
    images = write_textures()
    materials = material_specs()
    # Shop fallback color lives on the building. Copy it onto edges for intervals.
    city = City()
    stats = []
    store_nodes: dict = {}
    slots: list = []
    for spec in register["buildings"]:
        if only and spec["bin"] not in only:
            continue
        included = {item["bin"] for item in register["buildings"] if not only or item["bin"] in only}
        for edge in spec["edges"]:
            edge["shop_fallback"] = spec["shop"]
            # A party wall is drawn by one of the two buildings. If this build
            # does not include the neighbor, this building has to close the side.
            if not edge["draw_wall"] and edge.get("neighbor_bin") not in included:
                edge["draw_wall"] = True
        neighbors = [shapes[other["bin"]] for other in register["buildings"] if other["bin"] != spec["bin"]]
        stats.append(build_building(city, spec, _rings(features[spec["bin"]]), neighbors, store_nodes, slots))
    STAGING.mkdir(parents=True, exist_ok=True)
    staged = STAGING / "facades.glb"
    summary = write_glb(staged, city, materials, images)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(staged.read_bytes())
    manifest = {
        "asset_id": "m02_facades",
        "path": "world/buildings/generated/m02/facades.glb",
        "category": "footprint_facades",
        "source": "Original geometry generated from NYC footprint edges",
        "license": "Project-owned original asset",
        "axis_convention": "glTF Y-up already in Godot meters. +X east, +Y up, +Z south. Not a second Blender axis conversion.",
        "buildings": stats,
        "export": summary,
        "material_count": len({name for node in city.nodes for name in node.surfaces}),
        "storefronts": [
            {**slot, "triangles": store_nodes[slot["business_id"]].triangles}
            for slot in slots
        ],
    }
    (OUTPUT.parent / "FACADE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    slot_doc = {
        "schema_version": "1.0",
        "anchor": "frontage_midpoint_ground",
        "front": "+Z",
        "note": "Generic commercial intervals for the five business ids. Missing replacement assets leave these nodes visible. Tenant doors stay on the building mesh.",
        "slots": manifest["storefronts"],
    }
    (OUTPUT.parent / "STOREFRONT_SLOTS.json").write_text(json.dumps(slot_doc, indent=2) + "\n")
    print(json.dumps({"buildings": len(stats), "triangles": summary["triangles"], "bytes": summary["bytes"]}, indent=2))
    return manifest


if __name__ == "__main__":
    selected = set(sys.argv[1:]) or None
    build(selected)
