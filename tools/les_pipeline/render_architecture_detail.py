"""Render isolated contract asset study, not a gameplay scene."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix
p=argparse.ArgumentParser();p.add_argument("--delivery",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--building",default="bin:1005272")
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
doc=json.loads((a.delivery/"manifest.json").read_text())
for b in doc["buildings"]:
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(a.delivery/b["asset"]["model"]))
    for ob in set(bpy.data.objects)-before:
        if not ob.parent:
            e,n=b["placement"]["anchor_en_m"];bearing=math.radians(b["placement"]["front_bearing_deg"])
            ob.matrix_world=Matrix.Translation((e,n,0)) @ Matrix.Rotation(math.atan2(math.sin(bearing),-math.cos(bearing)),4,"Z") @ ob.matrix_world
bpy.ops.mesh.primitive_plane_add(size=180,location=(0,-30,-.03))
g=bpy.context.object;mat=bpy.data.materials.new("ground");mat.diffuse_color=(.21,.205,.19,1);g.data.materials.append(mat)
b=next(b for b in doc["buildings"] if b["building_id"]==a.building);e,n=b["placement"]["anchor_en_m"];theta=math.radians(b["placement"]["front_bearing_deg"]);normal=Vector((math.sin(theta),math.cos(theta),0));tangent=Vector((-math.cos(theta),math.sin(theta),0));target=Vector((e,n,b["dimensions"]["roof_height_m"]*.77))
bpy.ops.object.camera_add(location=target+normal*17+tangent*5+Vector((0,0,1.2)))
cam=bpy.context.object;cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=9.2
scene=bpy.context.scene;scene.camera=cam
bpy.ops.object.light_add(type="AREA",location=target+normal*30+Vector((0,0,30)))
light=bpy.context.object;light.data.energy=43000;light.data.shape="DISK";light.data.size=25;light.rotation_euler=(target-light.location).to_track_quat("-Z","Y").to_euler()
scene.world=bpy.data.worlds.new("Sky");scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.55,.65,.8,1);scene.world.node_tree.nodes["Background"].inputs[1].default_value=.45
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=24;scene.cycles.use_denoising=False
scene.render.resolution_x=1000;scene.render.resolution_y=850;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG";scene.render.filepath=str(a.out)
bpy.ops.render.render(write_still=True)

