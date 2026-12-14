"""Hero-only dressing for Broome/Orchard.

Window cards, a few AC units, cornice lips, and visual-only street-end
masses. Footprint facades for the other buildings are not rebuilt.
Pass --apply to move the tenant-door graffiti and the intercom off the glass.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "art" / "m02"))

from build_facades import _frame, _window_size, layout_windows  # noqa: E402
from meshlib import UP, City, godot_from_en, unit, write_glb  # noqa: E402
from textures import asphalt_image, brick_image, limestone_image  # noqa: E402

HERO = {"1005447", "1005274", "1005448"}
REGISTER = ROOT / "world" / "buildings" / "generated" / "m02" / "BUILDING_STYLE_REGISTER.json"
PLACEMENT = ROOT / "world" / "buildings" / "generated" / "m03" / "URBAN_PLACEMENT.json"
OUTPUT = ROOT / "world" / "buildings" / "generated" / "m04" / "hero_dressing.glb"

# Along-street axes measured from the hero storefront yaws.
# Luke's yaw 2.769955 -> local +X. Bar Valentina yaw 1.199159 -> local +X.
BROOME = unit(np.array([np.cos(2.769955), 0.0, -np.sin(2.769955)]))
ORCHARD = unit(np.array([np.cos(1.199159), 0.0, -np.sin(1.199159)]))


def _png(image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def _treatment_images() -> dict[str, bytes]:
    from PIL import Image, ImageDraw

    def canvas(color):
        image = Image.new("RGB", (256, 256), color)
        return image, ImageDraw.Draw(image)

    sash, draw = canvas((38, 52, 62))
    draw.rectangle((0, 0, 255, 18), fill=(168, 156, 132))
    draw.rectangle((0, 237, 255, 255), fill=(168, 156, 132))
    draw.rectangle((0, 0, 16, 255), fill=(168, 156, 132))
    draw.rectangle((239, 0, 255, 255), fill=(168, 156, 132))
    draw.rectangle((120, 18, 136, 237), fill=(176, 164, 142))
    draw.rectangle((16, 120, 239, 136), fill=(176, 164, 142))

    blind, draw = canvas((42, 56, 66))
    for y in range(18, 168, 14):
        shade = 150 + (y % 28)
        draw.rectangle((18, y, 237, y + 9), fill=(shade, shade - 12, shade - 28))
    draw.rectangle((0, 0, 255, 14), fill=(90, 86, 78))

    curtain, draw = canvas((32, 42, 52))
    draw.polygon([(0, 0), (78, 0), (48, 255), (0, 255)], fill=(92, 42, 40))
    draw.polygon([(255, 0), (176, 0), (206, 255), (255, 255)], fill=(128, 96, 64))
    draw.rectangle((0, 0, 255, 16), fill=(70, 64, 56))

    images = {
        "sash": _png(sash),
        "blind": _png(blind),
        "curtain": _png(curtain),
        "stone": _png(limestone_image()),
        "ac": _png(limestone_image().resize((64, 64))),
        "brick_red": _png(brick_image((150, 92, 72), (124, 112, 100), 11)),
        "brick_brown": _png(brick_image((118, 74, 56), (110, 100, 90), 19)),
        "brick_buff": _png(brick_image((176, 158, 128), (132, 122, 108), 23)),
        "asphalt": _png(asphalt_image()),
    }
    # AC is a painted metal box, not limestone. Overwrite that slot.
    ac, draw = canvas((176, 180, 176))
    draw.rectangle((0, 0, 255, 255), fill=(168, 172, 168))
    draw.rectangle((18, 28, 238, 150), fill=(48, 54, 58))
    draw.rectangle((28, 170, 228, 210), fill=(90, 96, 94))
    images["ac"] = _png(ac)
    return images


def _point(origin, tangent, outward, u, y, n=0.0):
    return origin + tangent * u + UP * y + outward * n


def _hash(text: str) -> int:
    value = 2166136261
    for char in text:
        value ^= ord(char)
        value = (value * 16777619) & 0xFFFFFFFF
    return value


def _tenant_span(spec: dict, edge: dict):
    span = float(edge["length_m"])
    archetype = spec["archetype"]
    businesses = edge["businesses"]
    retail = archetype in {"midblock_mixed_use", "corner_mixed_use", "commercial_loft", "narrow_tenement"} and span >= 4.2
    if archetype == "narrow_tenement" and span < 5.5:
        retail = False
    if archetype in {"residential_tenement", "exception"}:
        retail = False
    margin = 0.28
    if not retail:
        return None
    if len(businesses) < 2 and span >= 8.2 and archetype != "commercial_loft":
        door_w = 1.45
        if int(spec["bin"]) % 2 == 0:
            return (span - margin - door_w, span - margin)
        return (margin, margin + door_w)
    return None


def _dress_hero(city: City, register: dict) -> dict:
    node = city.add_node("hero_detail")
    placed = {"windows": 0, "ac": 0, "cornices": 0}
    for spec in register["buildings"]:
        if spec["bin"] not in HERO:
            continue
        ground_h = float(spec["ground_height_m"])
        floors = int(spec["upper_floors"])
        floor_h = float(spec["upper_floor_height_m"]) or 0.0
        height = float(spec["height_m"])
        archetype = spec["archetype"]
        ac_budget = 3
        for edge in spec["edges"]:
            if edge["class"] != "street" or not edge["draw_wall"]:
                continue
            origin, tangent, outward, span = _frame(edge)
            if span < 2.4 or floors <= 0:
                continue
            lip_d = 0.26
            lip_h = 0.22
            city.add_box(
                node,
                "stone",
                _point(origin, tangent, outward, span * 0.5, height - lip_h * 0.35, 0.02 + lip_d * 0.5),
                tangent,
                outward,
                UP,
                max(0.4, span - 0.08),
                lip_d,
                lip_h,
            )
            placed["cornices"] += 1
            win_w, win_h, sill = _window_size(archetype, floor_h)
            centers, win_w = layout_windows(span, win_w, 0.48, 8 if span >= 7.5 else 3, archetype != "exception")
            for floor in range(floors):
                y0 = ground_h + floor * floor_h + sill
                if y0 + win_h > height - 0.25:
                    continue
                for index, center in enumerate(centers):
                    kind = _hash(f"{spec['bin']}:{floor}:{index}") % 5
                    if kind == 0:
                        continue
                    material = ("sash", "blind", "curtain", "sash")[kind - 1]
                    u0 = center - win_w * 0.5 + 0.05
                    u1 = center + win_w * 0.5 - 0.05
                    yb = y0 + 0.05
                    yt = y0 + win_h - 0.05
                    city.add_quad(
                        node,
                        material,
                        [
                            _point(origin, tangent, outward, u0, yb, -0.09),
                            _point(origin, tangent, outward, u1, yb, -0.09),
                            _point(origin, tangent, outward, u1, yt, -0.09),
                            _point(origin, tangent, outward, u0, yt, -0.09),
                        ],
                        [(0, 0), (1, 0), (1, 1), (0, 1)],
                        outward,
                    )
                    placed["windows"] += 1
                    if kind == 4 and ac_budget > 0 and y0 > 3.2:
                        city.add_box(
                            node,
                            "ac",
                            _point(origin, tangent, outward, center, y0 - 0.22, 0.18),
                            tangent,
                            outward,
                            UP,
                            min(0.78, win_w * 0.7),
                            0.36,
                            0.32,
                        )
                        ac_budget -= 1
                        placed["ac"] += 1
    return placed


def _backdrop(city: City, register: dict) -> int:
    node = city.add_node("backdrop")
    points = []
    for spec in register["buildings"]:
        for edge in spec["edges"]:
            for end in (edge["a"], edge["b"]):
                points.append(godot_from_en(end[0], end[1], 0.0))
    cloud = np.vstack(points)
    count = 0
    bricks = ("brick_red", "brick_brown", "brick_buff")
    for axis, name in ((BROOME, "broome"), (ORCHARD, "orchard")):
        perp = unit(np.cross(axis, UP))
        proj = cloud @ axis
        pmin, pmax = float(proj.min()), float(proj.max())
        for end, sign in ((pmax, 1.0), (pmin, -1.0)):
            for step, side in ((12.0, 1.0), (12.0, -1.0), (30.0, 1.0)):
                depth = 14.0 + (count % 3) * 2.0
                height = 14.0 + (count % 5) * 2.4
                length = 16.0 + (count % 4) * 3.0
                center = axis * (end + sign * step) + perp * side * 16.0 + UP * (height * 0.5)
                city.add_box(node, bricks[count % 3], center, axis, perp, UP, length, depth, height)
                # One dark window row facing the corner, so the mass is a building and not a crate.
                face = -side * perp
                window_y = height * 0.55
                city.add_quad(
                    node,
                    "sash",
                    [
                        center + face * (depth * 0.5 + 0.02) - axis * 2.2 + UP * (window_y - 1.1),
                        center + face * (depth * 0.5 + 0.02) + axis * 2.2 + UP * (window_y - 1.1),
                        center + face * (depth * 0.5 + 0.02) + axis * 2.2 + UP * (window_y + 1.1),
                        center + face * (depth * 0.5 + 0.02) - axis * 2.2 + UP * (window_y + 1.1),
                    ],
                    [(0, 0), (1, 0), (1, 1), (0, 1)],
                    face,
                )
                count += 1
        _ = name
    lo = cloud.min(axis=0)
    hi = cloud.max(axis=0)
    pad = 70.0
    skirt = [
        (np.array([lo[0] - pad, 0.02, lo[2] - pad]), np.array([hi[0] + pad, 0.02, lo[2] - 1.0])),
        (np.array([lo[0] - pad, 0.02, hi[2] + 1.0]), np.array([hi[0] + pad, 0.02, hi[2] + pad])),
        (np.array([lo[0] - pad, 0.02, lo[2] - pad]), np.array([lo[0] - 1.0, 0.02, hi[2] + pad])),
        (np.array([hi[0] + 1.0, 0.02, lo[2] - pad]), np.array([hi[0] + pad, 0.02, hi[2] + pad])),
    ]
    for a, b in skirt:
        city.add_quad(
            node,
            "asphalt",
            [a, np.array([b[0], a[1], a[2]]), b, np.array([a[0], a[1], b[2]])],
            [(0, 0), (1, 0), (1, 1), (0, 1)],
            UP,
        )
    return count


def _wall_records(register: dict) -> list[dict]:
    records = []
    for spec in register["buildings"]:
        if spec["bin"] not in HERO:
            continue
        for edge in spec["edges"]:
            if not edge["draw_wall"]:
                continue
            origin, tangent, outward, span = _frame(edge)
            records.append(
                {
                    "bin": spec["bin"],
                    "origin": origin,
                    "tangent": tangent,
                    "outward": outward,
                    "span": span,
                    "door": _tenant_span(spec, edge),
                }
            )
    return records


def _project(record, position) -> tuple[float, float]:
    delta = position - record["origin"]
    return float(np.dot(delta, record["tangent"])), float(np.dot(delta, record["outward"]))


def _move_decals(register: dict, apply: bool) -> list[dict]:
    placement = json.loads(PLACEMENT.read_text())
    walls = _wall_records(register)
    notes = []
    pier_slot: dict[tuple, int] = {}
    for row in placement.get("decals", []):
        if row.get("mount") != "wall":
            continue
        position = np.array(row["position_xyz"], dtype=np.float64)
        best = None
        for wall in walls:
            if not wall["door"]:
                continue
            along, normal = _project(wall, position)
            u0, u1 = wall["door"]
            if u0 - 0.35 <= along <= u1 + 0.35 and abs(normal) < 0.45:
                best = (wall, along, normal, u0, u1)
                break
        if best is None:
            continue
        wall, along, normal, u0, u1 = best
        key = (wall["bin"], round(float(u0), 2), round(float(wall["span"]), 2))
        # The jamb pier is narrower than a tag, so the mark sits on the brick
        # band above the door rather than across the leaf.
        size = row.get("size_m") or [0.4, 0.3]
        half_w = float(size[0]) * 0.5
        half_h = float(size[1]) * 0.5
        cursor = pier_slot.get(key, u0 + 0.06)
        target_u = cursor + half_w
        pier_slot[key] = target_u + half_w + 0.1
        target_y = 2.95 + half_h
        moved = wall["origin"] + wall["tangent"] * target_u + wall["outward"] * 0.04 + UP * target_y
        notes.append(
            {
                "asset_id": row["asset_id"],
                "from": [round(float(v), 3) for v in position],
                "to": [round(float(v), 3) for v in moved],
                "reason": "Moved off the tenant door onto the brick band above it. Fictional mark, not a surveyed tag.",
            }
        )
        if apply:
            row["position_xyz"] = [round(float(v), 3) for v in moved]
            row["reason"] = notes[-1]["reason"]
            row["source_confidence"] = "artistic_placement"
    for row in placement.get("instances", []):
        if not str(row.get("asset_id", "")).startswith("intercom_"):
            continue
        position = np.array([row["position_xyz"][0], row["position_xyz"][1], row["position_xyz"][2]], dtype=np.float64)
        for wall in walls:
            if not wall["door"]:
                continue
            along, normal = _project(wall, position)
            u0, u1 = wall["door"]
            if abs(normal) > 1.2 or along < -0.5 or along > wall["span"] + 0.5:
                continue
            if u0 - 0.8 <= along <= u1 + 2.5:
                target = wall["origin"] + wall["tangent"] * (u1 + 0.18) + wall["outward"] * 0.05 + UP * 1.28
                notes.append(
                    {
                        "asset_id": row["asset_id"],
                        "from": [round(float(v), 3) for v in position],
                        "to": [round(float(v), 3) for v in target],
                        "reason": "Plate sits on the tenant jamb, proud of the brick, not in the shop glass.",
                    }
                )
                if apply:
                    row["position_xyz"] = [round(float(target[0]), 3), round(float(target[1]), 3), round(float(target[2]), 3)]
                    row["reason"] = notes[-1]["reason"]
                    row["source_confidence"] = "artistic_placement"
                break
    if apply:
        PLACEMENT.write_text(json.dumps(placement, indent=2) + "\n")
    return notes


def main() -> None:
    apply = "--apply" in sys.argv
    register = json.loads(REGISTER.read_text())
    city = City()
    detail = _dress_hero(city, register)
    masses = _backdrop(city, register)
    images = _treatment_images()
    materials = {
        name: {"texture": name, "roughness": 0.9, "double_sided": name == "asphalt", "metallic": 0.0}
        for name in images
    }
    materials["ac"]["roughness"] = 0.7
    summary = write_glb(OUTPUT, city, materials, images)
    notes = _move_decals(register, apply)
    print(json.dumps({"detail": detail, "backdrop_masses": masses, "export": summary, "moved": notes, "applied": apply}, indent=2))


if __name__ == "__main__":
    main()
