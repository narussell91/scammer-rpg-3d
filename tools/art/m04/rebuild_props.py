"""Replace the placed sedan, taxi, hatchback, SUV, and street trees.

Blender Z-up, front -Y, ground at z=0. glTF export is Y-up with +Z forward.
One atlas material per vehicle. Trees use alpha-scissor leaf cards.
Run:
  blender --background --factory-startup --python-exit-code 1 --python tools/art/m04/rebuild_props.py
"""

import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
VEHICLE_OUT = ROOT / "assets/models/businesses/urban_expansion"
TREE_OUT = ROOT / "assets/models/businesses/urban_details"
SOURCE = ROOT / "tools/art/businesses/source/m04"

BODY = (0.02, 0.52, 0.48, 0.98)
GLASS = (0.52, 0.62, 0.74, 0.90)
TIRE = (0.02, 0.05, 0.22, 0.28)
CHROME = (0.28, 0.05, 0.48, 0.28)
WHITE = (0.55, 0.30, 0.72, 0.48)
RED = (0.78, 0.30, 0.95, 0.48)
TRIM = (0.78, 0.05, 0.95, 0.22)


def begin():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def atlas_image(name, body):
    size = 256
    image = bpy.data.images.new(name, width=size, height=size, alpha=False)
    regions = {
        BODY: body,
        GLASS: (0.16, 0.24, 0.28),
        TIRE: (0.05, 0.05, 0.05),
        CHROME: (0.55, 0.56, 0.52),
        WHITE: (0.86, 0.84, 0.74),
        RED: (0.55, 0.09, 0.07),
        TRIM: (0.07, 0.07, 0.07),
    }
    values = [0.15, 0.15, 0.15, 1.0] * (size * size)
    for (u0, v0, u1, v1), color in regions.items():
        x0, x1 = int(u0 * size), int(u1 * size)
        y0, y1 = int(v0 * size), int(v1 * size)
        for y in range(y0, y1):
            for x in range(x0, x1):
                i = (y * size + x) * 4
                values[i : i + 3] = color
    image.pixels.foreach_set(values)
    folder = SOURCE / "textures"
    folder.mkdir(parents=True, exist_ok=True)
    image.filepath_raw = str(folder / f"{name}.png")
    image.file_format = "PNG"
    image.save()
    image.pack()
    return image


