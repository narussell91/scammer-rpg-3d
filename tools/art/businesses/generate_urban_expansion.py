"""M03 expansion: 57 modular model definitions and 24 original decal textures.
Run in disposable Blender background process, from any working directory.
Reuses urban-detail primitive/export utilities; never edits world or gameplay.
"""
import sys,math,random,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import generate_urban_details as u
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[3]
u.OUT=ROOT/"assets/models/businesses/urban_expansion"
u.SRC=ROOT/"tools/art/businesses/source/urban_expansion"
u.TEX=ROOT/"assets/textures/businesses/urban_expansion"
for p in (u.OUT,u.SRC,u.TEX):p.mkdir(parents=True,exist_ok=True)
box,cyl,rod,ico,mat=u.box,u.cyl,u.rod,u.ico,u.mat
def palette():
    return {k:mat(k,c) for k,c in {
      "iron":(.10,.12,.11),"steel":(.36,.38,.36),"wood":(.31,.21,.13),
      "black":(.035,.04,.04),"cream":(.68,.63,.52),"red":(.52,.11,.08),
      "green":(.12,.23,.15),"yellow":(.75,.46,.06),"glass":(.25,.36,.40),
      "white":(.75,.73,.66),"concrete":(.40,.38,.34),"blue":(.12,.24,.40)
    }.items()}
def B(p,s,m,n="part"):return box(n,p,s,m)
def R(a,b,r,m,n="rod"):return rod(n,a,b,r,m)
def C(p,r,h,m,n="cylinder",sides=10):return cyl(n,p,r,h,m,sides)
def angled_box(a,b,w,d,m):
    a,b=Vector(a),Vector(b);o=B((a+b)/2,(w,d,(b-a).length),m)
    o.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler();return o
