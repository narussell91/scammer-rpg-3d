"""M03 provisional business storefronts, editable BLEND + game-ready GLB.
Blender 5.x background only. Original textures, no photo pixels reused.
Coordinates: Blender X right, -Y outward, Z up -> GLB X right, +Z outward, Y up.
All widths and bay layouts are concept estimates, not surveyed.
"""
import bpy, json, math, random, argparse, sys
from pathlib import Path
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/"assets/models/businesses"
TEX=ROOT/"assets/textures/businesses"
SRC=ROOT/"tools/art/businesses/source"
for p in (OUT,TEX,SRC): p.mkdir(parents=True,exist_ok=True)
SPECS={
 "lukes":dict(width=8.0,height=3.4,door=.22,bays=3,frame=(.13,.13,.12),sign=(.075,.075,.07),ink=(.88,.85,.76),label="LUKE'S",display="resale",awning=False,ref="https://lukes.store/pages/about-luke",bin="1005447"),
 "bar_valentina":dict(width=6.5,height=3.35,door=.51,bays=2,frame=(.13,.14,.12),sign=(.16,.19,.15),ink=(.87,.75,.53),label="BAR VALENTINA",display="bar",awning=True,ref="https://barvalentinanyc.com/",bin="1005447"),
 "dudleys":dict(width=8.5,height=3.5,door=.82,bays=4,frame=(.13,.22,.18),sign=(.12,.22,.18),ink=(.89,.77,.48),label="DUDLEY'S",display="bistro",awning=True,ref="https://www.dudleysnyc.com/",bin="1005447"),
 "sunday_to_sunday":dict(width=6.0,height=3.35,door=.77,bays=3,frame=(.14,.13,.12),sign=(.10,.10,.09),ink=(.89,.85,.72),label="SUNDAY TO SUNDAY",display="cafe",awning=True,stripe=True,ref="https://sundaytosundaynyc.com/",bin="1005274"),
 "kallmeyer":dict(width=7.0,height=3.45,door=.50,bays=2,frame=(.13,.13,.12),sign=(.11,.11,.10),ink=(.91,.87,.78),label="KALLMEYER",display="boutique",awning=False,ref="https://kallmeyer.nyc/shop",bin="1005448")
}
# Hand-authored bitmap lettering; deliberately not a claim of exact logo typography.
FONT=dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ'",[
"01110/10001/10001/11111/10001/10001/10001","11110/10001/10001/11110/10001/10001/11110","01111/10000/10000/10000/10000/10000/01111","11110/10001/10001/10001/10001/10001/11110","11111/10000/10000/11110/10000/10000/11111","11111/10000/10000/11110/10000/10000/10000","01111/10000/10000/10111/10001/10001/01111","10001/10001/10001/11111/10001/10001/10001","11111/00100/00100/00100/00100/00100/11111","00111/00010/00010/00010/10010/10010/01100","10001/10010/10100/11000/10100/10010/10001","10000/10000/10000/10000/10000/10000/11111","10001/11011/10101/10101/10001/10001/10001","10001/11001/10101/10011/10001/10001/10001","01110/10001/10001/10001/10001/10001/01110","11110/10001/10001/11110/10000/10000/10000","01110/10001/10001/10001/10101/10010/01101","11110/10001/10001/11110/10100/10010/10001","01111/10000/10000/01110/00001/00001/11110","11111/00100/00100/00100/00100/00100/00100","10001/10001/10001/10001/10001/10001/01110","10001/10001/10001/10001/10001/01010/00100","10001/10001/10001/10101/10101/11011/10001","10001/10001/01010/00100/01010/10001/10001","10001/10001/01010/00100/00100/00100/00100","11111/00001/00010/00100/01000/10000/11111","00100/00100/01000/00000/00000/00000/00000"]))
def image(name,w,h,fn):
    img=bpy.data.images.new(name,width=w,height=h,alpha=False)
    vals=[]
    for y in range(h):
        for x in range(w):
            vals.extend((*[max(0,min(1,c)) for c in fn(x,y,w,h)],1))
    img.pixels.foreach_set(vals)
    img.filepath_raw=str(TEX/(name+".png"));img.file_format="PNG";img.save();img.pack()
    return img