def material_from(image):
    mat = bpy.data.materials.new(image.name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.82
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Linear"
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def part(name, loc, size, uv, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    layer = obj.data.uv_layers.active
    u0, v0, u1, v1 = uv
    for datum in layer.data:
        datum.uv.x = u0 + datum.uv.x * (u1 - u0)
        datum.uv.y = v0 + datum.uv.y * (v1 - v0)
    return obj


def wheel(x, y, radius, mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=radius, depth=0.22, location=(x, y, radius))
    obj = bpy.context.object
    obj.rotation_euler = (0.0, math.pi / 2.0, 0.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.data.materials.append(mat)
    layer = obj.data.uv_layers.active
    u0, v0, u1, v1 = TIRE
    for datum in layer.data:
        datum.uv.x = u0 + (datum.uv.x % 1.0) * (u1 - u0)
        datum.uv.y = v0 + (datum.uv.y % 1.0) * (v1 - v0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius * 0.45, depth=0.24, location=(x, y, radius))
    hub = bpy.context.object
    hub.rotation_euler = (0.0, math.pi / 2.0, 0.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    hub.data.materials.append(mat)
    layer = hub.data.uv_layers.active
    u0, v0, u1, v1 = CHROME
    for datum in layer.data:
        datum.uv.x = u0 + (datum.uv.x % 1.0) * (u1 - u0)
        datum.uv.y = v0 + (datum.uv.y % 1.0) * (v1 - v0)


def car(kind, spec):
    begin()
    image = atlas_image(kind, spec["color"])
    mat = material_from(image)
    length = spec["L"]
    width = spec["W"]
    height = spec["H"]
    radius = 0.32 if kind != "suv" else 0.36
    for x in (-width * 0.46, width * 0.46):
        for y in (-length * 0.31, length * 0.31):
            wheel(x, y, radius, mat)
    body_w = width * 0.86
    part("rocker", (0, 0.0, radius + 0.16), (body_w, length * 0.86, 0.32), BODY, mat)
    part("hood", (0, -length * 0.30, radius + 0.36), (body_w * 0.96, length * 0.32, 0.22), BODY, mat)
    if spec["trunk"]:
        part("trunk", (0, length * 0.30, radius + 0.34), (body_w * 0.96, length * 0.26, 0.20), BODY, mat)
    cabin_l, cabin_y = spec["cabin"]
    part("cabin", (0, cabin_y, radius + 0.62), (body_w * 0.90, cabin_l, height * 0.42), BODY, mat)
    part("roof", (0, cabin_y + 0.04, height - 0.06), (body_w * 0.72, cabin_l * 0.78, 0.10), BODY, mat)
    part("front bumper", (0, -length * 0.47, radius * 0.85), (body_w * 1.02, 0.10, 0.18), CHROME, mat)
    part("rear bumper", (0, length * 0.47, radius * 0.85), (body_w * 1.02, 0.10, 0.16), CHROME, mat)
    for i, z in enumerate((radius + 0.28, radius + 0.38, radius + 0.48)):
        part(f"grille_{i}", (0, -length * 0.49, z), (0.62, 0.03, 0.045), TRIM, mat)
    for x in (-0.48, 0.48):
        part("headlight", (x, -length * 0.48, radius + 0.34), (0.28, 0.04, 0.12), WHITE, mat)
        part("taillight", (x, length * 0.48, radius + 0.40), (0.26, 0.04, 0.10), RED, mat)
    part("windscreen", (0, cabin_y - cabin_l * 0.46, radius + 0.78), (body_w * 0.78, 0.04, height * 0.28), GLASS, mat)
    part("rear glass", (0, cabin_y + cabin_l * 0.42, radius + 0.74), (body_w * 0.74, 0.04, height * 0.22), GLASS, mat)
    for x in (-body_w * 0.46, body_w * 0.46):
        part("side glass", (x, cabin_y, radius + 0.78), (0.03, cabin_l * 0.62, height * 0.24), GLASS, mat)
        part("door seam", (x, cabin_y * 0.2, radius + 0.48), (0.015, 0.02, 0.55), TRIM, mat)
        part("mirror", (x * 1.08, cabin_y - cabin_l * 0.28, radius + 0.95), (0.16, 0.10, 0.08), BODY, mat)
    for x in (-width * 0.40, width * 0.40):
        for y in (-length * 0.31, length * 0.31):
            part("arch", (x, y, radius + 0.18), (0.18, radius * 1.7, radius * 0.9), TRIM, mat)
    if spec.get("sign"):
        part("taxi sign", (0, cabin_y, height + 0.06), (0.42, 0.16, 0.10), WHITE, mat)
        part("belt", (0, 0.0, radius + 0.55), (body_w * 1.01, length * 0.70, 0.06), TRIM, mat)
    if spec.get("rails"):
        for x in (-0.28, 0.28):
            part("rail", (x, cabin_y, height + 0.04), (0.04, cabin_l * 0.7, 0.04), TRIM, mat)
    export_joined(kind, VEHICLE_OUT, 3000)


def leaf_image():
    size = 128
    image = bpy.data.images.new("foliage", width=size, height=size, alpha=True)
    values = [0.0, 0.0, 0.0, 0.0] * (size * size)
    # Irregular olive clusters with holes, so a card does not read as a solid disc.
    blobs = [
        (0.42, 0.62, 0.28, (0.32, 0.42, 0.22)),
        (0.68, 0.48, 0.24, (0.40, 0.49, 0.26)),
        (0.30, 0.38, 0.18, (0.24, 0.34, 0.16)),
        (0.58, 0.78, 0.16, (0.28, 0.38, 0.18)),
        (0.78, 0.70, 0.12, (0.36, 0.46, 0.22)),
        (0.22, 0.70, 0.11, (0.22, 0.32, 0.14)),
    ]
    holes = [(0.50, 0.55, 0.08), (0.36, 0.48, 0.05), (0.64, 0.62, 0.06)]
    for cx, cy, rad, color in blobs:
        for y in range(size):
            for x in range(size):
                u = (x + 0.5) / size
                v = (y + 0.5) / size
                if math.hypot(u - cx, v - cy) > rad:
                    continue
                if any(math.hypot(u - hx, v - hy) < hr for hx, hy, hr in holes):
                    continue
                i = (y * size + x) * 4
                values[i : i + 4] = (*color, 1.0)
    image.pixels.foreach_set(values)
    folder = SOURCE / "textures"
    folder.mkdir(parents=True, exist_ok=True)
    image.filepath_raw = str(folder / "foliage.png")
    image.file_format = "PNG"
    image.save()
    image.pack()
    return image


def leaf_material(image):
    mat = bpy.data.materials.new("foliage")
    mat.use_nodes = True
    if hasattr(mat, "blend_method"):
        mat.blend_method = "CLIP"
    if hasattr(mat, "alpha_threshold"):
        mat.alpha_threshold = 0.5
    mat.use_backface_culling = False
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.9
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Linear"
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mat.node_tree.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    return mat


def tree(kind):
    begin()
    bark = bpy.data.materials.new("bark")
    bark.use_nodes = True
    bark.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.28, 0.20, 0.13, 1)
    bark.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.92
    leaves = leaf_material(leaf_image())
    height = 2.55 if kind == "street_tree_a" else 2.85
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.09, depth=height, location=(0, 0, height * 0.5))
    trunk = bpy.context.object
    trunk.data.materials.append(bark)
    for branch_i, (bx, by, bz, rot) in enumerate(
        ((0.22, 0.08, height - 0.15, (0.7, 0.2, 0.4)), (-0.16, -0.1, height - 0.05, (-0.5, 0.3, -0.8)))
    ):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.045, depth=0.85, location=(bx, by, bz))
        branch = bpy.context.object
        branch.rotation_euler = rot
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        branch.data.materials.append(bark)
        _ = branch_i
    shift = 0.35 if kind == "street_tree_b" else 0.0
    # Wide, flat, uneven canopy. A ring of equal cards reads as a lollipop.
    cards = [
        (0.2, 0.15, 0.55, 1.55, 0.85),
        (1.1, 0.85, 0.15, 1.35, 0.7),
        (2.0, 0.35, 0.85, 1.2, 0.95),
        (2.8, 1.05, 0.35, 1.6, 0.65),
        (3.7, 0.2, 0.2, 1.15, 0.8),
        (4.5, 0.7, 0.7, 1.4, 0.55),
        (5.3, 0.45, 1.0, 1.05, 0.75),
        (0.6, 1.15, 0.45, 1.25, 0.6),
    ]
    for i, (yaw, radius, lift, width, card_h) in enumerate(cards):
        yaw += shift
        z = height + 0.15 + lift
        loc = (math.cos(yaw) * radius, math.sin(yaw) * radius * 0.85, z)
        bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=(1.15 + 0.12 * (i % 3), 0.2 * i, yaw))
        card = bpy.context.object
        card.dimensions = (width, card_h, 0.0)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        card.data.materials.append(leaves)
    export_joined(kind, TREE_OUT, 1200)


