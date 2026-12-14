"""M03 urban detail kit. Original low-poly art; no surveyed placement claims.
Run in disposable Blender background process. Produces editable .blend and GLB.
Blender X right, -Y front, Z up; glTF X right, +Z front, Y up.
"""
import bpy, math, random, json, sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/"assets/models/businesses/urban_details"
SRC=ROOT/"tools/art/businesses/source/urban_details"
TEX=ROOT/"assets/textures/businesses/urban_details"
for p in (OUT,SRC,TEX):p.mkdir(parents=True,exist_ok=True)
ROWS=[]
sys.path.insert(0, str(Path(__file__).resolve().parent))
def mat(name,c,img=None):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes=True;m.diffuse_color=(*c,1)
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*c,1);p.inputs["Roughness"].default_value=.88
    if img:
        t=m.node_tree.nodes.new("ShaderNodeTexImage");t.image=img;t.interpolation="Closest"
        m.node_tree.links.new(t.outputs["Color"],p.inputs["Base Color"])
    return m
def apply(o,m):
    o.data.materials.append(m);return o
def box(name,p,s,m):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p)
    o=bpy.context.object;o.name=name;o.dimensions=s
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return apply(o,m)
def cyl(name,p,r,h,m,n=10):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r,depth=h,location=p)
    o=bpy.context.object;o.name=name;return apply(o,m)
def rod(name,a,b,r,m,n=8):
    a,b=Vector(a),Vector(b)
    o=cyl(name,(a+b)/2,r,(b-a).length,m,n);o.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler();return o
def ico(name,p,s,m,level=1,seed=0):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=level,radius=1,location=p)
    o=bpy.context.object;o.name=name;rng=random.Random(seed)
    for v in o.data.vertices:v.co*=rng.uniform(.82,1.10)
    o.scale=s;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return apply(o,m)
def plane(name,verts,m):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],[(0,1,2,3)]);mesh.update()
    o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o)
    uv=mesh.uv_layers.new()
    for i,co in enumerate(((0,0),(1,0),(1,1),(0,1))):uv.data[i].uv=co
    return apply(o,m)
def bitmap(name,w,h,fn,alpha=False):
    im=bpy.data.images.new(name,width=w,height=h,alpha=alpha);vals=[]
    for y in range(h):
        for x in range(w):vals.extend(max(0,min(1,v)) for v in fn(x,y,w,h))
    im.pixels.foreach_set(vals);im.filepath_raw=str(TEX/(name+".png"));im.file_format="PNG";im.save();im.pack();return im