def infrastructure(k,p):
    i,s,w,b,c,r,g,y,v,wh,st,bl=[p[x] for x in ("iron","steel","wood","black","cream","red","green","yellow","glass","white","concrete","blue")]
    if k in ("cellar_double","cellar_single"):
        width=1.45 if k.endswith("double") else .85
        B((0,-.55,.055),(width,1.1,.11),i)
        n=2 if k.endswith("double") else 1
        for j in range(n):
            x=-width/2+(j+.5)*width/n
            B((x,-.55,.115),(width/n-.025,1.04,.035),s)
            R((x-.10,-.72,.15),(x+.10,-.72,.15),.022,i)
        for x in (-width/2,width/2):B((x,-.55,.12),(.045,1.1,.06),i)
    elif k=="water_tower":
        for x in (-.7,.7):
            for a in (-.7,.7):
                R((x,a,0),(x,a,1.45),.07,i)
                R((x,a,.1),(-x,a,1.35),.035,i)
        C((0,0,2.42),.95,1.9,w,sides=16)
        for z in (1.58,2.0,2.5,3.05,3.32):C((0,0,z),.97,.045,i,sides=16)
        bpy.ops.mesh.primitive_cone_add(vertices=16,radius1=1.02,radius2=.05,depth=.52,location=(0,0,3.64));u.apply(bpy.context.object,w)
    elif k in ("sidewalk_shed","scaffold_bay"):
        for x in (-1.25,1.25):
            for a in (0,-1.5):
                R((x,a,0),(x,a,2.85),.065,g)
        for a in (0,-1.5):
            R((-1.25,a,2.6),(1.25,a,2.6),.05,g)
            R((-1.25,a,.15),(1.25,a,2.6),.035,s)
        B((0,-.75,2.9),(2.7,1.75,.16),w)
        if k=="sidewalk_shed":B((0,-1.62,3.02),(2.7,.08,.36),g)
        else:
            for z in (1.4,2.8):R((-1.25,-1.5,z),(1.25,-1.5,z),.04,s)
    elif k in ("conduit","drainpipe","gas_meter"):
        rad={"conduit":.023,"drainpipe":.065,"gas_meter":.035}[k]
        R((0,-rad,0),(0,-rad,2.5),rad,s)
        for z in (.25,1.25,2.25):B((0,0,z),(rad*3,.055,.05),i)
        if k=="gas_meter":
            B((0,-.14,.78),(.35,.23,.30),s);B((0,-.27,.81),(.14,.025,.055),b)
            R((0,-rad,1.25),(0,-.14,1.02),rad,s)
        else:R((0,-rad,2.5),(.3,-rad,2.5),rad,s)
    elif k=="security_camera":
        B((0,-.035,.09),(.13,.07,.18),s)
        R((0,-.06,.11),(0,-.27,.11),.025,s)
        o=B((0,-.30,.11),(.13,.29,.12),c);o.rotation_euler.x=-.20
        C((0,-.45,.09),.04,.02,b) .rotation_euler.x=math.pi/2
    elif k=="window_bars":
        for x in (-.5,.5):B((x,-.04,.75),(.035,.06,1.5),i)
        for j in range(9):R((-.48+j*.12,-.09,0),(-.48+j*.12,-.09,1.5),.014,i)
        for z in (.10,.78,1.42):B((0,-.10,z),(1.05,.04,.04),i)
    elif k=="satellite_dish":
        R((0,0,0),(0,-.18,.55),.035,s)
        o=ico("dish",(0,-.23,.60),(.33,.10,.33),c,2,10)
        R((0,-.24,.60),(0,-.52,.42),.018,s)
    elif k=="vent_duct":
        B((0,0,.65),(.52,.45,1.3),s);B((0,-.23,1.25),(.52,.70,.20),s)
        for j in range(7):B((0,-.60,1.16+j*.025),(.42,.035,.012),i)
    elif k=="roof_hatch":
        B((0,0,.25),(1.05,.85,.5),i);B((0,0,.53),(1.13,.93,.08),s)
        R((-.2,-.3,.61),(.2,-.3,.61),.025,i)
    elif k in ("window_blinds","window_curtains"):
        B((0,0,.70),(1.1,.035,1.4),v)
        if k.endswith("blinds"):
            for j in range(19):B((0,-.03,.05+j*.07),(1.04,.03,.038),c)
        else:
            for j in range(10):
                x=-.51+j*.045
                for sign in (-1,1):B((sign*abs(x),-.035-(j%2)*.025,.70),(.05,.06,1.40),c)
    elif k=="flower_box":
        B((0,-.18,.13),(.84,.34,.26),w)
        for j in range(5):ico("foliage",(-.32+j*.16,-.18,.34),(.12,.13,.19),g,1,j)
    elif k=="door_hardware":
        B((0,-.02,.13),(.075,.04,.26),s)
        R((0,-.05,.15),(.10,-.085,.15),.018,y)
        C((0,-.043,.06),.024,.016,i).rotation_euler.x=math.pi/2
    elif k=="security_gate":
        B((0,-.03,1.35),(2.7,.06,2.7),i)
        for j in range(27):B((0,-.075,.05+j*.10),(2.7,.04,.055),s)
        for x in (-1.37,1.37):B((x,-.04,1.35),(.065,.12,2.7),i)
    else:raise ValueError(k)