def force_foliage_mask(path):
    """Blender 5 writes linked alpha as BLEND. Leaf cards need a cutout."""
    import json
    import struct

    data = path.read_bytes()
    offset = 12
    chunks = []
    while offset + 8 <= len(data):
        length, kind = struct.unpack_from("<II", data, offset)
        chunks.append((kind, data[offset + 8 : offset + 8 + length]))
        offset += 8 + length
    rewritten = []
    for kind, chunk in chunks:
        if kind == 0x4E4F534A:
            document = json.loads(chunk)
            for material in document.get("materials", []):
                if material.get("name") == "foliage":
                    material["alphaMode"] = "MASK"
                    material["alphaCutoff"] = 0.5
            raw = json.dumps(document, separators=(",", ":")).encode("utf-8")
            raw += b" " * ((4 - len(raw) % 4) % 4)
            rewritten.append((kind, raw))
        else:
            rewritten.append((kind, chunk))
    body = b"".join(struct.pack("<II", len(chunk), kind) + chunk for kind, chunk in rewritten)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)


def export_joined(name, folder, budget):
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.data.calc_loop_triangles()
    tris = len(obj.data.loop_triangles)
    if tris > budget:
        raise RuntimeError(f"{name} {tris} over {budget}")
    corners = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
    mins = [min(corner[i] for corner in corners) for i in range(3)]
    maxs = [max(corner[i] for corner in corners) for i in range(3)]
    if abs(mins[2]) > 0.02:
        raise RuntimeError(f"{name} ground contact {mins[2]}")
    SOURCE.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE / f"{name}.blend"))
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.glb"
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True)
    if path.read_bytes()[:4] != b"glTF":
        raise RuntimeError(f"{name} export missing glTF header")
    if name.startswith("street_tree"):
        force_foliage_mask(path)
    print(json.dumps({"asset": name, "triangles": tris, "mins": [round(v, 4) for v in mins], "maxs": [round(v, 4) for v in maxs], "path": str(path.relative_to(ROOT))}))


def main():
    cars = {
        "sedan": {"L": 4.55, "W": 1.72, "H": 1.42, "cabin": (2.05, 0.10), "trunk": True, "color": (0.18, 0.30, 0.44)},
        "taxi": {"L": 4.75, "W": 1.78, "H": 1.48, "cabin": (2.10, 0.08), "trunk": True, "color": (0.74, 0.58, 0.16), "sign": True},
        "hatchback": {"L": 3.90, "W": 1.68, "H": 1.52, "cabin": (2.20, 0.02), "trunk": False, "color": (0.48, 0.14, 0.12)},
        "suv": {"L": 4.65, "W": 1.88, "H": 1.78, "cabin": (2.45, 0.02), "trunk": False, "color": (0.16, 0.26, 0.16), "rails": True},
    }
    for name, spec in cars.items():
        car(name, spec)
    for name in ("street_tree_a", "street_tree_b"):
        tree(name)


if __name__ == "__main__":
    main()
