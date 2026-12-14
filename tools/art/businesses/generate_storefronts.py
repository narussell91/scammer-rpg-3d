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
        t=n.new("ShaderNodeTexImage");t.image=img;t.interpolation="Linear"
        m.node_tree.links.new(t.outputs["Color"],p.inputs["Base Color"])
    return m
def weather(c,x,y,rng,amount=1):
    # Low-frequency grime only. Per-pixel chips read as static and shimmer.
    dirt=(.04*math.sin(x*.05)+.03*math.sin(y*.04)+.02*math.sin((x+y)*.02))*amount
    return tuple(max(0,min(1,v-dirt)) for v in c)
GLYPHS={
"A":[[(0.16,0.04),(0.50,0.96),(0.84,0.04)],[(0.30,0.40),(0.70,0.40)]],
"B":[[(0.18,0.04),(0.18,0.96),(0.62,0.96),(0.80,0.82),(0.80,0.58),(0.58,0.50),(0.18,0.50)],[(0.18,0.50),(0.64,0.50),(0.82,0.34),(0.82,0.16),(0.18,0.04)]],
"C":[[(0.82,0.18),(0.62,0.04),(0.28,0.04),(0.14,0.22),(0.14,0.78),(0.28,0.96),(0.62,0.96),(0.82,0.82)]],
"D":[[(0.18,0.04),(0.18,0.96),(0.58,0.96),(0.84,0.74),(0.84,0.26),(0.58,0.04),(0.18,0.04)]],
"E":[[(0.82,0.04),(0.18,0.04),(0.18,0.96),(0.82,0.96)],[(0.18,0.50),(0.68,0.50)]],
"F":[[(0.18,0.04),(0.18,0.96),(0.82,0.96)],[(0.18,0.52),(0.66,0.52)]],
"G":[[(0.78,0.22),(0.60,0.04),(0.28,0.04),(0.14,0.24),(0.14,0.76),(0.30,0.96),(0.66,0.96),(0.84,0.78),(0.84,0.48),(0.52,0.48)]],
"H":[[(0.18,0.04),(0.18,0.96)],[(0.82,0.04),(0.82,0.96)],[(0.18,0.50),(0.82,0.50)]],
"I":[[(0.28,0.04),(0.72,0.04)],[(0.50,0.04),(0.50,0.96)],[(0.28,0.96),(0.72,0.96)]],
"J":[[(0.30,0.16),(0.42,0.04),(0.62,0.04),(0.74,0.18),(0.74,0.96)],[(0.48,0.96),(0.80,0.96)]],
"K":[[(0.18,0.04),(0.18,0.96)],[(0.80,0.96),(0.18,0.48),(0.80,0.04)]],
"L":[[(0.18,0.96),(0.18,0.04),(0.82,0.04)]],
"M":[[(0.12,0.04),(0.12,0.96),(0.50,0.48),(0.88,0.96),(0.88,0.04)]],
"N":[[(0.16,0.04),(0.16,0.96),(0.84,0.04),(0.84,0.96)]],
"O":[[(0.28,0.04),(0.14,0.24),(0.14,0.76),(0.28,0.96),(0.72,0.96),(0.86,0.76),(0.86,0.24),(0.72,0.04),(0.28,0.04)]],
"P":[[(0.18,0.04),(0.18,0.96),(0.66,0.96),(0.84,0.80),(0.84,0.60),(0.66,0.46),(0.18,0.46)]],
"Q":[[(0.28,0.04),(0.14,0.24),(0.14,0.76),(0.28,0.96),(0.72,0.96),(0.86,0.76),(0.86,0.24),(0.72,0.04),(0.28,0.04)],[(0.58,0.28),(0.88,0.02)]],
"R":[[(0.18,0.04),(0.18,0.96),(0.64,0.96),(0.82,0.80),(0.82,0.60),(0.60,0.46),(0.18,0.46)],[(0.52,0.46),(0.84,0.04)]],
"S":[[(0.80,0.82),(0.62,0.96),(0.30,0.96),(0.16,0.80),(0.28,0.62),(0.72,0.46),(0.84,0.28),(0.70,0.04),(0.28,0.04),(0.14,0.18)]],
"T":[[(0.10,0.96),(0.90,0.96)],[(0.50,0.96),(0.50,0.04)]],
"U":[[(0.16,0.96),(0.16,0.28),(0.30,0.04),(0.70,0.04),(0.84,0.28),(0.84,0.96)]],
"V":[[(0.10,0.96),(0.50,0.04),(0.90,0.96)]],
"W":[[(0.06,0.96),(0.24,0.04),(0.50,0.62),(0.76,0.04),(0.94,0.96)]],
"X":[[(0.14,0.96),(0.86,0.04)],[(0.86,0.96),(0.14,0.04)]],
"Y":[[(0.12,0.96),(0.50,0.52),(0.88,0.96)],[(0.50,0.52),(0.50,0.04)]],
"Z":[[(0.14,0.96),(0.86,0.96),(0.14,0.04),(0.86,0.04)]],
"'":[[(0.42,0.78),(0.58,0.96),(0.46,0.70)]],
}
def _segdist(px,py,ax,ay,bx,by):
    dx,dy=bx-ax,by-ay
    t=max(0,min(1,((px-ax)*dx+(py-ay)*dy)/(dx*dx+dy*dy+1e-9)))
    return math.hypot(px-(ax+t*dx),py-(ay+t*dy))
