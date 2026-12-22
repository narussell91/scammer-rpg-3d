"""Review-only Blender streetscape: real masses + interpretive dressing.

Pavement and street plane are preview geometry, not surveyed game assets.
"""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
p=argparse.ArgumentParser()
p.add_argument("--delivery",type=Path,required=True);p.add_argument("--dressing",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--view",choices=("street","elevation"),default="street");p.add_argument("--concept-ironwork",action="store_true")
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
doc=json.loads((a.delivery/"manifest.json").read_text())
for b in doc["buildings"]:
    before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(a.delivery/b["asset"]["model"]))
    for ob in set(bpy.data.objects)-before:
        if not ob.parent:
            e,n=b["placement"]["anchor_en_m"];bearing=math.radians(b["placement"]["front_bearing_deg"])
            ob.matrix_world=Matrix.Translation((e,n,0))@Matrix.Rotation(math.atan2(math.sin(bearing),-math.cos(bearing)),4,"Z")@ob.matrix_world
bpy.ops.import_scene.gltf(filepath=str(a.dressing/"dressing.glb"))
if a.concept_ironwork:
    # Optional visual-only study. Do NOT export into the dressing or building manifests.
    from m09_ironwork import rail_texture,module
    import tempfile
    # The temporary texture is packed by the module. All file writes stay outside deliveries.
    with tempfile.TemporaryDirectory() as tmp:
        rail=Path(tmp)/"rails.png";rail_texture(rail)
        for b in doc["buildings"]:
            bid=b["building_id"]
            if bid not in ("bin:1005272","bin:1005270"):continue
            p=b["x_upstream"]["design_profile"];ring=b["footprint_en_m"];start=Vector((*ring[b["frontage_edges"][0]],0));end=Vector((*ring[(b["frontage_edges"][-1]+1)%len(ring)],0));w=(end-start).length;t=(end-start).normalized()
            h=b["dimensions"]["roof_height_m"];g=p["base"];pitch=(h-.78-g)/p["stories"];wh=min(1.83,pitch*.58)
            # Span adjacent two bays, leaving the third bay's AC units out of the module.
            u=w*(.375 if bid=="bin:1005272" else .625)
            center=start+t*u;center.z=g+(pitch-wh)*.43-.12
            before=set(bpy.data.objects)
            module(min(5.5,w/4+1.8),pitch,p["stories"],rail)
            if bid=="bin:1005270":
                # Two cloth swatches draped on the concept railing only. Not an egress claim.
                from blender_generate import mesh_obj
                for i,(x,col) in enumerate(((-.44,(.36,.45,.48,1)),(.12,(.50,.42,.29,1)))):
                    cloth=bpy.data.materials.new("PREVIEW laundry "+str(i));cloth.diffuse_color=col
                    z=pitch+.92
                    mesh_obj("PREVIEW_ONLY_laundry",[(x,-.94,z),(x+.39,-.94,z),(x+.38,-.97,z-.47),(x-.02,-.97,z-.40)],[(0,1,2,3)],[cloth])

            xf=Matrix.Translation(center)@Matrix.Rotation(math.atan2(t.y,t.x),4,"Z")
            for ob in set(bpy.data.objects)-before:
                if not ob.parent:ob.matrix_world=xf@ob.matrix_world

def flat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);return m
pave=[flat("concrete "+str(i),(.34+i*.018,.325+i*.017,.29+i*.016)) for i in range(4)]
curb=flat("curb",(.48,.46,.42));road=flat("road",(.095,.10,.105))
def slab(name,c,t,out,w,d,h,mat):
    bpy.ops.mesh.primitive_cube_add(size=1,location=c)
    ob=bpy.context.object;ob.name=name;ob.rotation_euler.z=math.atan2(t[1],t[0]);ob.scale=(w,d,h);ob.data.materials.append(mat)
for b in doc["buildings"]:
    ring=b["footprint_en_m"];start=Vector((*ring[b["frontage_edges"][0]],0));end=Vector((*ring[(b["frontage_edges"][-1]+1)%len(ring)],0));t=(end-start).normalized();out=Vector((t.y,-t.x,0));w=(end-start).length
    tiles=max(1,math.ceil(w/1.45))
    for k in range(tiles):
        for j in range(2):
            c=start+t*(w*(k+.5)/tiles)+out*(.62+j*1.25)+Vector((0,0,.071))
            slab("PREVIEW pavement",c,t,out,w/tiles-.018,1.23,.142,pave[(k+j*3)%4])
        c=start+t*(w*(k+.5)/tiles)+out*2.56+Vector((0,0,.07))
        slab("PREVIEW curb",c,t,out,w/tiles-.014,.15,.14,curb)
bpy.ops.mesh.primitive_plane_add(size=180,location=(0,-30,-.018));bpy.context.object.data.materials.append(road)
target=Vector((-2,-32,6.9));normal=Vector((-.932,.362,0));tangent=Vector((-.362,-.932,0))
if a.view=="street":
    camera=target+normal*11-tangent*8;camera.z=1.70
    target=Vector((-3,-37,4.9))
else:camera=target+normal*47+Vector((0,0,1.5))
bpy.ops.object.camera_add(location=camera)
cam=bpy.context.object;cam.rotation_euler=(target-camera).to_track_quat("-Z","Y").to_euler()
if a.view=="street":cam.data.type="PERSP";cam.data.lens=24
else:cam.data.type="ORTHO";cam.data.ortho_scale=47
s=bpy.context.scene;s.camera=cam;s.world=bpy.data.worlds.new("Sky");s.world.use_nodes=True
s.world.node_tree.nodes["Background"].inputs[0].default_value=(.53,.64,.82,1);s.world.node_tree.nodes["Background"].inputs[1].default_value=.5
bpy.ops.object.light_add(type="AREA",location=target+normal*20+Vector((0,0,22)))
light=bpy.context.object;light.data.energy=29000;light.data.shape="DISK";light.data.size=22;light.rotation_euler=(target-light.location).to_track_quat("-Z","Y").to_euler()
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16;s.cycles.use_denoising=False
s.render.resolution_x=1280;s.render.resolution_y=800;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG";s.render.filepath=str(a.out)
bpy.ops.render.render(write_still=True)
