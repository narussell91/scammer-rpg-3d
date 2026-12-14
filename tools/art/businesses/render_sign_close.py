import bpy
from mathutils import Vector
from pathlib import Path

out = Path("/Users/admin/Dev/scammer-integration-m03/docs/integration/m03/contact_sheets")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath="/Users/admin/Dev/scammer-integration-m03/assets/models/businesses/urban_details/orchard_broome_sign.glb")
scene = bpy.context.scene
names = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in names else "BLENDER_EEVEE"
scene.render.resolution_x = 900
scene.render.resolution_y = 420
cam_data = bpy.data.cameras.new("c")
cam_data.lens = 45
cam = bpy.data.objects.new("c", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
sun = bpy.data.lights.new("s", "SUN")
sun.energy = 4
so = bpy.data.objects.new("s", sun)
scene.collection.objects.link(so)
so.rotation_euler = (1.0, 0.2, 0.5)


def look(eye, target):
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()


look((0, -1.8, 3.28), (0, 0, 3.28))
scene.render.filepath = str(out / "sign_close_front.png")
bpy.ops.render.render(write_still=True)
look((1.5, -1.4, 3.45), (0, 0, 3.35))
scene.render.filepath = str(out / "sign_close_oblique.png")
bpy.ops.render.render(write_still=True)
print("SIGN_CLOSE_DONE")