def vehicle(k,p):
    i,s,w,b,c,r,g,y,v,wh,st,bl=[p[x] for x in ("iron","steel","wood","black","cream","red","green","yellow","glass","white","concrete","blue")]
    if k in ("bicycle","delivery_ebike","cargo_bike","scooter"):
        length=1.65 if k!="cargo_bike" else 2.15;rad=.32 if k!="scooter" else .20
        for x in (-length*.38,length*.38):
            # tire torus with low-poly cross section, axle along Y
            bpy.ops.mesh.primitive_torus_add(major_segments=16,minor_segments=6,location=(x,0,rad),major_radius=rad-.035,minor_radius=.035,rotation=(math.pi/2,0,0));u.apply(bpy.context.object,b)
            R((x,-.07,rad),(x,.07,rad),.04,s)
            for j in range(8):
                a=j*math.tau/8;R((x,0,rad),(x+(rad-.05)*math.cos(a),0,rad+(rad-.05)*math.sin(a)),.007,s,"spoke")
        A=(-length*.38,0,rad);D=(length*.38,0,rad);Q=(0,0,rad+.03);T=(-.24,0,.84);H=(.42,0,.85)
        for a,z in ((A,Q),(A,T),(Q,T),(T,H),(Q,H),(H,D)):R(a,z,.032,r)
        R(T,(-.24,0,1.02),.025,s);B((-.24,0,1.03),(.24,.15,.06),b)
        R(H,(.48,0,1.12),.025,s);R((.48,-.27,1.12),(.48,.27,1.12),.025,s)
        if k in ("delivery_ebike","cargo_bike"):B((-.54,0,.94),(.42,.40,.40),bl)
        if k=="scooter":B((0,0,.23),(.7,.22,.07),i)
        return
    L,W,H,color={
      "sedan":(4.6,1.78,1.45,bl),"hatchback":(3.9,1.72,1.52,r),
      "suv":(4.7,1.92,1.80,g),"cargo_van":(5.15,1.96,2.28,wh),
      "box_truck":(6.2,2.18,2.85,c),"taxi":(4.85,1.87,1.50,y)}[k]
    # Local front +Z after glTF export, i.e. Blender -Y.
    # Body is narrower than the track so the tires sit outside the shell.
    wheel=.33 if k!="box_truck" else .40
    body_w=W*.78
    for a in (-L*.32,L*.32):
        for x in (-W*.46,W*.46):
            R((x-.08,a,wheel),(x+.08,a,wheel),wheel,b,"tire")
            R((x-.09,a,wheel),(x+.09,a,wheel),wheel*.55,s,"hub")
    # Rocker, hood and trunk instead of one slab, so the cabin reads as a car.
    B((0,0,wheel*.72),(body_w,L*.94,wheel*.7),color,"rocker")
    if k in ("cargo_van","box_truck"):
        B((0,L*.12,(H+.55)/2),(body_w*.98,L*.62,H-.55),color,"cargo")
        B((0,-L*.30,wheel+.38),(body_w*.96,L*.32,.36),color,"hood")
        B((0,-L*.34,1.22),(body_w*.90,L*.28,.62),color,"cab")
        B((0,-L*.48,1.38),(body_w*.82,.04,.40),v,"windscreen")
    else:
        B((0,-L*.30,wheel+.34),(body_w,L*.34,.32),color,"hood")
        B((0,L*.30,wheel+.32),(body_w*.96,L*.28,.28),color,"trunk")
        # Cabin sits behind the hood. Opaque dark glass, roof in body color.
        bottom=[(-body_w*.46,-L*.16,wheel+.48),(body_w*.46,-L*.16,wheel+.48),(body_w*.46,L*.22,wheel+.48),(-body_w*.46,L*.22,wheel+.48)]
        top=[(-body_w*.38,-L*.02,H),(body_w*.38,-L*.02,H),(body_w*.38,L*.16,H),(-body_w*.38,L*.16,H)]
        mesh=bpy.data.meshes.new("cabin");mesh.from_pydata(bottom+top,[],[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)]);mesh.update()
        ob=bpy.data.objects.new("cabin",mesh);bpy.context.collection.objects.link(ob);ob.data.materials.append(v);ob.data.materials.append(color);ob.data.polygons[-1].material_index=1
        if k=="taxi":B((0,L*.06,H+.06),(.42,.22,.10),c)
    for a in (-L/2,L/2):
        B((0,a,wheel*.55),(body_w*.92,.10,.14),i)
        for x in (-body_w*.28,body_w*.28):B((x,a,wheel+.22),(.22,.04,.12),wh if a<0 else r)