def material(name,color,img=None):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    n=m.node_tree.nodes;p=n.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.82
    if img:
        t=n.new("ShaderNodeTexImage");t.image=img;t.interpolation="Closest"
        m.node_tree.links.new(t.outputs["Color"],p.inputs["Base Color"])
    return m
def weather(c,x,y,rng,amount=1):
    dirt=(.035*rng.random()+.045*(math.sin(x*.14)*math.sin(y*.11)))*amount
    if rng.random()<.014*amount: dirt-=.12
    return tuple(v-dirt for v in c)
def textures(key,s):
    rng=random.Random(key)
    label=s["label"];scale=min(5, int(480/(6*len(label))))
    left=(512-len(label)*6*scale)//2; bottom=(64-7*scale)//2
    def sign(x,y,w,h):
        i=(x-left)//(6*scale); gx=((x-left)//scale)%6;gy=(y-bottom)//scale
        c=s["sign"]
        if 0<=i<len(label) and 0<=gx<5 and 0<=gy<7 and label[i] in FONT:
            if FONT[label[i]].split("/")[6-gy][gx]=="1":c=s["ink"]
        return weather(c,x,y,rng,.65)
    def frame(x,y,w,h):
        c=s["frame"]
        if y<10:c=tuple(v*.68 for v in c)
        # localized paint chips and sticker residue, no copied tags
        if 7<x<20 and 9<y<25 and (x+y)%7!=0:c=(.39,.35,.29)
        return weather(c,x,y,rng,1)
    def window(x,y,w,h):
        u=x/w;v=y/h; kind=s["display"]
        c=(.22,.19,.15) if kind!="boutique" else (.49,.43,.34)
        # Dark ceiling, floor and rear wall, stylized opaque interior illusion.
        if v>.83:c=(.15,.13,.10)
        if v<.14:c=(.24,.19,.14)
        if .72<v<.76 and int(u*8)%3==1:c=(.87,.69,.39)
        if kind in ("resale","boutique"):
            if .26<v<.66:
                if abs(v-.62)<.016:c=(.46,.39,.28)
                elif (int(u*19)%3)!=0:
                    c=[(.27,.30,.26),(.42,.31,.23),(.19,.22,.25),(.55,.49,.37)][int(u*19)%4]
            if .16<v<.23:c=(.43,.34,.23)
        else:
            if .42<v<.65 and int(u*23)%4!=0:c=(.43,.28,.14)
            if .37<v<.40:c=(.55,.38,.20)
            if .19<v<.25 and int(u*5)%2==0:c=(.47,.33,.20)
        if abs(u-.18-v*.20)<.035 or abs(u-.72-v*.13)<.025:
            c=tuple(a*.76+b*.24 for a,b in zip(c,(.52,.61,.62)))
        return weather(c,x,y,rng,.42)
    def canopy(x,y,w,h):
        c=(.51,.19,.15) if s.get("stripe") and (x//16)%2 else ((.69,.63,.49) if s.get("stripe") else s["sign"])
        return weather(c,x,y,rng,.75)
    return [image(key+"_sign",512,64,sign),image(key+"_frame",128,128,frame),image(key+"_display",256,256,window),image(key+"_awning",128,128,canopy)]
def box(name,x,z,w,h,depth,front,mat):
    # front is outward depth from baseline. Geometry centered at y=-front+depth/2.
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,-front+depth/2,z))
    o=bpy.context.object;o.name=name;o.dimensions=(w,depth,h)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(mat)
    uv=o.data.uv_layers.active
    for p in o.data.polygons:
        for i in p.loop_indices:
            q=o.data.vertices[o.data.loops[i].vertex_index].co
            uv.data[i].uv=(q.x/w+.5,q.z/h+.5)
    return o