def _glyph(ch,gx,gy):
    if ch not in GLYPHS or not (0<=gx<=1 and 0<=gy<=1):return False
    best=9
    for stroke in GLYPHS[ch]:
        for a,b in zip(stroke,stroke[1:]):
            best=min(best,_segdist(gx,gy,*a,*b))
    return best<0.085
def textures(key,s):
    rng=random.Random(key)
    label=s["label"]
    fascia_h=0.58
    advances=[0.42 if ch==" " else 1.0 for ch in label]
    usable=max(1.6, s["width"]*0.62)
    unit=min(0.62, usable/max(1e-6,sum(advances)))
    letter_h=min(0.38, unit*1.2)
    text_w=unit*sum(advances)
    text_x0=(s["width"]-text_w)*0.5
    text_y0=(fascia_h-letter_h)*0.5
    def sign(x,y,w,h):
        wx=(x+0.5)/w*s["width"]
        wy=(y+0.5)/h*fascia_h
        c=s["sign"]
        if wy<0.035 or wy>fascia_h-0.035:
            c=tuple(v*0.72 for v in c)
        cursor=text_x0
        for ch,adv in zip(label,advances):
            cell=unit*adv
            if cursor<=wx<=cursor+cell and ch!=" ":
                gx=(wx-cursor)/cell
                gy=(wy-text_y0)/letter_h
                if _glyph(ch,gx,gy):
                    c=s["ink"]
            cursor+=cell
        return weather(c,x,y,rng,.35)
    def frame(x,y,w,h):
        c=s["frame"]
        if y<8:c=tuple(v*.72 for v in c)
        return weather(c,x,y,rng,.45)
    def window(x,y,w,h):
        u=x/w; v=y/h
        kind=s["display"]
        walls={"resale":(.30,.24,.20),"bar":(.14,.11,.10),"bistro":(.34,.22,.16),"cafe":(.40,.30,.22),"boutique":(.52,.47,.41)}
        wall=walls.get(kind,(.28,.22,.18))
        c=wall
        if v<.08:c=tuple(a*.62 for a in wall)
        elif v>.90:c=tuple(a*.48 for a in wall)
        shelves=(.30,.50,.70)
        goods={"resale":[(.42,.30,.22),(.24,.28,.32),(.55,.48,.36),(.33,.22,.20)],
               "bar":[(.16,.28,.18),(.45,.12,.10),(.62,.48,.22),(.20,.16,.14)],
               "bistro":[(.62,.58,.48),(.28,.16,.12),(.46,.22,.16)],
               "cafe":[(.55,.42,.30),(.72,.66,.52),(.30,.18,.12)],
               "boutique":[(.22,.24,.28),(.48,.32,.30),(.62,.56,.48),(.18,.18,.20)]}[kind]
        col=int(u*11)
        local=(u*11)%1
        if .10<local<.90:
            for si,shelf in enumerate(shelves):
                if abs(v-shelf)<.010:
                    c=tuple(min(1,a*1.25+.06) for a in wall)
                pick=random.Random(f"{key}:{kind}:{col}:{si}")
                present=pick.random()>0.22
                height=0.04+pick.random()*0.075
                tone=goods[pick.randrange(len(goods))]
                if present and shelf-height<v<shelf-.012:
                    c=tone
        return weather(c,x,y,rng,.2)
    def canopy(x,y,w,h):
        if s.get("stripe"):
            c=(.55,.20,.16) if (x//28)%2 else (.74,.68,.54)
        else:
            c=s["sign"]
        return weather(c,x,y,rng,.4)
    return [image(key+"_sign",1024,128,sign),image(key+"_frame",128,128,frame),image(key+"_display",512,512,window),image(key+"_awning",128,64,canopy)]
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
