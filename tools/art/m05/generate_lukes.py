"""Authored Luke's storefront study. Blender 4.3+ / 5.x, standalone.
Concept-based dimensions, NOT a survey. X right, -Y street, Z up.
Never overwrites an artist's working file. No production world changes.
"""

import argparse, math, random, sys, json
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "art_source/blender/m05/lukes")
    p.add_argument("--revision", default="v001")
    p.add_argument("--render", action="store_true")
    return p.parse_args(
        sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    )


A = parse()
OUT = A.out.resolve()
assert A.revision.isalnum(), "Use an alphanumeric revision"
BLEND = OUT / ("lukes_" + A.revision + ".blend")
if BLEND.exists():
    raise FileExistsError(
        str(BLEND) + "; choose a new revision to protect manual edits"
    )
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.unit_settings.system = "METRIC"
S.unit_settings.length_unit = "METERS"
S.unit_settings.scale_length = 1


def collection(name):
    c = bpy.data.collections.new(name)
    S.collection.children.link(c)
    return c


C = {
    n: collection(n)
    for n in (
        "01_MASONRY",
        "02_FRAME",
        "03_DOOR",
        "04_SIGN",
        "05_DISPLAY",
        "06_FIXTURES",
        "07_GLASS",
        "90_PREVIEW_ONLY",
        "91_REVIEW_CAMERA",
    )
}


def move(o, c):
    for old in list(o.users_collection):
        old.objects.unlink(o)
    C[c].objects.link(o)
    return o


def mat(name, color, rough=0.9):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    return m


def texture(name, fn):
    n = 256
    im = bpy.data.images.new(name, width=n, height=n, alpha=False)
    pixels = []
    for y in range(n):
        for x in range(n):
            pixels.extend((*[max(0, min(1, v)) for v in fn(x, y)], 1))
    im.pixels.foreach_set(pixels)
    im.pack()
    return im


def mapped(name, color, im):
    m = mat(name, color)
    n = m.node_tree.nodes
    t = n.new("ShaderNodeTexImage")
    t.image = im
    t.interpolation = "Closest"
    m.node_tree.links.new(
        t.outputs["Color"], n.get("Principled BSDF").inputs["Base Color"]
    )
    return m


