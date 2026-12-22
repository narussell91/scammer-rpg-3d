"""Render isolated contract asset study, not a gameplay scene."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix
p=argparse.ArgumentParser();p.add_argument("--delivery",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--concept-escapes",action="store_true")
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
if a.concept_escapes:
    # Purely illustrative overlay, never written into the contract delivery.
    # Continuous platform spans neighboring window bays, on primary front only.
    sys.path.insert(0,str(Path(__file__).parent))
    from blender_generate import box_batch,mat
    iron=mat("concept dark iron",(.045,.041,.035))
    for b in doc["buildings"]:
        if b["building_id"] not in ("bin:1005272","bin:1005271","bin:1005270"):continue
        place=b["placement"];e,n=place["anchor_en_m"];theta=math.radians(place["front_bearing_deg"])
        tangent=(-math.cos(theta),math.sin(theta));out=(math.sin(theta),math.cos(theta))
        profile=b["x_upstream"]["design_profile"]
        h=b["dimensions"]["roof_height_m"];ground=profile["base"];stories=profile["stories"]
        pitch=(h-.42-ground)/stories;w=math.dist(b["footprint_en_m"][b["frontage_edges"][0]],b["footprint_en_m"][(b["frontage_edges"][-1]+1)%len(b["footprint_en_m"])])
        span=w*.66;left=-span/2;right=span/2;depth=.86;boxes=[]
        def box(x,y,z,dx,dy,dz):
            boxes.append(((e+x*tangent[0]+y*out[0],n+x*tangent[1]+y*out[1],z),tangent,out,(dx,dy,dz),0))
        def beam(x1,y1,z1,x2,y2,z2,thick):
            def world(x,y,z):return Vector((e+x*tangent[0]+y*out[0],n+x*tangent[1]+y*out[1],z))
            a=world(x1,y1,z1);b=world(x2,y2,z2);d=b-a
            bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)/2)
            ob=bpy.context.object;ob.rotation_mode="QUATERNION";ob.rotation_quaternion=d.to_track_quat("Z","Y")
            ob.scale=(thick,thick,d.length);ob.data.materials.append(iron)
        heights=[ground+pitch*f+(pitch-min(1.83,pitch*.66))*.48-.13 for f in range(stories)]
        for floor,z in enumerate(heights):
            # Deck with transverse slats and rails; platform allows access from both bays.
            box(0,depth/2,z,span,depth,.07)
            for edge in (left+.025,right-.025):
                box(edge,depth/2,z+.46,.045,depth,.055)
                box(edge,depth/2,z+.92,.055,depth,.055)
                for k in range(3):box(edge,.12+k*.33,z+.465,.035,.035,.93)
            box(0,depth-.025,z+.93,span,.055,.055)
            for k in range(int(span/.19)+1):
                x=left+.04+k*.19
                if x<right:box(x,depth-.025,z+.47,.035,.035,.91)
            # Alternating stair direction between balconies. Steps are visibly connected.
            if floor:
                prev=heights[floor-1];sign=(-1)**floor;steps=15
                x1=sign*(left+.35);x2=sign*(right-.35)
                for y in (depth,depth+.39):
                    beam(x1,y,prev-.05,x2,y,z-.05,.065)
                beam(x1,depth+.40,prev+.9,x2,depth+.40,z+.9,.045)
                for k in range(steps):
                    f=(k+.5)/steps;x=sign*(left+.35+(span-.7)*f);zz=prev+(z-prev)*f
                    box(x,depth+.18,zz,max(.16,(span-.7)/steps+.025),.43,.05)
                    box(x,depth+.40,zz+.46,.034,.034,.90)
            else:
                # Retracted lower ladder is shown above street level, not on a party wall.
                for x in (left+.12,left+.48):
                    box(x,.72,z-1.05,.045,.045,2.1)
                for k in range(8):box(left+.30,.72,z-.15-k*.25,.42,.04,.04)
        box_batch("CONCEPT_ONLY_ironwork_"+b["building_id"],boxes,[iron])
bpy.ops.mesh.primitive_plane_add(size=180,location=(0,-30,-.03))
g=bpy.context.object;mat=bpy.data.materials.new("ground");mat.diffuse_color=(.21,.205,.19,1);g.data.materials.append(mat)
target=Vector((-2,-32,7.8));normal=Vector((-.932,.362,0))
bpy.ops.object.camera_add(location=target+normal*47+Vector((0,0,1.5)))
cam=bpy.context.object;cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler();cam.data.type="ORTHO";cam.data.ortho_scale=47
scene=bpy.context.scene;scene.camera=cam
bpy.ops.object.light_add(type="AREA",location=target+normal*30+Vector((0,0,30)))
light=bpy.context.object;light.data.energy=43000;light.data.shape="DISK";light.data.size=25;light.rotation_euler=(target-light.location).to_track_quat("-Z","Y").to_euler()
scene.world=bpy.data.worlds.new("Sky");scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.55,.65,.8,1);scene.world.node_tree.nodes["Background"].inputs[1].default_value=.45
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=24;scene.cycles.use_denoising=False
scene.render.resolution_x=1200;scene.render.resolution_y=720;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG";scene.render.filepath=str(a.out)
bpy.ops.render.render(write_still=True)