def label_image(name,label,bg,fg):
    # Original bitmap lettering shared with the storefront generator.
    from generate_storefronts import FONT
    scale=max(1,min(6, (256-12)//(6*len(label))))
    left=(256-6*len(label)*scale)//2;bottom=(64-7*scale)//2
    def fn(x,y,w,h):
        i=(x-left)//(6*scale);gx=((x-left)//scale)%6;gy=(y-bottom)//scale
        c=bg
        if 0<=i<len(label) and 0<=gx<5 and 0<=gy<7 and label[i] in FONT and FONT[label[i]].split("/")[6-gy][gx]=="1":c=fg
        if x<2 or x>w-3 or y<2 or y>h-3:c=fg
        return (*c,1)
    return bitmap(name,256,64,fn)
def street_sign():
    steel=mat("weathered galvanized",(.33,.35,.34))
    cyl("base",(0,0,.07),.12,.14,steel)
    cyl("post",(0,0,1.65),.045,3.3,steel)
    for label,z,turn in (("ORCHARD ST",3.13,False),("BROOME ST",3.40,True)):
        m=mat(label,(.06,.24,.12),label_image(label.replace(" ","_").lower(),label,(.06,.24,.12),(.88,.88,.77)))
        o=box("sign blade", (0,0,z),(.94,.035,.22),m)
        uv=o.data.uv_layers.active
        for f in o.data.polygons:
            for i in f.loop_indices:
                v=o.data.vertices[o.data.loops[i].vertex_index].co
                uv.data[i].uv=((v.x/.94+.5) if f.normal.y<0 else (.5-v.x/.94),v.z/.22+.5)
        if turn:o.rotation_euler.z=math.pi/2
def intercom(kind):
    steel=mat("brushed worn metal",(.38,.39,.36));dark=mat("blackened recess",(.06,.065,.06));ivory=mat("name labels",(.65,.61,.49))
    n=6 if kind=="intercom_6" else 12
    h=.31+n*.018
    box("back plate",(0,-.018,h/2),(.19,.036,h),steel)
    for j in range(4):
        for i in range(5):
            cylob=rod("speaker perforation",(-.048+i*.024,-.038,h-.06-j*.015),(-.048+i*.024,-.043,h-.06-j*.015),.004,dark,6)
    for j in range(n):
        z=.035+j*.018
        box("name slot",(-.024,-.041,z),(.095,.008,.012),ivory)
        rod("buzzer button",(.055,-.037,z),(.055,-.048,z),.006,dark,8)
    for x in (-.075,.075):
        for z in (.015,h-.015):rod("screw",(x,-.035,z),(x,-.041,z),.005,dark,6)
def trash(kind):
    black=mat("dirty black plastic",(.045,.048,.045));gray=mat("worn metal",(.25,.27,.25))
    if kind=="trash_bag":
        ico("bag",(0,0,.27),(.28,.23,.31),black,2,18)
        ico("tie",(0,0,.59),(.055,.035,.045),black,1,19)
    elif kind=="trash_bag_cluster":
        for i,(x,y,s) in enumerate(((-.22,0,.27),(.22,.05,.23),(0,.22,.19))):
            ico("bag",(x,y,s), (s,s*.85,s*1.1),black,2,i+30)
            ico("tie",(x,y,s*2.05),(.045,.04,.035),black,1,i)
    elif kind=="wire_trash_can":
        cyl("base",(0,0,.045),.25,.09,gray,12)
        cyl("inner bin",(0,0,.42),.215,.73,black,12)
        for i in range(16):
            a=i*math.tau/16
            rod("steel rib",(.24*math.cos(a),.24*math.sin(a),.07),(.27*math.cos(a),.27*math.sin(a),.79),.012,gray,6)
        cyl("rim",(0,0,.80),.285,.055,gray,16)
        cyl("dark opening illusion",(0,0,.83),.22,.01,black,16)
    elif kind=="wheelie_bin":
        box("body",(0,0,.49),(.56,.60,.84),black)
        box("lid",(0,0,.94),(.62,.65,.09),gray)
        for x in (-.25,.25):rod("wheel",(x-.055,.23,.11),(x+.055,.23,.11),.11,gray)
        rod("handle",(-.22,.35,.89),(.22,.35,.89),.025,gray)
def litter(kind):
    paper=mat("dirty paper",(.64,.59,.48));ink=mat("faded print",(.34,.17,.12));card=mat("cardboard",(.40,.29,.17));metal=mat("dull aluminum",(.49,.51,.48))
    if kind=="coffee_cup":
        cyl("cup",(0,0,.065),.047,.13,paper,10);cyl("lid",(0,0,.135),.052,.015,ink,10)
    elif kind=="crushed_can":
        o=cyl("can",(0,0,.036),.032,.115,metal,8);o.rotation_euler.y=math.pi/2
        o=cyl("label",(0,0,.036),.033,.07,ink,8);o.rotation_euler.y=math.pi/2
    elif kind=="paper_litter":
        ico("crumpled paper",(0,0,.025),(.10,.065,.028),paper,1,42)
    elif kind=="flattened_cardboard":
        box("sheet",(0,0,.012),(.55,.36,.024),card)
        o=box("fold",(0,.14,.026),(.55,.10,.02),card);o.rotation_euler.x=.15
        box("tape",(0,0,.025),(.045,.34,.003),paper)
    elif kind=="milk_crate":
        for x in (-.17,.17):
            for y in (-.17,.17):box("corner",(x,y,.15),(.035,.035,.30),ink)
        for z in (.025,.15,.29):
            for x in (-.17,.17):box("rail",(x,0,z),(.025,.35,.035),ink)
            for y in (-.17,.17):box("rail",(0,y,z),(.35,.025,.035),ink)
        box("base",(0,0,.02),(.35,.35,.04),ink)
    elif kind=="garbage_pile":
        ico("bag",(-.18,0,.23),(.27,.21,.25),mat("black plastic",(.045,.045,.04)),2,81)
        box("box",(.25,.03,.12),(.28,.27,.24),card)
        ico("paper",(.08,-.24,.035),(.11,.07,.035),paper,1,51)
def utility(kind):
    iron=mat("oxidized iron",(.14,.15,.14));steel=mat("steel",(.30,.31,.29));dark=mat("recess",(.045,.05,.045))
    if kind=="manhole":
        cyl("cover",(0,0,.012),.34,.024,iron,24)
        for j in range(5):
            for i in range(5):
                x=(i-2)*.10;y=(j-2)*.10
                if x*x+y*y<.082:box("tread",(x,y,.026),(.055,.035,.008),steel)
    elif kind=="storm_drain":
        box("rim",(0,0,.012),(.56,.34,.024),iron)
        box("dark inset",(0,0,.026),(.50,.28,.004),dark)
        for i in range(10):box("grate",(-.225+i*.05,0,.032),(.018,.28,.012),steel)
    elif kind=="utility_box":
        box("cabinet",(0,0,.56),(.50,.32,1.12),steel)
        box("door",(0,-.166,.56),(.44,.025,1.02),iron)
        box("latch",(.15,-.19,.57),(.045,.035,.10),steel)
        for j in range(6):box("vent",(0,-.184,.22+j*.027),(.24,.012,.012),dark)
    elif kind=="mailbox":
        blue=mat("weathered postal blue",(.075,.18,.29))
        for x in (-.22,.22):
            for y in (-.18,.18):box("leg",(x,y,.15),(.045,.045,.30),iron)
        box("body",(0,0,.68),(.53,.47,.78),blue)
        o=cyl("rounded top",(0,0,1.055),.235,.53,blue,12);o.rotation_euler.y=math.pi/2
        box("mail slot",(0,-.24,.87),(.34,.025,.055),dark)
def tree(kind):
    bark=mat("bark",(.25,.19,.13));leaf=mat("olive foliage",(.19,.28,.11));light=mat("leaf highlights",(.28,.37,.15));shade=mat("leaf shadow",(.12,.20,.08))
    seed=31 if kind=="street_tree_a" else 91;rng=random.Random(seed)
    height=3.5 if kind=="street_tree_a" else 4.4
    rod("trunk",(0,0,0),(0,.06,height*.66),.115,bark,9)
    for i in range(7):
        a=i*math.tau/7+rng.uniform(-.25,.25);r=rng.uniform(.48,1.04)
        p=(r*math.cos(a),r*math.sin(a),height*rng.uniform(.62,.88))
        rod("branch",(0,.04,height*.42),p,.045,bark,7)
        # Subdivision 1 keeps the crown inside the 1200 triangle cap.
        # Subdivision 2 is a smooth sphere and blows the budget.
        ico("leaf cluster",p,(.65,.58,.70),[leaf,light,shade][i%3],1,seed+i)
    ico("crown",(0,0,height*.90),(.74,.64,.70),leaf,1,seed)
def decal_textures():
    # Opaque overlays are avoided: PNG alpha retained, use alpha scissor in Godot
    # or bake these original marks into existing facade textures.
    for idx in range(6):
        rng=random.Random(500+idx)
        segments=[]
        for j in range(13):
            x=.10+j*.061;y=.50+rng.uniform(-.20,.20)
            segments.append((x,y,x+rng.uniform(.03,.13),y+rng.uniform(-.25,.25)))
        def fn(x,y,w,h):
            u=x/w;v=y/h;d=10
            for ax,ay,bx,by in segments:
                dx=bx-ax;dy=by-ay;t=max(0,min(1,((u-ax)*dx+(v-ay)*dy)/(dx*dx+dy*dy+1e-9)))
                d=min(d,math.hypot(u-ax-t*dx,v-ay-t*dy))
            c=[(.72,.70,.60),(.37,.15,.12),(.10,.12,.12)][idx%3]
            return (*c,1 if d<.009 else 0)
        bitmap("fictional_tag_%02d"%idx,256,128,fn,True)
    for idx in range(6):
        def fn(x,y,w,h):
            u=x/w;v=y/h
            if not (.08<u<.92 and .08<v<.92) or (u+v>1.72):return (0,0,0,0)
            c=(.72,.66,.53) if idx%2 else (.45,.16,.13)
            if .2<u<.8 and .3<v<.7 and (int(u*9)+int(v*7)+idx)%3==0:c=(.10,.12,.12)
            return (*c,1)
        bitmap("fictional_sticker_%02d"%idx,64,64,fn,True)
def finish(key,kind,anchor,policy,budget):
    obs=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    bpy.context.view_layer.update()
    if anchor=="ground":
        floor=min((o.matrix_world @ Vector(v)).z for o in obs for v in o.bound_box)
        for o in obs:o.location.z-=floor
        bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC/(key+".blend")))
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:o.select_set(True)
    # Join inherits the active object's rotation. Prefer an unrotated part,
    # then bake so the exported node is identity and accessors are Y-up.
    upright=[o for o in obs if abs(o.rotation_euler.x)+abs(o.rotation_euler.y)+abs(o.rotation_euler.z)<1e-4]
    bpy.context.view_layer.objects.active=upright[0] if upright else obs[0]
    bpy.ops.object.join();o=bpy.context.object;o.name=key
    bpy.context.scene.cursor.location=(0,0,0);bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
    o.data.calc_loop_triangles();tris=len(o.data.loop_triangles)
    assert tris<=budget,(key,tris,budget)
    pts=[o.matrix_world@Vector(v) for v in o.bound_box]
    lo=[min(p[i] for p in pts) for i in range(3)];hi=[max(p[i] for p in pts) for i in range(3)]
    path=OUT/(key+".glb")
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True)
    assert path.read_bytes()[:4]==b"glTF"
    ROWS.append(dict(asset_id=key,path="res://"+str(path.relative_to(ROOT)),category=kind,anchor=anchor,front="+Z",dimensions_m=[round(hi[i]-lo[i],4) for i in (0,2,1)],triangle_count=tris,triangle_budget=budget,material_slots=len(o.data.materials),collision_policy=policy,source_status="provisional_generic",verification_status="generated_pending_visual_review"))
