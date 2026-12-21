"""Render isolated multi-building asset preview; not the game's world scene."""
import argparse
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--assets",type=Path,required=True)
p.add_argument("--out",type=Path,required=True)
args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
index=json.loads((args.assets/"asset_index.json").read_text())
for a in index["assets"]:
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(args.assets/a["path"]))
    new=set(bpy.data.objects)-before
    x,y,z=a["position_godot_m"]
    for o in new:
        if not o.parent: o.location += Vector((x,-z,y))
bpy.ops.mesh.primitive_plane_add(size=160,location=(0,-25,-.03))
ground=bpy.context.object
m=bpy.data.materials.new("neutral preview ground");m.diffuse_color=(.19,.20,.21,1);ground.data.materials.append(m)
bpy.ops.object.camera_add(location=(-80,-13,31))
cam=bpy.context.object;target=Vector((8,-33,9))
cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
cam.data.type="ORTHO";cam.data.ortho_scale=65;bpy.context.scene.camera=cam
bpy.ops.object.light_add(type="AREA",location=(-30,-20,50))
light=bpy.context.object;light.data.energy=65000;light.data.shape="DISK";light.data.size=55
light.rotation_euler=(target-light.location).to_track_quat("-Z","Y").to_euler()
scene=bpy.context.scene
scene.world.color=(.45,.45,.45)
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=24;scene.cycles.use_denoising=False;scene.render.resolution_x=1280;scene.render.resolution_y=800
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG";scene.render.filepath=str(args.out)
bpy.ops.render.render(write_still=True)