def commercial(k,p):
    i,s,w,b,c,r,g,y,v,wh,st,bl=[p[x] for x in ("iron","steel","wood","black","cream","red","green","yellow","glass","white","concrete","blue")]
    if k in ("bistro_table","folding_table"):
        if k=="bistro_table":
            C((0,0,.73),.34,.06,w);C((0,0,.36),.035,.72,i);C((0,0,.035),.22,.07,i)
        else:
            B((0,0,.74),(1.25,.60,.05),w)
            for x in (-.48,.48):
                for a in (-.22,.22):R((x,a,0),(x*.85,a,.71),.025,i)
    elif k in ("bistro_chair","folding_chair"):
        for x in (-.18,.18):
            for a in (-.18,.18):R((x,a,0),(x,a,.44),.022,i)
            R((x,.18,.42),(x,.22,.87),.025,i)
        B((0,0,.45),(.40,.38,.05),w);B((0,.22,.78),(.40,.045,.15),w)
    elif k=="sandwich_board":
        for a in (-.20,.20):
            ob=B((0,a,.46),(.54,.045,.88),b);ob.rotation_euler.x=(-.18 if a<0 else .18)
            for x in (-.28,.28):R((x,a*1.5,0),(x,a*.6,.93),.025,w)
        for j in range(5):B((0,-.24,.25+j*.11),(.30-j*.02,.01,.012),c)
    elif k in ("produce_stand","merchandise_rack"):
        for x in (-.42,.42):
            for a in (-.22,.22):R((x,a,0),(x,a,1.35),.025,i)
        if k=="merchandise_rack":
            R((-.42,0,1.35),(.42,0,1.35),.025,s)
            # Empty rack; no clothing assets in this milestone.
        else:
            for z in (.35,.72,1.08):
                B((0,0,z),(.90,.48,.075),w)
                for j in range(5):ico("produce",(-.34+j*.17,0,z+.10),(.08,.09,.08),[g,r,y][j%3],1,j)
    elif k in ("neon_open","menu_case"):
        B((0,-.025,.30),(.50,.05,.60),i)
        if k=="neon_open":
            tex=u.label_image("open_sign","OPEN",(.06,.045,.04),(.91,.22,.12))
            B((0,-.06,.30),(.45,.02,.22),mat("open letters",(.8,.2,.1),tex))
        else:
            B((0,-.06,.30),(.43,.02,.51),c)
            for j in range(10):B((0,-.075,.10+j*.041),(.29,.008,.008),b)
    elif k=="delivery_boxes":
        for j,(x,z) in enumerate(((-.20,.15),(.20,.19),(.15,.48))):
            B((x,0,z),(.36,.36,.30 if j!=1 else .38),w);B((x,0,z+(.15 if j!=1 else .19)),(.05,.37,.008),c)
    elif k=="hand_truck":
        for x in (-.15,.15):
            R((x,0,.13),(x,.15,1.10),.025,r)
            R((x-.055,0,.12),(x+.055,0,.12),.12,b)
        B((0,-.15,.055),(.35,.34,.06),s);R((-.15,.15,1.10),(.15,.15,1.10),.025,r)
    elif k=="beer_keg":
        C((0,0,.30),.19,.60,s,sides=12)
        for z in (.04,.18,.43,.57):C((0,0,z),.20,.045,i,sides=12)
    elif k=="umbrella":
        C((0,0,1.20),.028,2.4,i);C((0,0,.055),.22,.11,st)
        bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=1.05,radius2=.04,depth=.36,location=(0,0,2.37));u.apply(bpy.context.object,r)
    elif k=="planter_rect":
        B((0,0,.24),(.85,.36,.48),w)
        for j in range(5):ico("plant",(-.32+j*.16,0,.66),(.13,.14,.25),g,1,j)
    elif k=="outdoor_dining_rail":
        for x in (-.58,.58):B((x,0,.50),(.07,.07,1),i)
        for z in (.15,.92):B((0,0,z),(1.2,.06,.06),i)
        for j in range(8):B((-.49+j*.14,0,.53),(.045,.045,.75),i)
    else:raise ValueError(k)