if __name__=="__main__":
    groups=[
      (["orchard_broome_sign"],lambda k:street_sign(),"street_sign","ground","pole",500),
      (["intercom_6","intercom_12"],intercom,"facade","wall_baseline","none",1600),
      (["trash_bag","trash_bag_cluster","wire_trash_can","wheelie_bin"],trash,"sanitation","ground","none",1200),
      (["coffee_cup","crushed_can","paper_litter","flattened_cardboard","milk_crate","garbage_pile"],litter,"litter","ground","none",600),
      (["manhole","storm_drain","utility_box","mailbox"],utility,"infrastructure","ground","none",900),
      (["street_tree_a","street_tree_b"],tree,"vegetation","ground","trunk",1200)]
    for keys,fn,kind,anchor,policy,budget in groups:
        for key in keys:
            bpy.ops.wm.read_factory_settings(use_empty=True);fn(key);finish(key,kind,anchor,policy,budget)
    bpy.ops.wm.read_factory_settings(use_empty=True);decal_textures()
    (OUT/"DETAIL_MANIFEST.json").write_text(json.dumps({"schema_version":"1.0","assets":ROWS,"decals":{"directory":"res://assets/textures/businesses/urban_details/","tags":6,"stickers":6,"source":"original fictional markings","placement":"bake or alpha-scissor planes; no collision"}},indent=2)+"\n")
    print("Generated",len(ROWS),"detail models")