def brick(x, y):
    row = y // 16
    u = (x + (row % 2) * 32) % 64
    v = y % 16
    if u < 2 or v < 2:
        return (0.43, 0.39, 0.33)
    rng = random.Random(row * 1000 + (x + (row % 2) * 32) // 64)
    d = rng.uniform(-0.045, 0.045) + 0.018 * math.sin(x * 2.1 + y * 3.7)
    return (0.46 + d, 0.23 + d, 0.16 + d)


def worn(base, seed):
    def fn(x, y):
        r = random.Random(seed + x * 73 + y * 1531)
        large = 0.045 * math.sin(x * 0.056) * math.cos(y * 0.082)
        d = large + r.uniform(-0.025, 0.025)
        if r.random() < 0.012:
            d += 0.12
        return tuple(v + d for v in base)

    return fn


M = {
    "brick": mapped(
        "Red brick | replaceable diffuse",
        (0.46, 0.23, 0.16),
        texture("brick_256", brick),
    ),
    "stone": mapped(
        "Weathered stone | diffuse",
        (0.53, 0.50, 0.44),
        texture("stone_256", worn((0.53, 0.50, 0.44), 7)),
    ),
    "iron": mapped(
        "Painted black iron | diffuse",
        (0.085, 0.09, 0.09),
        texture("iron_256", worn((0.085, 0.09, 0.09), 9)),
    ),
    "awning": mapped(
        "Black canvas | diffuse",
        (0.07, 0.08, 0.085),
        texture("canvas_256", worn((0.07, 0.08, 0.085), 13)),
    ),
    "aluminum": mapped(
        "Oxidized aluminum | diffuse",
        (0.48, 0.49, 0.46),
        texture("aluminum_256", worn((0.48, 0.49, 0.46), 11)),
    ),
    "wood": mapped(
        "Warm timber | diffuse",
        (0.31, 0.21, 0.13),
        texture("wood_256", worn((0.31, 0.21, 0.13), 19)),
    ),
    "wall": mat("Interior cream", (0.43, 0.37, 0.27)),
    "dark": mat("Interior shadow", (0.055, 0.049, 0.043)),
    "blue": mat("Sign powder blue", (0.29, 0.65, 0.79)),
    "white": mat("Warm offwhite", (0.75, 0.72, 0.65)),
    "brass": mat("Handle aged brass", (0.42, 0.31, 0.15)),
}
for i, c in enumerate(
    (
        (0.17, 0.23, 0.30),
        (0.60, 0.52, 0.36),
        (0.45, 0.13, 0.09),
        (0.18, 0.23, 0.17),
        (0.68, 0.65, 0.57),
        (0.19, 0.18, 0.18),
    )
):
    M["cloth" + str(i)] = mat("Garment " + str(i), c)


def box(name, p, s, m, c, uv_scale=None):
    assert min(s) > 0, (name, s)
    bpy.ops.mesh.primitive_cube_add(size=1, location=p)
    o = bpy.context.object
    o.name = name
    o.dimensions = s
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(M[m])
    move(o, c)
    if uv_scale:
        uv = o.data.uv_layers.active
        for face in o.data.polygons:
            axis = max(range(3), key=lambda i: abs(face.normal[i]))
            axes = [i for i in range(3) if i != axis]
            for j in face.loop_indices:
                v = o.data.vertices[o.data.loops[j].vertex_index].co
                uv.data[j].uv = (
                    v[axes[0]] / uv_scale + 0.5,
                    v[axes[1]] / uv_scale + 0.5,
                )
    return o


def mesh(name, verts, faces, m, c):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    C[c].objects.link(o)
    me.materials.append(M[m])
    return o


def rod(name, a, b, r, m, c, n=8):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=n, radius=r, depth=(b - a).length, location=(a + b) / 2
    )
    o = bpy.context.object
    o.name = name
    o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    o.data.materials.append(M[m])
    return move(o, c)


