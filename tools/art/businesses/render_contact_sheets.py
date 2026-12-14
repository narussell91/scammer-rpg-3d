"""Front and oblique contact renders of the generated GLBs. Blender background only."""
import bpy
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "assets/models/businesses"
OUT = ROOT / "docs/integration/m03/contact_sheets"
OUT.mkdir(parents=True, exist_ok=True)

FOCUS = {
    "lukes.glb", "bar_valentina.glb", "dudleys.glb", "sunday_to_sunday.glb", "kallmeyer.glb",
    "orchard_broome_sign.glb", "intercom_6.glb", "intercom_12.glb",
    "sedan.glb", "taxi.glb", "box_truck.glb", "bicycle.glb", "cargo_van.glb",
    "trash_bag_cluster.glb", "street_tree_a.glb", "street_tree_b.glb",
    "wheelie_bin.glb", "manhole.glb", "storm_drain.glb",
}


def engine():
    names = {item.identifier for item in bpy.context.scene.render.bl_rna.properties["engine"].enum_items}
    for candidate in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
        if candidate in names:
            return candidate
    return "BLENDER_WORKBENCH"


def setup(scene):
    scene.render.engine = engine()
    scene.render.resolution_x = 640
    scene.render.resolution_y = 400
    scene.render.film_transparent = False
    if hasattr(scene, "eevee"):
        scene.eevee.taa_render_samples = 8
    world = bpy.data.worlds.new("neutral")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.62, 0.66, 0.70, 1)
        bg.inputs[1].default_value = 0.85
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 3.2
    sun_data.angle = 0.4
    sun = bpy.data.objects.new("sun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(52), 0, math.radians(32))
    fill_data = bpy.data.lights.new("fill", "SUN")
    fill_data.energy = 1.1
    fill = bpy.data.objects.new("fill", fill_data)
    scene.collection.objects.link(fill)
    fill.rotation_euler = (math.radians(70), 0, math.radians(-140))
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def bounds():
    lows = [1e9, 1e9, 1e9]
    highs = [-1e9, -1e9, -1e9]
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            world = obj.matrix_world @ __import__("mathutils").Vector(corner)
            for i in range(3):
                lows[i] = min(lows[i], world[i])
                highs[i] = max(highs[i], world[i])
    return lows, highs


def look(cam, eye, target):
    cam.location = eye
    direction = __import__("mathutils").Vector(target) - __import__("mathutils").Vector(eye)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render_one(path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cam = setup(scene)
    bpy.ops.import_scene.gltf(filepath=str(path))
    low, high = bounds()
    center = [(low[i] + high[i]) * 0.5 for i in range(3)]
    size = max(high[i] - low[i] for i in range(3))
    dist = max(size * 1.7, 1.2)
    eye_z = max(center[2], size * 0.35)
    # Imported glTF: asset +Z (outward) is Blender -Y.
    views = {
        "front": (center[0], center[1] - dist, eye_z),
        "oblique": (center[0] + dist * 0.72, center[1] - dist * 0.72, eye_z + size * 0.15),
    }
    written = []
    for name, eye in views.items():
        if path.name not in FOCUS and name != "oblique":
            continue
        look(cam, eye, (center[0], center[1], center[2] * 0.85))
        dest = OUT / f"{path.stem}_{name}.png"
        scene.render.filepath = str(dest)
        bpy.ops.render.render(write_still=True)
        written.append(dest.name)
    return written


if __name__ == "__main__":
    files = sorted(SRC.rglob("*.glb"))
    print("engine", engine(), "count", len(files))
    for path in files:
        print("render", path.name, render_one(path))
    print("CONTACT_SHEETS_DONE", len(files))