def municipal(k,p):
    i,s,w,b,c,r,g,y,v,wh,st,bl=[p[x] for x in ("iron","steel","wood","black","cream","red","green","yellow","glass","white","concrete","blue")]
    if k=="pedestrian_signal":
        C((0,0,1.7),.055,3.4,s)
        B((0,-.13,2.90),(.32,.25,.38),y)
        B((0,-.27,2.90),(.26,.035,.30),b)
        # abstract hand indication, not a working signal
        for j in range(4):B((-.075+j*.05,-.30,2.96),(.028,.01,.13),r)
        B((0,-.30,2.86),(.17,.01,.10),r)
    elif k in ("one_way_sign","parking_sign","parking_meter"):
        C((0,0,1.45 if k!="parking_meter" else .65),.035,2.9 if k!="parking_meter" else 1.3,s)
        if k=="parking_meter":
            B((0,0,1.35),(.18,.16,.34),s);B((0,-.09,1.40),(.13,.02,.10),b)
        else:
            label="ONE WAY" if k=="one_way_sign" else "NO PARKING"
            tex=u.label_image(k,label,(.82,.82,.76),(.08,.08,.07))
            mm=mat(k,(.8,.8,.8),tex)
            ob=B((0,-.04,2.66),(.66,.035,.23),mm)
            for f in ob.data.polygons:
                for j in f.loop_indices:
                    q=ob.data.vertices[ob.data.loops[j].vertex_index].co
                    ob.data.uv_layers.active.data[j].uv=(q.x/.66+.5,q.z/.23+.5)
    elif k in ("crosswalk_stripe","lane_marking"):
        B((0,0,.002),(.45,2.8,.004) if k=="crosswalk_stripe" else (.10,2,.004),wh)
    elif k=="tree_guard":
        for x in (-.48,.48):
            for a in (-.48,.48):R((x,a,0),(x,a,.72),.025,i)
        for z in (.12,.67):
            for x in (-.48,.48):R((x,-.48,z),(x,.48,z),.018,i)
            for a in (-.48,.48):R((-.48,a,z),(.48,a,z),.018,i)
    elif k=="vent_grate":
        B((0,0,.018),(.8,.55,.036),i)
        for j in range(12):B((-.35+j*.064,0,.04),(.023,.50,.018),s)
    elif k=="construction_cone":
        B((0,0,.025),(.32,.32,.05),b)
        bpy.ops.mesh.primitive_cone_add(vertices=12,radius1=.14,radius2=.025,depth=.48,location=(0,0,.29));u.apply(bpy.context.object,y)
        C((0,0,.29),.085,.055,wh)
    elif k in ("police_barricade","construction_fence"):
        for x in (-.85,.85):
            R((x,0,0),(x,0,1.15),.035,s);R((x,-.26,.035),(x,.26,.035),.035,s)
        for z in (.18,1.08):R((-.85,0,z),(.85,0,z),.035,s)
        for j in range(11):R((-.75+j*.15,0,.18),(-.75+j*.15,0,1.08),.014,s)
        if k=="construction_fence":
            for j in range(10):R((-.75+j*.15,0,.18),(-.60+j*.15,0,1.08),.009,s)
    elif k=="newspaper_box":
        B((0,0,.47),(.44,.44,.94),bl);B((0,-.23,.67),(.34,.025,.27),v)
        B((0,-.25,.45),(.12,.03,.03),s)
    elif k=="junction_box":
        B((0,0,.37),(.32,.20,.74),s)
        B((0,-.11,.38),(.28,.025,.66),i);B((.10,-.13,.38),(.04,.025,.09),s)
    elif k=="public_seat":
        B((0,0,.22),(1.15,.45,.44),st)
        for j in range(4):B((0,-.17+j*.11,.47),(1.2,.09,.055),w)
    else:raise ValueError(k)
