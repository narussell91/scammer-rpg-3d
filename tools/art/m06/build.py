"""Offline lot assembly. All dimensions in metres. No runtime scale transforms."""

import sys
import random
import tempfile
from pathlib import Path
import io
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/art/m02"))
import build_facades as f

OUT = ROOT / "world/m06"
# A new street grid requires new paving, perimeter and crossing measurements.
WIDTH, LENGTH, STREET, WALK = 30, 96, 14, 3
assert 3 <= LENGTH / WIDTH <= 3.4
# Width, depth, top of opening, local entry X and gameplay ID.
SHOPS = {
    "kallmeyer": (4.9, 6, 3.7, 0.55, "kallmeyer"),
    "corner_restaurant_red": (9.2, 7.4, 3.55, -1.0825, "dudleys"),
    "corner_cafe_blue": (8.4, 6.6, 3.55, -0.9825, "corner_cafe"),
    "sunday_to_sunday": (6.1, 4, 3.2, -1.72, "sunday_to_sunday"),
    "lukes": (4.2, 6, 3.78, -0.82, "lukes"),
    "bar_valentina": (5.65, 6, 3.37, 1.8, "bar_valentina"),
    "narrow_bar": (6.8, 6, 3.55, 0, "narrow_bar"),
    "scarrs": (5.1, 6, 3.65, -1.26, "scarrs"),
    "colbo": (4.45, 6, 3.65, 1.29, "colbo"),
    "leisure_centre": (5.25, 6, 3.75, 0.6, "leisure_centre"),
}
CORNERS = ("sunday_to_sunday", "corner_cafe_blue", "corner_restaurant_red", None)
# Street direction as viewed from the sidewalk, from left to right.
AXES = [(1, 0), (0, -1), (-1, 0), (0, 1)]
BRICKS = ["brick_brown", "brick_red", "brick_buff", "brick_dark"]
assets, nodes, markers = {}, [], {}
materials = f.material_specs()
with tempfile.TemporaryDirectory() as temp:
    images = f.write_textures(Path(temp))
f.lettering(images, materials)


def kit(w, d, style, corner, shop):
    key = shop or f'{"corner" if corner else "lot"}_{round(w*100)}_{style}'
    if key in built:
        return key
    city = f.City()
    ring = [(0, 0), (w, 0), (w, d), (0, d)]
    edges = []
    ground = 3.4
    if shop:
        ground = SHOPS[shop][2]
    floors = [3, 4, 5, 4, 3, 5][style]
    if shop == "corner_cafe_blue":
        floors = 1
    for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        active = i == 0 or (corner and i == 3)
        edge = dict(
            a=a,
            b=b,
            draw_wall=True,
            length_m=w if i % 2 == 0 else d,
            outward_en=[(0, -1), (1, 0), (0, 1), (-1, 0)][i],
            businesses=[],
            clearance_m=0,
        )
        edge["class"] = "street" if active else "party"
        if active and shop:
            edge["inlay_height"] = ground
        edges.append(edge)
    spec = dict(
        bin=str(101 + style),
        brick=BRICKS[style % 4],
        ground_height_m=ground,
        upper_floor_height_m=2.88,
        upper_floors=floors,
        height_m=ground + 2.88 * floors + 0.2,
        archetype=["narrow_tenement", "midblock_mixed_use", "commercial_loft"][
            style % 3
        ],
        tier=0,
        fire_escape_edge=0 if style in (0, 1, 3, 5) else None,
        edges=edges,
    )
    f.build_building(city, spec, [ring], [], {}, [])
    # Back the open transom band so no exterior daylight leaks through it.
    if shop:
        node = city.nodes[0]
        city.add_panel(
            node,
            "iron",
            np.zeros(3),
            np.array([1, 0, 0]),
            np.array([0, 0, 1]),
            0,
            w,
            ground - 0.55,
            ground + 0.04,
            2,
            -0.26,
        )
    f.write_glb(OUT / "kit" / (key + ".glb"), city, materials, images)
    built.add(key)
    return key


built = set()


def place(path, x, z, side, label):
    idx = assets.setdefault(path, len(assets) + 1)
    nodes.append(
        f'[node name="{label}_{len(nodes)}" parent="." instance=ExtResource("{idx}")]\n'
        f"position = Vector3({x:.4f},0,{z:.4f})\nrotation_degrees = Vector3(0,{side*90},0)\n"
    )