def label(name, body, x, y, z, width, height, m="blue"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.size = 1
    cu.resolution_u = 1
    cu.extrude = 0
    o = bpy.data.objects.new(name, cu)
    C["04_SIGN"].objects.link(o)
    o.location = (x, y, z)
    o.rotation_euler = (math.pi / 2, 0, 0)
    cu.materials.append(M[m])
    bpy.context.view_layer.update()
    # Font is an editable placeholder; preserve proportions.
    scale = min(width / max(o.dimensions.x, 0.001), height / max(o.dimensions.z, 0.001))
    o.scale = (scale, scale, scale)
    return o


# Narrow concept module, NOT the full 12.774 m M03 commercial interval.
# Left brick pier, inset door left of broad merchandise window, ornate right jamb.
W = 4.2
H = 3.78
left = -W / 2
right = W / 2
B = box
B("Brick pier", (-1.78, 0.10, 1.79), (0.64, 0.38, 3.58), "brick", "01_MASONRY", 0.96)
B("Stone cap", (0, 0.10, 3.68), (W, 0.46, 0.20), "stone", "01_MASONRY", 1.2)
B("Right structural jamb", (1.98, 0.03, 1.79), (0.24, 0.40, 3.58), "iron", "01_MASONRY")
# Ornamental cast iron: stepped border and inset panels, not high-poly carving.
for z, h in ((0.34, 0.48), (1.50, 1.55), (2.76, 0.65)):
    B(
        "Cast iron recessed panel",
        (1.98, -0.205, z),
        (0.15, 0.035, h),
        "iron",
        "02_FRAME",
    )
    for x in (1.91, 2.05):
        B(
            "Raised molding",
            (x, -0.24, z),
            (0.025, 0.045, h + 0.04),
            "aluminum",
            "02_FRAME",
        )
    for zz in (z - h / 2, z + h / 2):
        B("Panel end trim", (1.98, -0.24, zz), (0.17, 0.045, 0.025), "iron", "02_FRAME")
for z in (0.11, 0.62, 2.33, 3.15):
    B("Pilaster band", (1.98, -0.20, z), (0.25, 0.12, 0.075), "iron", "02_FRAME")
# Closed shallow display room. No see-through world boundaries.
B("Display backing", (0, 1.65, 1.65), (W, 0.12, 3.3), "wall", "05_DISPLAY")
for x in (left + 0.055, right - 0.055):
    B("Display return wall", (x, 0.95, 1.65), (0.11, 1.52, 3.3), "wall", "05_DISPLAY")
B("Display ceiling", (0, 0.94, 3.27), (W, 1.55, 0.10), "dark", "05_DISPLAY")
B("Display floor", (0, 0.94, 0.045), (W, 1.55, 0.09), "wood", "05_DISPLAY", 1.1)
for x in (-1.42, -0.22, 1.79):
    B(
        "Storefront upright",
        (x, -0.10, 1.52),
        (0.085, 0.19, 3.04),
        "aluminum",
        "02_FRAME",
    )
B(
    "Storefront transom",
    (0.18, -0.12, 2.98),
    (3.22, 0.17, 0.095),
    "aluminum",
    "02_FRAME",
)
# Recessed left door and fixed transom, separate selectable pieces.
dx = -0.82
dy = 0.12
dw = 1.08
for x in (dx - dw / 2, dx + dw / 2):
    B("Door frame upright", (x, dy, 1.20), (0.065, 0.12, 2.40), "aluminum", "03_DOOR")
for z in (0.065, 1.05, 2.36):
    B("Door cross rail", (dx, dy, z), (dw, 0.10, 0.075), "aluminum", "03_DOOR")
B("Door threshold", (dx, -0.025, 0.035), (1.19, 0.40, 0.07), "stone", "03_DOOR")
B("Opaque upper transom", (dx, 0.10, 2.70), (1.09, 0.06, 0.53), "white", "03_DOOR")
rod(
    "Door handle",
    (dx + 0.38, dy - 0.085, 1.06),
    (dx + 0.38, dy - 0.085, 1.33),
    0.022,
    "brass",
    "03_DOOR",
)
for z in (1.06, 1.33):
    rod(
        "Handle standoff",
        (dx + 0.38, dy - 0.085, z),
        (dx + 0.38, dy - 0.015, z),
        0.017,
        "brass",
        "03_DOOR",
    )
# Display sill and kickplate are distinct physical pieces.
B("Display plinth", (0.78, -0.025, 0.28), (1.94, 0.24, 0.56), "aluminum", "02_FRAME")
B("Inset dark base", (0.78, -0.158, 0.23), (1.66, 0.035, 0.32), "dark", "02_FRAME")
B("Stone sill", (0.78, -0.13, 0.61), (2.02, 0.33, 0.09), "stone", "02_FRAME")
# Shaped box awning: tapered upper and lower edges, deep overhang.
xa, xb = -1.46, 1.87
profile = [
    (0.02, 3.04),
    (-0.33, 3.04),
    (-0.67, 3.22),
    (-0.67, 3.48),
    (-0.17, 3.62),
    (0.02, 3.62),
]
verts = [(x, y, z) for x in (xa, xb) for y, z in profile]
faces = [tuple(reversed(range(6))), tuple(range(6, 12))] + [
    (i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)
]
awning = mesh("Faceted box awning", verts, faces, "awning", "04_SIGN")
uv = awning.data.uv_layers.new()
for poly in awning.data.polygons:
    for j in poly.loop_indices:
        v = awning.data.vertices[awning.data.loops[j].vertex_index].co
        uv.data[j].uv = ((v.x - xa) / (xb - xa), (v.z - 3.04) / 0.58)
label(
    "Editable fascia lettering",
    "Luke's  BUY SELL TRADE  ·  261",
    0.20,
    -0.682,
    3.35,
    3.04,
    0.19,
)
# Clothing silhouettes: actual thickness, individual hangers and rack.
for x in (-0.02, 1.51):
    rod(
        "Garment rack upright",
        (x, 1.02, 0.09),
        (x, 1.02, 2.22),
        0.024,
        "iron",
        "05_DISPLAY",
    )
rod(
    "Garment rack rail",
    (-0.02, 1.02, 2.22),
    (1.51, 1.02, 2.22),
    0.025,
    "aluminum",
    "05_DISPLAY",
)


def shirt(name, x, y, z, m, scale=1):
    outline = [
        (-0.16, 0),
        (-0.30, -0.08),
        (-0.24, -0.26),
        (-0.14, -0.22),
        (-0.14, -0.57),
        (0.14, -0.57),
        (0.14, -0.22),
        (0.24, -0.26),
        (0.30, -0.08),
        (0.16, 0),
        (0.075, -0.07),
        (-0.075, -0.07),
    ]
    n = len(outline)
    vv = [
        (x + u * scale, y + d, z + v * scale)
        for d in (-0.018, 0.018)
        for u, v in outline
    ]
    ff = [tuple(reversed(range(n))), tuple(range(n, n * 2))] + [
        (i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)
    ]
    o = mesh(name, vv, ff, m, "05_DISPLAY")
    for a, b in (
        ((x - 0.19 * scale, y, z + 0.015), (x, y, z + 0.10)),
        ((x, y, z + 0.10), (x + 0.19 * scale, y, z + 0.015)),
        ((x, y, z + 0.10), (x, y, z + 0.16)),
    ):
        rod("Wood hanger", a, b, 0.009, "wood", "05_DISPLAY", 6)
    return o


for i in range(6):
    # Face the street, overlap slightly, and stagger depth for visible layering.
    shirt(
        "Hanging garment %02d" % i,
        0.13 + i * 0.25,
        1.02 + (i % 2) * 0.08,
        2.06,
        "cloth" + str(i),
        0.72,
    )
for i, x in enumerate((0.28, 1.25)):
    shirt("Wall display tee " + str(i), x, 1.54, 2.88, "cloth" + str((i + 2) % 6), 0.82)
B("Window display shelf", (0.81, 0.65, 0.83), (1.83, 0.55, 0.08), "wood", "05_DISPLAY")
for i in range(3):
    for j in range(2):
        B(
            "Folded garment",
            (0.18 + i * 0.54, 0.61, 0.90 + j * 0.055),
            (0.35, 0.29, 0.055),
            "cloth" + str((i + j) % 6),
            "05_DISPLAY",
        )
# Lamp on brick pier: angular lantern cage with warm opaque panes.
B(
    "Lantern mounting plate",
    (-1.76, -0.13, 2.48),
    (0.13, 0.075, 0.22),
    "iron",
    "06_FIXTURES",
)
rod(
    "Lantern arm",
    (-1.76, -0.16, 2.51),
    (-1.76, -0.38, 2.51),
    0.022,
    "iron",
    "06_FIXTURES",
)
B("Lantern glass", (-1.76, -0.38, 2.34), (0.15, 0.15, 0.22), "white", "06_FIXTURES")
for x in (-1.84, -1.68):
    for y in (-0.46, -0.30):
        rod("Lantern cage", (x, y, 2.23), (x, y, 2.45), 0.011, "iron", "06_FIXTURES", 6)
for z in (2.22, 2.46):
    B("Lantern end", (-1.76, -0.38, z), (0.19, 0.19, 0.04), "iron", "06_FIXTURES")
B(
    "Security camera bracket",
    (-1.76, -0.14, 2.91),
    (0.12, 0.08, 0.14),
    "iron",
    "06_FIXTURES",
)
camera = B(
    "Security camera housing",
    (-1.76, -0.29, 2.90),
    (0.16, 0.29, 0.12),
    "aluminum",
    "06_FIXTURES",
)
camera.rotation_euler.x = -0.18
B("Camera lens", (-1.76, -0.44, 2.88), (0.075, 0.025, 0.055), "dark", "06_FIXTURES")
# Optional glass, disabled in viewport/render until artist chooses a shader.
glass = mat("Optional glass | artist setup", (0.42, 0.55, 0.57))
M["glass"] = glass
for name, p, s in (
    ("Display glazing", (0.78, -0.035, 1.80), (1.93, 0.012, 2.32)),
    ("Door upper glazing", (dx, dy + 0.025, 1.71), (1.0, 0.012, 1.23)),
    ("Door lower glazing", (dx, dy + 0.025, 0.56), (1.0, 0.012, 0.93)),
):
    B(name, p, s, "glass", "07_GLASS")
C["07_GLASS"].hide_viewport = True
C["07_GLASS"].hide_render = True
label("Editable window logo", "Luke's", 0.80, -0.067, 1.78, 1.38, 0.35)
label("Editable window subtitle", "Buy   Sell   Trade", 0.80, -0.069, 1.40, 1.28, 0.13)
# Window letters are independent from the optional glass and remain visible.
# Preview slab only. Exclude from later runtime export.
B(
    "Preview sidewalk",
    (0, -0.65, -0.085),
    (4.65, 1.8, 0.17),
    "stone",
    "90_PREVIEW_ONLY",
    1.2,
)
for x in (-1.16, 0, 1.16):
    B(
        "Sidewalk seam",
        (x, -0.65, 0.001),
        (0.009, 1.8, 0.002),
        "dark",
        "90_PREVIEW_ONLY",
    )


# Neutral asset-view camera and lighting; not part of game model.
def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()


bpy.ops.object.camera_add(location=(6.7, -9.8, 5.4))
cam = move(bpy.context.object, "91_REVIEW_CAMERA")
aim(cam, (0, 0.1, 1.8))
cam.data.type = "ORTHO"
cam.data.ortho_scale = 6.7
S.camera = cam
for name, p, power, size in (
    ("Key", (2, -5, 7), 950, 5),
    ("Fill", (-4, -2, 4), 350, 4),
):
    bpy.ops.object.light_add(type="AREA", location=p)
    o = move(bpy.context.object, "91_REVIEW_CAMERA")
    o.name = name
    o.data.energy = power
    o.data.shape = "DISK"
    o.data.size = size
    aim(o, (0, 0, 1.6))
S.world = bpy.data.worlds.new("Neutral review")
S.world.use_nodes = True
S.world.node_tree.nodes.get("Background").inputs[0].default_value = (
    0.48,
    0.48,
    0.48,
    1,
)
S.world.node_tree.nodes.get("Background").inputs[1].default_value = 0.6
S.render.engine = (
    "BLENDER_EEVEE_NEXT" if bpy.app.version < (5, 0, 0) else "BLENDER_EEVEE"
)
S.render.resolution_x = 1000
S.render.resolution_y = 1000
S.render.resolution_percentage = 100
S.view_settings.view_transform = "Standard"
bpy.ops.object.select_all(action="DESELECT")
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            sp = area.spaces.active
            sp.shading.type = "MATERIAL"
            sp.region_3d.view_distance = 7.5
            sp.region_3d.view_location = (0, 0, 1.8)
            sp.region_3d.view_rotation = cam.rotation_euler.to_quaternion()
# Validate base mesh counts; editable text not included until converted.
tri = 0
for key, col in C.items():
    if key.startswith("9"):
        continue
    for o in col.objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            tri += len(o.data.loop_triangles)
report = {
    "asset": "lukes",
    "revision": A.revision,
    "style": "retro_low_poly_game_asset/1.0.0",
    "source": "owner-approved Nano Banana concept, not measured photo",
    "width_m": W,
    "height_m": H,
    "door_center_x_m": dx,
    "mesh_triangles_excluding_text": tri,
    "production_integration": False,
    "owner_visual_approval": False,
    "notes": [
        "Concept width differs from M03 12.774 m frontage. Do not replace full frontage directly.",
        "Glass disabled pending artist setup; all display geometry editable.",
        "No final logo font, NPC or dog modeled; no runtime export yet.",
    ],
}
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
(OUT / ("lukes_" + A.revision + ".json")).write_text(
    json.dumps(report, indent=2) + "\n"
)
if A.render:
    S.render.filepath = str(OUT / ("lukes_" + A.revision + ".png"))
    bpy.ops.render.render(write_still=True)
print(json.dumps(report, indent=2))
