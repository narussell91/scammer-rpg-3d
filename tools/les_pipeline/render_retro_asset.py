"""Three-quarter neutral viewport-style presentation, not delivered world geometry."""
import argparse,sys,math
from pathlib import Path
import bpy
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument("--model",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(a.model))
pts=[ob.matrix_world@Vector(c) for ob in bpy.context.scene.objects if ob.type=="MESH" for c in ob.bound_box]
lo=Vector(tuple(min(c[i] for c in pts) for i in range(3)));hi=Vector(tuple(max(c[i] for c in pts) for i in range(3)));center=(lo+hi)/2
def flat(name,col):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*col,1)
    n=m.node_tree.nodes.new("ShaderNodeEmission");n.inputs["Color"].default_value=(*col,1)
    m.node_tree.links.new(n.outputs[0],m.node_tree.nodes.get("Material Output").inputs["Surface"]);return m
def cube(name,center,size,material):
    bpy.ops.mesh.primitive_cube_add(size=1,location=center)
    o=bpy.context.object;o.name=name;o.scale=size;o.data.materials.append(material);return o
ground=flat("Preview gray",(.631,.631,.631));grid=flat("Preview grid",(.42,.42,.42));slab=flat("Preview sidewalk",(.27,.26,.24))
bpy.ops.mesh.primitive_plane_add(size=200,location=(center.x,center.y,-.26));bpy.context.object.data.materials.append(ground)
for i in range(-18,19,2):
    cube("grid", (center.x+i,center.y,-.25),(.018,72,.008),grid)
    cube("grid", (center.x,center.y+i,-.25),(72,.018,.008),grid)
cube("presentation slab",(center.x,center.y,-.13),(hi.x-lo.x+.75,hi.y-lo.y+1.9,.25),slab)
origin=Vector((lo.x-1,lo.y-1,-.24))
for i,col in enumerate(((.8,.03,.03),(.03,.65,.04),(.03,.10,.8))):
    size=[.045,.045,.045];size[i]=1.0;loc=origin.copy();loc[i]+=.5
    cube("preview axis",loc,size,flat("axis",col))
target=center.copy();target.z*=.96
bpy.ops.object.camera_add(location=target+Vector((-.42,-.95,.79))*33)
cam=bpy.context.object;cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=max(hi.z-lo.z,hi.y-lo.y)*1.62
s=bpy.context.scene;s.camera=cam;s.world=bpy.data.worlds.new("Gray");s.world.color=(.63,.63,.63)
s.view_settings.view_transform="Standard"
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=8;s.cycles.use_denoising=False
s.render.resolution_x=900;s.render.resolution_y=900;s.render.resolution_percentage=100;s.render.image_settings.file_format="PNG";s.render.filepath=str(a.out)
bpy.ops.render.render(write_still=True)