def run(block, side, x, z, length, corner, next_corner):
    dx, dz = AXES[side]
    rng = random.Random(602 + block * 33 + side)
    cursor = 0

    def lot(w, d, style, turn=False, shop=None):
        nonlocal cursor
        px, pz = x + cursor * dx, z + cursor * dz
        key = kit(w, d, style, turn, shop)
        place("kit/" + key, px, pz, side, key)
        if shop:
            place(
                "shops/" + shop,
                px + dx * w / 2,
                pz + dz * w / 2,
                side,
                shop + "_insert",
            )
            _, _, _, offset, business = SHOPS[shop]
            u = w / 2 + offset
            markers[business] = (px + dx * u - dz * 0.55, pz + dz * u + dx * 0.55, side)
        cursor += w

    if corner:
        lot(*SHOPS[corner][:2], block + 1, True, corner)
    else:
        lot(7, 7, rng.randrange(6), True)
    specials = {
        (2, 2): ["lukes"],
        (2, 1): [],
        (0, 0): ["scarrs"],
        (1, 1): ["colbo"],
        (3, 3): ["leisure_centre"],
    }
    for shop in specials.get((block, side), []):
        lot(*SHOPS[shop][:2], rng.randrange(6), shop=shop)
    end = length - (SHOPS[next_corner][1] if next_corner else 7)
    tail = ["bar_valentina", "narrow_bar"] if (block, side) == (2, 1) else []
    gap = round(end - cursor - sum(SHOPS[k][0] for k in tail), 3)
    if tail:
        gap = round(gap - 4.9, 3)
    while gap > 10:
        w = rng.choice([v for v in (6, 7, 8, 9) if gap - v >= 5])
        lot(w, 6, rng.randrange(6))
        gap = round(gap - w, 3)
    assert 4 <= gap <= 10, gap
    lot(gap, 6, rng.randrange(6))
    if tail:
        lot(4.9, 6, 2, shop="kallmeyer")
    for shop in tail:
        lot(*SHOPS[shop][:2], 1, shop=shop)
    assert abs(cursor - end) < 0.0001


def block_at(i, cx, cz):
    corners = [None] * 4
    corners[i] = CORNERS[i]
    for side, (dx, dz) in enumerate(AXES):
        length = WIDTH if dx else LENGTH
        x = cx - (dx + dz) * WIDTH / 2
        z = cz + (dx - dz) * LENGTH / 2
        run(i, side, x, z, length, corners[side], corners[(side + 1) % 4])


def collision(name, x, y, z, w, h, d):
    shapes.append(
        f'[sub_resource type="BoxShape3D" id="{name}"]\nsize = Vector3({w},{h},{d})\n'
    )
    nodes.append(
        f'[node name="{name}" type="CollisionShape3D" parent="Collision"]\n'
        f'position = Vector3({x},{y},{z})\nshape = SubResource("{name}")\n'
    )


def streets():
    city = f.City()
    mesh = city.add_node("Paving")

    def box(mat, x, y, z, w, h, d):
        city.add_box(mesh, mat, np.array([x, y, z]), *np.eye(3), w, h, d)

    box("asphalt", 0, -0.24, 0, 106, 0.2, 238)
    collision("Road", 0, -0.24, 0, 106, 0.2, 238)
    for i, (sx, sz) in enumerate([(1, -1), (-1, -1), (-1, 1), (1, 1)]):
        cx, cz = sx * (WIDTH + STREET) / 2, sz * (LENGTH + STREET) / 2
        block_at(i, cx, cz)
        collision(f"Block{i}", cx, 9, cz, WIDTH, 18, LENGTH)
        collision(f"Walk{i}", cx, -0.10, cz, WIDTH + 2 * WALK, 0.2, LENGTH + 2 * WALK)
        box("concrete", cx, -0.10, cz, WIDTH + 2 * WALK, 0.2, LENGTH + 2 * WALK)
        for sign in (-1, 1):
            x, z = cx + sign * 17.92, cz + sign * 50.92
            box("stone", x, -0.06, cz, 0.16, 0.14, 102)
            box("stone", cx, -0.06, z, 35.84, 0.14, 0.16)
            for j in range(-42, 45, 21):
                px, pz = x - sign * 0.42, cz + j
                box("iron", px, 1.94, pz, 0.105, 3.88, 0.105)
                box("iron", px + sign * 0.38, 3.86, pz, 0.88, 0.09, 0.11)
                box("shop_cream", px + sign * 0.79, 3.77, pz, 0.45, 0.13, 0.29)
    for a in (-44, 0, 44):
        for b in (-110, 0, 110):
            for j in range(-4, 5):
                for sign in (-1, 1):
                    box(
                        "shop_cream",
                        a + j * 0.87,
                        -0.135,
                        b + sign * 5,
                        0.46,
                        0.01,
                        1.8,
                    )
                    box(
                        "shop_cream",
                        a + sign * 5,
                        -0.135,
                        b + j * 0.87,
                        1.8,
                        0.01,
                        0.46,
                    )
    for sign in (-1, 1):
        collision("End" + str(sign + 1), 0, 2, sign * 117, 104, 5, 0.4)
        collision("Edge" + str(sign + 1), sign * 51, 2, 0, 0.4, 5, 236)
    # Terminate the four playable blocks against another row of facades.
    # Backdrop rows sit behind the boundary colliders.
    for sign in (-1, 1):
        box("concrete", sign * 49.5, -0.1, 0, 3, 0.2, 234)
        box("concrete", 0, -0.1, sign * 115.5, 96, 0.2, 3)
        collision("OuterWalkX" + str(sign + 1), sign * 49.5, -0.1, 0, 3, 0.2, 234)
        collision("OuterWalkZ" + str(sign + 1), 0, -0.1, sign * 115.5, 96, 0.2, 3)
        for j in range(26):
            key = kit(9, 6, (j * 5 + sign) % 6, False, None)
            place(
                "kit/" + key,
                51 * sign,
                sign * (-117 + 9 * j),
                3 if sign > 0 else 1,
                "Backdrop",
            )
        for j in range(13):
            key = kit(8, 6, (j + sign) % 6, False, None)
            place(
                "kit/" + key,
                sign * (52 - 8 * j),
                117 * sign,
                2 if sign > 0 else 0,
                "Backdrop",
            )
    # Metal street signs at the four corners, clear of the curb crossings.
    for axis, title in enumerate(["BROOME ST", "ORCHARD ST"]):
        image = Image.new("RGB", (256, 64), (35, 83, 54))
        draw = ImageDraw.Draw(image)
        draw.rectangle((2, 2, 253, 61), outline="white", width=2)
        draw.text(
            (128, 32),
            title,
            font=ImageFont.load_default(size=37),
            anchor="mm",
            fill="white",
        )
        data = io.BytesIO()
        image.save(data, format="PNG")
        name = "street_" + str(axis)
        images[name] = data.getvalue()
        materials[name] = dict(materials["shop_green"], texture=name)
        for x in (-4.55, 4.55):
            for z in (-4.55, 4.55):
                if axis == 0:
                    box("iron", x, 1.52, z, 0.065, 3.04, 0.065)
                y = 2.55 + 0.33 * axis
                box(
                    "shop_green",
                    x,
                    y,
                    z,
                    0.04 if axis else 1.18,
                    0.29,
                    1.18 if axis else 0.04,
                )
                for sign in (-1, 1):
                    normal = np.array([sign, 0, 0]) if axis else np.array([0, 0, sign])
                    right = np.cross(f.UP, normal)
                    center = np.array([x, y, z]) + normal * 0.023
                    corners = [
                        center + right * a * 0.58 + f.UP * b * 0.14
                        for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
                    ]
                    city.add_quad(
                        mesh, name, corners, [(0, 1), (1, 1), (1, 0), (0, 0)], normal
                    )
    f.write_glb(OUT / "streets.glb", city, materials, images)
    place("streets", 0, 0, 0, "Street")