def build(key,s):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w,h=s["width"],s["height"]
    images=textures(key,s)
    frame=material("weathered_frame",s["frame"],images[1])
    sign=material("painted_fascia",s["sign"],images[0])
    display=material("opaque_display",(.3,.27,.22),images[2])
    stone=material("threshold",(.31,.29,.25))
    metal=material("hardware",(.43,.32,.16))
    awn=material("weathered_canvas",s["sign"],images[3])
    # Storefront only: no tenant entry, no upper floors or building shell.
    box("Fascia",0,h-.29,w,.58,.14,.18,sign)
    box("Top cornice",0,h-.04,w,.08,.22,.25,frame)
    box("Fascia lower rail",0,h-.61,w,.08,.18,.21,frame)
    top=h-.65; sill=.37
    door_w=1.12
    center=max(-w/2+.85,min(w/2-.85,(s["door"]-.5)*w))
    dl,dr=center-door_w/2,center+door_w/2
    for x in (-w/2+.075,w/2-.075,dl,dr):
        box("Structural jamb",x,top/2,.15,top,.18,.19,frame)
    box("Door glass",center,1.45,door_w-.16,2.10,.035,.075,display)
    box("Door bottom panel",center,.21,door_w-.14,.42,.1,.13,frame)
    box("Door top rail",center,2.51,door_w-.10,.12,.10,.16,frame)
    box("Door handle",center+.32,1.08,.045,.22,.065,.23,metal)
    box("Threshold",center,.035,door_w,.07,.24,.24,stone)
    if top>2.66:box("Door transom",center,(2.66+top)/2,door_w-.14,top-2.66,.035,.10,display)
    spans=[(-w/2+.15,dl-.08),(dr+.08,w/2-.15)]
    for a,b in spans:
        if b-a<.12:continue
        n=max(1,round(s["bays"]*(b-a)/(w-door_w)))
        for i in range(n):
            l=a+(b-a)*i/n;r=a+(b-a)*(i+1)/n;mid=(l+r)/2
            box("Display pane",mid,(sill+top)/2,r-l-.035,top-sill,.035,.065,display)
            box("Kickplate",mid,sill/2,r-l,sill,.14,.17,frame)
            box("Sill",mid,sill,r-l,.07,.19,.22,stone)
            if i:box("Mullion",l,(sill+top)/2,.065,top-sill,.10,.17,frame)
            if key in ("dudleys","bar_valentina"):
                box("Window sash",mid,1.42,r-l,.05,.08,.15,frame)
                box("Window vertical sash",mid,(sill+top)/2,.045,top-sill,.08,.15,frame)
    if s["awning"]:
        o=box("Sloped awning",0,top+.04,w,.065,.78,.83,awn)
        o.rotation_euler.x=.22
        box("Awning valance",0,top-.09,w,.17,.055,.84,awn)
    # Save editable components, then export joined runtime mesh.
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC/(key+".blend")))
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:o.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.object.join();o=bpy.context.object;o.name=key
    bpy.context.scene.cursor.location=(0,0,0);bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
    o.data.calc_loop_triangles();tris=len(o.data.loop_triangles)
    assert tris<=2500 and len(o.data.materials)<=6,(key,tris,len(o.data.materials))
    pts=[o.matrix_world@Vector(v) for v in o.bound_box]
    lo=[min(p[i] for p in pts) for i in range(3)];hi=[max(p[i] for p in pts) for i in range(3)]
    assert abs(lo[2])<.005,(key,lo)
    path=OUT/(key+".glb")
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True)
    assert path.read_bytes()[:4]==b"glTF"
    return dict(business_id=key,path="res://"+str(path.relative_to(ROOT)),width_m=round(hi[0]-lo[0],3),height_m=round(hi[2]-lo[2],3),depth_m=round(hi[1]-lo[1],3),anchor="frontage_midpoint_ground",front="+Z",source_status="provisional",source_refs=[s["ref"],"Owner accepted generated concept art for provisional game use; not a verified photo"],triangle_count=tris,material_slots=len(o.data.materials),verification_status="generated",building_id="bin:"+s["bin"],door_center_x_m=round(center,3),placement_note="Align with confirmed commercial interval, regenerate width/door ratio if required; do not cover tenant entrance. No decorative collision.")
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--spec-overrides",type=Path)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if args.spec_overrides:
        overrides=json.loads(args.spec_overrides.read_text())
        for key,patch in overrides.items():
            assert key in SPECS and set(patch)<= {"width","height","door","bays"}
            SPECS[key].update(patch)
    rows=[]
    for key,s in SPECS.items():
        # Width follows the measured commercial interval. Bar Valentina's
        # Orchard share is 17.515 m; the triangle cap below stays the budget.
        assert 3<=s["width"]<=18.5 and 3.32<=s["height"]<=4.5 and 0<=s["door"]<=1
        rows.append(build(key,s))
    (OUT/"MANIFEST.json").write_text(json.dumps(dict(schema_version="1.0",assets=rows),indent=2)+"\n")
    print(json.dumps(rows,indent=2))