def decals():
    # Original transparent marks; RGB/alpha are deterministic. No copied graffiti.
    for kind in ("crack","oil_stain","gum","torn_poster","curb_grime","road_patch"):
        for idx in range(4):
            rng=random.Random(kind+str(idx));points=[(rng.uniform(.15,.85),rng.uniform(.15,.85)) for _ in range(9)]
            def pixel(x,y,W,H):
                a=x/W;b=y/H;d=min(math.hypot(a-q,b-r) for q,r in points)
                edge=min(a,b,1-a,1-b)
                if kind=="crack":
                    line=abs(b-(.5+.12*math.sin(a*13+idx)+.07*math.sin(a*37)))
                    return (.12,.105,.09,.85 if .06<a<.94 and line<.009 else 0)
                if kind=="gum":return (.24,.23,.21,.80 if d<.025 else 0)
                if kind=="torn_poster":
                    inside=.13<a<.87 and .12<b<.90 and b<.90-.13*math.sin(a*22+idx)
                    color=(.61,.56,.45) if int(a*7+b*9+idx)%3 else (.25,.21,.18)
                    return (*color,.93 if inside else 0)
                if kind=="road_patch":return (.19,.18,.17,.85 if .10<a<.90 and .10<b<.90 else 0)
                strength=max(0,1-d/(.19 if kind=="oil_stain" else .27))*min(1,edge*12)
                return (.13,.115,.095,strength*.72)
            u.bitmap(kind+"_%02d"%idx,128,128,pixel,True)
GROUPS=[
 ("building",infrastructure,"wall_baseline",["cellar_double","cellar_single","water_tower","sidewalk_shed","scaffold_bay","conduit","drainpipe","gas_meter","security_camera","window_bars","satellite_dish","vent_duct","roof_hatch","window_blinds","window_curtains","flower_box","door_hardware","security_gate"]),
 ("vehicle",vehicle,"ground",["sedan","hatchback","suv","cargo_van","box_truck","taxi","bicycle","delivery_ebike","cargo_bike","scooter"]),
 ("commercial",commercial,"ground",["bistro_table","folding_table","bistro_chair","folding_chair","sandwich_board","produce_stand","merchandise_rack","neon_open","menu_case","delivery_boxes","hand_truck","beer_keg","umbrella","planter_rect","outdoor_dining_rail"]),
 ("municipal",municipal,"ground",["pedestrian_signal","one_way_sign","parking_sign","parking_meter","crosswalk_stripe","lane_marking","tree_guard","vent_grate","construction_cone","police_barricade","construction_fence","newspaper_box","junction_box","public_seat"])]
if __name__=="__main__":
    for group,fn,anchor,keys in GROUPS:
        for k in keys:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            fn(k,palette())
            actual_anchor=anchor
            if k in ("water_tower","roof_hatch","sidewalk_shed","scaffold_bay","cellar_double","cellar_single"):actual_anchor="ground"
            if k in ("neon_open","menu_case"):actual_anchor="wall_baseline"
            # Integration owner decides exact proxy size and activation.
            policy="proxy_review" if group=="vehicle" or k in ("sidewalk_shed","scaffold_bay","construction_fence","police_barricade") else "none"
            u.finish(k,group,actual_anchor,policy,3000 if group=="vehicle" else 1800)
    bpy.ops.wm.read_factory_settings(use_empty=True);decals()
    (u.OUT/"EXPANSION_MANIFEST.json").write_text(json.dumps({"schema_version":"1.0","assets":u.ROWS,"decals":{"directory":"res://assets/textures/businesses/urban_expansion/","count":24,"placement":"bake or alpha scissor, no collision"}},indent=2)+"\n")