shapes = []
if __name__ == "__main__":
    streets()
    header = ["[gd_scene format=3]"]
    for path, idx in assets.items():
        resource = (
            "world/m06/" + path
            if path != "shops/kallmeyer"
            else "assets/models/businesses/fit_kallmeyer"
        )
        assert (ROOT / (resource + ".glb")).is_file(), resource
        header.append(
            f'[ext_resource type="PackedScene" path="res://{resource}.glb" id="{idx}"]'
        )
    header += shapes
    header.append("""[sub_resource type="ProceduralSkyMaterial" id="SkyMaterial"]
sky_top_color = Color(0.28,0.46,0.69,1)
sky_horizon_color = Color(0.79,0.82,0.86,1)
[sub_resource type="Sky" id="Sky"]
sky_material = SubResource("SkyMaterial")
[sub_resource type="Environment" id="Day"]
background_mode = 2
sky = SubResource("Sky")
ambient_light_source = 2
ambient_light_color = Color(0.82,0.85,0.94,1)
ambient_light_energy = 0.74
[node name="BroomeOrchard" type="Node3D"]
[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("Day")
[node name="Sun" type="DirectionalLight3D" parent="."]
rotation_degrees = Vector3(-49,31,0)
light_color = Color(1,0.92,0.81,1)
light_energy = 1.14
shadow_enabled = true
directional_shadow_max_distance = 72.0
[node name="Collision" type="StaticBody3D" parent="." groups=["authoritative_collision"]]
[node name="Entrances" type="Node3D" parent="."]
[node name="NpcSpawns" type="Node3D" parent="."]
""")
    for name, (x, z, side) in markers.items():
        nodes.append(
            f'[node name="{name}" type="Marker3D" parent="Entrances"]\n'
            f"position = Vector3({x:.4f},0,{z:.4f})\nrotation_degrees = Vector3(0,{side*90},0)\n"
            f'metadata/business_id = "{name}"\n'
        )
    x, z, _ = markers["lukes"]
    nodes.append(
        f'[node name="PlayerSpawn" type="Marker3D" parent="."]\nposition = Vector3({x+2.6},0.03,{z-2.05})\nrotation_degrees = Vector3(0,135,0)'
    )
    (OUT / "broome_orchard.tscn").write_text("\n\n".join(header + nodes) + "\n")
    print(len(built), "modules", len(assets), "resources", markers)
