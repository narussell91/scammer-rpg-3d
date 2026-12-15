"""Five individually authored M05 storefront studies, not production replacements.
Blender X right, -Y toward street, Z up. All dimensions are provisional.
Run one asset per invocation. Existing artist files are protected.
"""
import argparse, json, math, random, sys
from pathlib import Path
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[3]
P=argparse.ArgumentParser()
P.add_argument("--asset",required=True,choices=["bar_valentina","scarrs","colbo","sunday_to_sunday","leisure_centre"])
P.add_argument("--revision",default="v001")
P.add_argument("--out",type=Path)
P.add_argument("--render",action="store_true")
A=P.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
assert A.revision.isalnum()
OUT=(A.out or ROOT/"art_source/blender/m05"/A.asset).resolve()
OUT.mkdir(parents=True,exist_ok=True)
BLEND=OUT/(A.asset+"_"+A.revision+".blend")
if BLEND.exists():raise FileExistsError(str(BLEND)+" already exists; choose a new revision")
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene;S.unit_settings.system="METRIC";S.unit_settings.scale_length=1
C={}
for name in ("01_MASONRY","02_FRAME","03_DOOR","04_SIGN","05_DISPLAY","06_FIXTURES","07_GLASS","08_UPPER_FACADE","09_STREET_PROPS","90_PREVIEW_ONLY","91_REVIEW_CAMERA"):
    C[name]=bpy.data.collections.new(name);S.collection.children.link(C[name])
def move(o,c):
    for old in list(o.users_collection):old.objects.unlink(o)
    C[c].objects.link(o);return o
def material(name,color,pattern=None,seed=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    nodes=m.node_tree.nodes;p=nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=(*color,1);p.inputs["Roughness"].default_value=.92
    if pattern:
        n=256;img=bpy.data.images.new(name+"_diffuse",width=n,height=n,alpha=False);pixels=[]
        rng=random.Random(seed)
        for y in range(n):
            for x in range(n):
                d=.028*rng.uniform(-1,1)+.035*math.sin(x*.037+y*.027)*math.cos(y*.063)
                d-=.045*(1-y/255)**3
                if pattern=="brick":
                    row=y//16;u=(x+(row%2)*32)%64
                    if y%16<2 or u<2:rgb=(.42,.40,.36)
                    else:
                        j=random.Random(seed+row*997+(x+(row%2)*32)//64).uniform(-.04,.04);rgb=tuple(v+d+j for v in color)
                elif pattern=="wood":
                    d+=.026*math.sin(x*.39)+.017*math.sin(x*.13+y*.008);rgb=tuple(v+d for v in color)
                elif pattern=="stripe":
                    rgb=tuple(v+d for v in (color if (x//24)%2==0 else (.73,.69,.61)))
                else:
                    if rng.random()<.009:d+=.10
                    rgb=tuple(v+d for v in color)
                pixels.extend((*[max(0,min(1,v)) for v in rgb],1))
        img.pixels.foreach_set(pixels);img.pack()
        t=nodes.new("ShaderNodeTexImage");t.image=img;t.interpolation="Closest";m.node_tree.links.new(t.outputs["Color"],p.inputs["Base Color"])
    return m
M={}
def add(k,c,pattern=None,seed=0):M[k]=material(k,c,pattern,seed)
for k,c,p in [
 ("red_brick",(.47,.25,.19),"brick"),("white_brick",(.64,.63,.57),"brick"),("stone",(.51,.49,.44),"wear"),
 ("concrete",(.46,.45,.41),"wear"),("black",(.075,.078,.075),"wear"),("dark",(.044,.043,.039),None),
 ("brass",(.46,.38,.19),"wear"),("aluminum",(.43,.44,.42),"wear"),("brown",(.24,.15,.12),"wood"),
 ("wood",(.38,.26,.15),"wood"),("cream",(.71,.67,.57),"wear"),("wall",(.46,.40,.30),"wear"),
 ("red",(.61,.16,.12),None),("blue",(.20,.55,.82),None),("white",(.83,.80,.72),None),
 ("stripe",(.52,.20,.17),"stripe"),("canvas",(.09,.10,.095),"wear"),("green",(.20,.31,.13),None),
 ("leaf_light",(.34,.41,.19),None),("terracotta",(.47,.24,.13),"wear"),("glass",(.44,.54,.56),None),
 ("pizza",(.76,.48,.19),None),("cheese",(.81,.63,.30),None),("box_red",(.57,.15,.11),None),
 ("cloth0",(.19,.22,.23),None),("cloth1",(.64,.58,.46),None),("cloth2",(.29,.36,.27),None),
 ("cloth3",(.50,.23,.18),None),("cloth4",(.68,.68,.63),None),("cloth5",(.32,.39,.48),None)]:
    add(k,c,p,len(M)+10)
def mesh(name,v,f,m,c):
    me=bpy.data.meshes.new(name);me.from_pydata(v,[],f);me.update()
    o=bpy.data.objects.new(name,me);C[c].objects.link(o);me.materials.append(M[m])
    uv=me.uv_layers.new()
    for poly in me.polygons:
        ax=max(range(3),key=lambda i:abs(poly.normal[i]));axes=[i for i in range(3) if i!=ax]
        for j in poly.loop_indices:
            q=me.vertices[me.loops[j].vertex_index].co;uv.data[j].uv=(q[axes[0]],q[axes[1]])
    return o
def box(name,p,s,m,c="02_FRAME",uv_scale=None):
    assert min(s)>0,(name,s)
    bpy.ops.mesh.primitive_cube_add(size=1,location=p);o=bpy.context.object;o.name=name;o.dimensions=s
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(M[m]);move(o,c)
    if uv_scale:
        for f in o.data.polygons:
            ax=max(range(3),key=lambda i:abs(f.normal[i]));axes=[i for i in range(3) if i!=ax]
            for j in f.loop_indices:
                q=o.data.vertices[o.data.loops[j].vertex_index].co;o.data.uv_layers.active.data[j].uv=(q[axes[0]]/uv_scale+.5,q[axes[1]]/uv_scale+.5)
    return o
def rod(name,a,b,r,m,c="06_FIXTURES",n=6):
    a,b=Vector(a),Vector(b);assert (b-a).length>.0001
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r,depth=(b-a).length,location=(a+b)/2)
    o=bpy.context.object;o.name=name;o.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler();o.data.materials.append(M[m]);return move(o,c)
def cyl(name,p,r,h,m,c="05_DISPLAY",n=10):
    return rod(name,(p[0],p[1],p[2]-h/2),(p[0],p[1],p[2]+h/2),r,m,c,n)
def ico(name,p,s,m,c="09_STREET_PROPS",level=1):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=level,radius=1,location=p);o=bpy.context.object;o.name=name;o.scale=s;o.data.materials.append(M[m]);return move(o,c)
def label(name,body,x,y,z,w,h,m="white",extrude=0):
    cu=bpy.data.curves.new(name,"FONT");cu.body=body;cu.align_x="CENTER";cu.align_y="CENTER";cu.size=1;cu.resolution_u=2;cu.extrude=extrude
    o=bpy.data.objects.new(name,cu);C["04_SIGN"].objects.link(o);o.location=(x,y,z);o.rotation_euler=(math.pi/2,0,0);cu.materials.append(M[m]);bpy.context.view_layer.update()
    sc=min(w/max(o.dimensions.x,.001),h/max(o.dimensions.z,.001));o.scale=(sc,sc,sc);return o
def neon(name,body,x,y,z,w,h,k,color):
    # Editable tube-style lettering with an emissive colored material, not actual logo.
    add(k,color)
    m=M[k];p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Emission Color"].default_value=(*color,1);p.inputs["Emission Strength"].default_value=2.0
    return label(name,body,x,y,z,w,h,k,.015)
def profile(name,xa,xb,points,m,c="04_SIGN"):
    n=len(points);v=[(x,y,z) for x in (xa,xb) for y,z in points]
    f=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    # Normalize winding independently of the authored profile direction.
    o=mesh(name,v,f,m,c)
    import bmesh
    bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data);bm.free();return o
def room(w,h,d=2.1):
    box("Interior backing",(0,d,h/2),(w,.12,h),"wall","05_DISPLAY")
    for x in (-w/2+.06,w/2-.06):box("Interior return",(x,d/2,h/2),(.12,d,h),"wall","05_DISPLAY")
    box("Interior floor",(0,d/2,.04),(w,d,.08),"wood","05_DISPLAY",1.2)
    box("Interior ceiling",(0,d/2,h-.06),(w,d,.12),"dark","05_DISPLAY")
def pier(x,w,h,m="stone"):
    box("Structural pier",(x,.06,h/2),(w,.34,h),m,"01_MASONRY",.96)
def ornament(x,h,m="black"):
    pier(x,.24,h,m)
    for z,hh in ((.38,.48),(h*.51,h*.48),(h-.34,.36)):
        box("Cast iron panel",(x,-.15,z),(.15,.05,hh),m)
        for xx in (x-.082,x+.082):box("Panel molding",(xx,-.19,z),(.025,.045,hh+.04),"aluminum")
        for zz in (z-hh/2,z+hh/2):box("Panel cap",(x,-.19,zz),(.19,.055,.035),m)
def window(a,b,z0,z1,frame="aluminum",y=-.04,sill=True,divisions=1):
    assert b>a and z1>z0
    for x in (a,b):box("Window jamb",(x,y,(z0+z1)/2),(.065,.14,z1-z0),frame)
    for z in (z0,z1):box("Window rail",((a+b)/2,y,z),(b-a,.14,.065),frame)
    for j in range(1,divisions):box("Window mullion",(a+(b-a)*j/divisions,y,(z0+z1)/2),(.045,.12,z1-z0),frame)
    box("Optional window glass",((a+b)/2,y+.028,(z0+z1)/2),(b-a-.06,.012,z1-z0-.06),"glass","07_GLASS")
    if sill:box("Window sill",((a+b)/2,y-.065,z0),(b-a+.10,.22,.07),"stone")
def door(x,w=1.0,h=2.35,y=.10,frame="aluminum",double=False):
    for xx in (x-w/2,x+w/2):box("Door jamb",(xx,y,h/2),(.065,.13,h),frame,"03_DOOR")
    for z in (.06,h):box("Door rail",(x,y,z),(w,.13,.07),frame,"03_DOOR")
    if double:box("Meeting stile",(x,y,h/2),(.065,.13,h),frame,"03_DOOR")
    else:box("Push rail",(x,y,1.04),(w,.09,.055),frame,"03_DOOR")
    box("Optional door glass",(x,y+.025,h/2),(w-.08,.012,h-.12),"glass","07_GLASS")
    for xx in ([x-.13,x+.13] if double else [x+w*.34]):
        rod("Pull handle",(xx,y-.11,1.0),(xx,y-.11,1.30),.021,"brass","03_DOOR")
        for z in (1.,1.30):rod("Handle return",(xx,y-.11,z),(xx,y-.025,z),.017,"brass","03_DOOR")
    box("Threshold",(x,.015,.035),(w+.14,.40,.07),"stone","03_DOOR")
def awning(a,b,z,depth=.65,m="canvas",scalloped=False):
    profile("Sloped canvas canopy",a,b,[(.02,z),(-depth,z-.25),(-depth,z-.30),(.02,z-.05)],m)
    box("Awning valance",((a+b)/2,-depth,z-.34),(b-a,.045,.16),m,"04_SIGN")
    if scalloped:
        count=max(1,round((b-a)/.19))
        for i in range(count):
            w=(b-a)/count;x=a+(i+.5)*w
            mesh("Scallop",[(x-w/2,-depth-.024,z-.40),(x+w/2,-depth-.024,z-.40),(x+w*.34,-depth-.024,z-.46),(x-w*.34,-depth-.024,z-.46)],[(0,1,2,3)],m,"04_SIGN")
def planter(x,y,r=.18,h=.35):
    cyl("Plant pot",(x,y,h/2),r,h,"terracotta","09_STREET_PROPS",8)
    cyl("Pot lip",(x,y,h-.025),r*1.08,.05,"terracotta","09_STREET_PROPS",8)
    for j in range(5):
        a=j*math.tau/5
        rod("Plant stem",(x,y,h),(x+.12*math.cos(a),y+.12*math.sin(a),h+.29),.012,"green","09_STREET_PROPS")
        ico("Leaf cluster",(x+.13*math.cos(a),y+.13*math.sin(a),h+.27),(.12,.10,.14),"green" if j%2 else "leaf_light")
def shirt(x,y,z,k,scale=.75,angle=0):
    outline=[(-.16,0),(-.30,-.08),(-.24,-.26),(-.14,-.22),(-.14,-.57),(.14,-.57),(.14,-.22),(.24,-.26),(.30,-.08),(.16,0),(.075,-.07),(-.075,-.07)]
    n=len(outline)
    def xf(u,d,v):return (x+u*math.cos(angle)-d*math.sin(angle),y+u*math.sin(angle)+d*math.cos(angle),z+v)
    vv=[xf(u*scale,d,v*scale) for d in (-.014,.014) for u,v in outline]
    ff=[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    o=mesh("Garment silhouette",vv,ff,k,"05_DISPLAY")
    for a,b in (((-.16,0,.02),(0,0,.11)),((0,0,.11),(.16,0,.02)),((0,0,.11),(0,0,.17))):
        rod("Hanger",xf(*a),xf(*b),.008,"wood","05_DISPLAY")
    return o
def rack(a,b,y,z=2.05):
    for x in (a,b):rod("Rack upright",(x,y,.08),(x,y,z+.16),.025,"black","05_DISPLAY")
    rod("Rack rail",(a,y,z+.16),(b,y,z+.16),.025,"aluminum","05_DISPLAY")
    for j in range(6):shirt(a+.13+(b-a-.26)*j/5,y+(j%2)*.07,z,"cloth"+str(j),.75,.20)
def stool(x,y,z=.48,c="09_STREET_PROPS"):
    box("Stool seat",(x,y,z),(.34,.34,.055),"wood",c)
    for dx in (-.12,.12):
        for dy in (-.12,.12):box("Stool leg",(x+dx,y+dy,z/2),(.045,.045,z),"wood",c)
def table(x,y,c="09_STREET_PROPS"):
    box("Cafe table top",(x,y,.72),(.52,.52,.055),"white",c)
    rod("Table stem",(x,y,.04),(x,y,.70),.028,"black",c)
    box("Table foot",(x,y,.035),(.35,.35,.07),"black",c)
def chair(x,y,c="09_STREET_PROPS"):
    for dx in (-.14,.14):
        for dy in (-.14,.14):rod("Chair leg",(x+dx,y+dy,0),(x+dx,y+dy,.44),.015,"white",c)
        rod("Chair back",(x+dx,y+.14,.42),(x+dx,y+.17,.81),.017,"white",c)
    box("Chair seat",(x,y,.44),(.32,.32,.04),"white",c)
    box("Chair backrest",(x,y+.17,.74),(.32,.04,.10),"white",c)
def upper_window(x,z,w=.95,h=1.50,arched=False):
    c="08_UPPER_FACADE"
    box("Recess dark sash",(x,-.035,z),(w,.06,h),"dark",c)
    for xx in (x-w/2,x+w/2):box("Sash jamb",(xx,-.09,z),(.075,.11,h),"brown",c)
    for zz in (z-h/2,z,z+h/2):box("Sash rail",(x,-.09,zz),(w,.11,.06),"brown",c)
    box("Upper glass backing",(x,-.065,z+.30),(w-.14,.025,h*.39),"aluminum",c)
    box("Stone sill",(x,-.14,z-h/2),(w+.21,.28,.12),"stone",c)
    if arched:
        for j in range(7):
            a=math.pi*j/7;b=math.pi*(j+1)/7;ri=w*.53;ro=ri+.15
            points=[(x+rr*math.cos(t),yy,z+h/2+rr*math.sin(t)*.42) for yy in (-.12,-.24) for rr,t in ((ri,a),(ro,a),(ro,b),(ri,b))]
            mesh("Arch voussoir",points,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],"stone",c)
        box("Keystone",(x,-.25,z+h/2+.22),(.16,.17,.26),"stone",c)
    else:box("Stone lintel",(x,-.17,z+h/2+.10),(w+.25,.24,.17),"stone",c)
def ac(x,z):
    c="08_UPPER_FACADE";box("AC housing",(x,-.27,z),(.64,.50,.42),"aluminum",c)
    box("AC dark grille",(x,-.53,z),(.51,.025,.29),"dark",c)
    for i in range(7):box("AC louver",(x,-.55,z-.115+i*.038),(.49,.02,.012),"aluminum",c)
def fire_escape(x,z0,z1,w=1.2):
    c="08_UPPER_FACADE"
    for z in (z0,z1):
        box("Landing",(x,-.55,z),(w,.92,.10),"black",c)
        for xx in (x-w/2,x+w/2):
            rod("Railing upright",(xx,-.99,z),(xx,-.99,z+.85),.018,"black",c)
            rod("Side railing",(xx,-.99,z+.85),(xx,-.10,z+.85),.019,"black",c)
        rod("Front handrail",(x-w/2,-.99,z+.85),(x+w/2,-.99,z+.85),.022,"black",c)
        for i in range(5):rod("Baluster",(x-w/2+(i+1)*w/6,-.99,z),(x-w/2+(i+1)*w/6,-.99,z+.85),.012,"black",c)
    # inclined ladder between landings; no floating steps.
    for xx in (x-.27,x+.27):rod("Ladder stringer",(xx,-.92,z0+.08),(xx,-.24,z1+.10),.025,"black",c)
    for i in range(11):
        t=(i+1)/12;yy=-.92+.68*t;zz=z0+.08+(z1-z0+.02)*t
        rod("Ladder rung",(x-.27,yy,zz),(x+.27,yy,zz),.017,"black",c)
def fixture(x,z):
    box("Lamp mount",(x,-.08,z),(.11,.06,.13),"black","06_FIXTURES")
    rod("Gooseneck arm",(x,-.09,z),(x,-.33,z+.10),.018,"black")
    profile("Angular lamp shade",x-.10,x+.10,[(-.24,z+.10),(-.42,z+.10),(-.46,z-.03),(-.20,z-.03)],"black","06_FIXTURES")
def scarrs():
    w=5.1;h=3.65;room(w,3.35,2.7)
    ornament(2.42,h,"brown");pier(-2.43,.20,h,"brass")
    box("Aged brass fascia",(0,-.10,3.42),(4.66,.30,.43),"brass","04_SIGN")
    door(-1.26,1.65,2.32,.08,"brass",True)
    window(-.28,2.25,.83,2.34,"brass",-.04,True)
    box("Brass kickplate",(.98,-.04,.42),(2.50,.25,.83),"brass")
    box("Recess under display",(.98,-.18,.23),(1.80,.04,.39),"dark")
    for a,b in ((-2.19,-.36),(-.28,2.25)):
        box("Neon transom backing",((a+b)/2,.16,2.76),(b-a,.05,.76),"dark","05_DISPLAY")
        window(a,b,2.37,3.15,"brass",-.04,False)
    neon("Blue Scarrs sign","Scarr's",-1.26,-.075,2.76,1.72,.44,"neon_blue",(.13,.45,1.0))
    neon("Red pizza sign","PIZZA",.98,-.075,2.76,2.22,.57,"neon_red",(1.0,.12,.035))
    box("Pizza counter",(.90,.86,.49),(2.05,.86,.86),"wood","05_DISPLAY")
    for x in (.06,1.72):
        for y in (.48,1.16):rod("Display case upright",(x,y,.90),(x,y,1.75),.018,"aluminum","05_DISPLAY")
    for z in (1.02,1.35,1.67):
        box("Pizza tray shelf",(.89,.81,z),(1.70,.70,.045),"aluminum","05_DISPLAY")
        for x in (.40,1.18):
            cyl("Pizza crust",(x,.80,z+.05),.26,.055,"pizza","05_DISPLAY",12)
            cyl("Cheese surface",(x,.80,z+.083),.235,.014,"cheese","05_DISPLAY",12)
            for j in range(5):
                a=j*math.tau/5;cyl("Topping",(x+.14*math.cos(a),.80+.14*math.sin(a),z+.096),.034,.012,"red","05_DISPLAY",6)
    for x,y,count in ((-.18,1.58,8),(1.89,1.47,6)):
        for j in range(count):
            box("Stacked pizza box",(x,y,.94+j*.064),(.44,.44,.058),"cream","05_DISPLAY")
            box("Box print strip",(x,y-.224,.94+j*.064),(.35,.006,.022),"box_red","05_DISPLAY")
    box("Rear oven",(1.08,2.39,1.04),(1.35,.45,1.68),"aluminum","05_DISPLAY")
    for z in (.68,1.40):box("Oven opening",(1.08,2.15,z),(1.13,.05,.42),"dark","05_DISPLAY")
    return w,h,[-1.26],["Neon font is provisional; emissive material intentionally exceptional to diffuse profile.","Pizza case glazing and all door glass hidden until artist setup."]
def colbo():
    w=4.45;h=3.65;room(w,3.40,2.6)
    pier(-2.10,.25,h,"concrete");pier(2.10,.25,h,"black")
    box("Black upper wall",(0,.02,3.42),(4.10,.27,.46),"black","01_MASONRY")
    profile("Rectangular metal awning",-1.96,1.97,[(.03,2.98),(-.63,2.98),(-.63,3.27),(.03,3.45)],"black")
    label("Editable colbo fascia","colbo",-.64,-.645,3.14,1.3,.24)
    for x in (-1.83,1.83):rod("Awning brace",(x,-.60,3.26),(x,-.01,3.63),.025,"black")
    box("Right projecting sign",(1.97,-.56,3.26),(.46,.50,.47),"black","04_SIGN")
    box("Rolled shutter cassette",(0,-.055,2.91),(3.98,.19,.15),"black")
    window(-1.94,.67,.22,2.80,"aluminum",-.035,False,2);door(1.29,1.06,2.63,.13)
    box("Low wooden window platform",(-.65,.28,.15),(2.65,.66,.30),"wood","05_DISPLAY")
    rack(-1.63,.52,1.22,2.05)
    for j in range(3):box("Folded clothing shelf",(-1.53,2.22,.80+j*.45),(.76,.30,.055),"wood","05_DISPLAY")
    box("Interior sales counter",(.82,1.90,.48),(1.02,.56,.90),"wood","05_DISPLAY")
    # Bench and stools remain independently editable outdoor dressing.
    box("White bench seat",(-.58,-.49,.45),(2.65,.40,.09),"white","09_STREET_PROPS")
    for x in (-1.70,.54):box("Bench trestle",(x,-.49,.23),(.12,.36,.45),"white","09_STREET_PROPS")
    for x in (-.77,.19):stool(x,-1.10,.44)
    stool(1.77,-.65,.64)
    fixture(-1.90,2.82)
    return w,h,[1.29],["No customers included; add as separate NPCs later.","Bench and stools are preview dressing; clearance must be checked before world placement."]
def leisure():
    w=5.25;h=3.75;room(w,3.45,2.5)
    ornament(-2.50,h,"black");pier(2.45,.28,h,"black")
    box("Right recessed portal wall",(1.92,.02,1.83),(1.06,.28,3.66),"black","01_MASONRY")
    box("Portal top",(1.92,.03,3.10),(1.08,.40,1.25),"black")
    # White scalloped overlapping shingle canopy, flat low-poly strips.
    profile("Sloped shingle canopy",-2.31,1.15,[(.04,2.91),(-.57,2.91),(-.08,3.69),(.04,3.69)],"cream")
    for row in range(6):
        z=2.94+row*.124;yy=-.575+row*.081
        for j in range(12):
            x=-2.30+(j+.5)*3.45/12
            mesh("Shingle course",[(x-.145,yy,z+.13),(x+.145,yy,z+.13),(x+.145,yy-.025,z+.025),(x+.085,yy-.03,z),(x-.085,yy-.03,z),(x-.145,yy-.025,z+.025)],[(0,1,2,3,4,5)],"white","04_SIGN")
    window(-2.27,-.01,.58,2.83,"black",-.045,True)
    box("Black display base",(-1.14,-.06,.28),(2.28,.23,.56),"black")
    door(.60,1.03,2.65,.26,"black")
    # Separate neighboring portal, not a second gameplay entrance.
    window(1.45,2.30,.06,2.42,"black",.30,False)
    box("Portal dark return",(1.88,.52,1.27),(.85,.08,2.43),"dark","05_DISPLAY")
    label("Window brand","LEISURE CENTRE",-1.14,-.078,1.39,1.96,.19)
    # Reference gold symbol is not recreated as unsupported text; leave replaceable plaque.
    box("Replaceable gold emblem plaque",(1.94,-.16,3.24),(.48,.06,.48),"brass","04_SIGN")
    box("Emblem dark inset",(1.94,-.20,3.24),(.34,.03,.34),"dark","04_SIGN")
    rack(-2.02,.08,1.36,2.03)
    for j,x in enumerate((-1.95,-1.28,-.61)):shirt(x,.57,2.64,"cloth4" if j!=1 else "cloth1",.85)
    # Angular scooter display, separate editable component.
    sx=-1.04;sy=.67
    for x in (sx-.45,sx+.45):rod("Scooter wheel",(x,sy-.08,.26),(x,sy+.08,.26),.21,"black","05_DISPLAY",12)
    box("Scooter footboard",(sx,sy,.40),(.78,.27,.12),"red","05_DISPLAY")
    ico("Scooter rear cowling",(sx-.37,sy,.57),(.34,.22,.25),"cream","05_DISPLAY",1)
    rod("Scooter steering column",(sx+.37,sy,.38),(sx+.51,sy,.94),.045,"red","05_DISPLAY")
    rod("Scooter handlebars",(sx+.51,sy-.19,.94),(sx+.51,sy+.19,.94),.025,"black","05_DISPLAY")
    box("Scooter seat",(sx-.25,sy,.79),(.48,.25,.10),"black","05_DISPLAY")
    return w,h,[.60],["Gold emblem intentionally blank for artist replacement.","Scooter is an interior display, not a drivable vehicle."]
def bar():
    w=5.65;h=6.15;room(w,3.20,2.3)
    box("Upper red brick wall",(0,.14,4.68),(w,.32,2.94),"red_brick","08_UPPER_FACADE",.96)
    for x in (-2.68,2.68):pier(x,.28,3.30,"concrete")
    box("Weathered stone sign band",(0,-.02,3.04),(w,.30,.69),"concrete","01_MASONRY",1.2)
    for x in (-1.78,-.10,1.60):upper_window(x,4.57,.99,1.47,True)
    for z,hh,dep in ((3.43,.10,.28),(5.68,.10,.20),(5.92,.13,.30),(6.06,.15,.39)):
        box("Cornice belt",(0,-.10,z),(w,dep,hh),"stone","08_UPPER_FACADE",1.2)
    for j in range(22):box("Cornice dentil",(-2.65+j*.25,-.26,5.80),(.13,.10,.11),"stone","08_UPPER_FACADE")
    ac(1.60,3.96);fire_escape(-1.78,3.66,6.10,1.34)
    label("Bar fascia","BAR\nVALENTINA",-.66,-.191,3.10,2.05,.50)
    for x in (-1.72,-.60,.55):fixture(x,3.44)
    window(-2.47,.94,.30,2.42,"brown",-.05,True,3)
    box("Dark timber kickplate",(-.765,-.03,.17),(3.42,.24,.34),"brown")
    awning(-2.50,.99,2.55,.64,"canvas",True)
    label("Awning number","85",-2.12,-.667,2.20,.32,.11)
    door(1.80,1.08,2.36,.17,"brown")
    # Barrel-profile entrance canopy; six angular cross-section segments.
    pts=[(.02,2.48),(-.72,2.48),(-.72,2.75),(-.52,3.00),(-.23,3.13),(.02,3.13)]
    profile("Entry canopy",1.16,2.44,pts,"canvas")
    label("Canopy brand","BAR\nVAL\nENT\nINA",1.80,-.732,2.73,.78,.42)
    for x,y in ((-2.17,-.55),(-1.80,-.65),(.62,-.55),(2.35,-.54)):planter(x,y,.15,.30)
    box("Interior bar counter",(-.84,1.38,.55),(3.05,.55,1.04),"wood","05_DISPLAY")
    for z in (1.54,1.96):
        box("Bottle shelf",(-.84,2.03,z),(2.8,.28,.055),"wood","05_DISPLAY")
        for i in range(9):
            x=-2.05+i*.29;cyl("Bottle",(x,1.98,z+.12),.045,.20,["green","brown","cream"][i%3],"05_DISPLAY",6)
            cyl("Bottle neck",(x,1.98,z+.245),.021,.07,"green","05_DISPLAY",6)
    return w,h,[1.80],["Upper facade and fire escape are concept modules, not full building height.","Landing at top represents continuation into upper floors; do not use as traversal geometry."]
def sunday():
    w=6.1;h=6.30;d=4.0
    # True corner study: main front and left return with independent shop windows.
    # Main front at Y=0, return along +Y. Keep the actual survey separate.
    room(w,3.18,d)
    # Remove solid left return that would obscure the corner shop glazing.
    for o in list(C["05_DISPLAY"].objects):
        if o.name.startswith("Interior return") and o.location.x<0:bpy.data.objects.remove(o,do_unlink=True)
    box("White brick upper mass",(0,d/2,4.73),(w,d,3.06),"white_brick","08_UPPER_FACADE",.96)
    for z,hh in ((3.25,.22),(6.16,.19),(5.99,.10)):box("Front stone belt",(0,-.09,z),(w+.12,.28,hh),"stone","08_UPPER_FACADE")
    for x in (-2.00,.0,1.98):upper_window(x,4.65,1.06,1.62,False)
    ac(1.98,3.97)
    # Rotate independent return components around the left front corner.
    def turn_new(fn):
        old={o.as_pointer() for o in S.objects};fn();bpy.context.view_layer.update()
        from mathutils import Matrix
        T=Matrix.Translation(Vector((-w/2,0,0)))@Matrix.Rotation(-math.pi/2,4,"Z")
        # Local +X maps to -Y with -90; use +90 to run along rear +Y.
        T=Matrix.Translation(Vector((-w/2,0,0)))@Matrix.Rotation(math.pi/2,4,"Z")
        # Local outward -Y maps to +X with +90, which faces into building.
        # Mirror local X before rotation so +X maps to +Y while front faces -X.
        T=Matrix.Translation(Vector((-w/2,0,0)))@Matrix.Rotation(-math.pi/2,4,"Z")@Matrix.Diagonal((-1,1,1,1))
        for o in S.objects:
            if o.as_pointer() not in old:o.matrix_world=T@o.matrix_world
    # Use direct local front coordinates for return, x=-depth to 0, rotate -90.
    def return_parts():
        window(-3.80,-.30,.30,2.66,"cream",-.04,True,3)
        box("Return kickplate",(-2.05,-.04,.16),(3.55,.23,.32),"brown")
        awning(-3.83,-.25,2.83,.56,"stripe",True)
        box("Return sign band",(-2.05,-.07,3.01),(3.56,.22,.28),"cream","04_SIGN")
        for x in (-3.05,-1.05):upper_window(x,4.65,.95,1.62)
        fire_escape(-3.10,3.48,6.10,1.20)
    old={o.as_pointer() for o in S.objects};return_parts();bpy.context.view_layer.update()
    from mathutils import Matrix
    T=Matrix.Translation(Vector((-w/2,0,0)))@Matrix.Rotation(-math.pi/2,4,"Z")
    for o in S.objects:
        if o.as_pointer() not in old:o.matrix_world=T@o.matrix_world
    pier(-2.89,.29,3.18,"brown");pier(2.89,.29,3.18,"brown")
    door(-1.72,1.30,2.54,.18,"cream",True)
    window(-.89,2.70,.30,2.66,"cream",-.05,True,3)
    box("Front kickplate",(.91,-.04,.16),(3.63,.23,.32),"brown")
    box("Front sign band",(.92,-.05,3.04),(3.80,.26,.30),"cream","04_SIGN")
    awning(-.95,2.81,2.86,.78,"stripe",True)
    label("Corner entry address","88 ORCHARD ST",-1.72,-.10,2.84,1.20,.13,"dark")
    for x in (-2.58,-.91):
        box("Corner trim",(x,-.12,2.84),(.20,.27,.53),"brown")
    box("Cafe counter",(-.55,2.9,.54),(2.40,.65,1.0),"wood","05_DISPLAY")
    box("Coffee machine",(-.82,2.9,1.25),(.54,.42,.42),"aluminum","05_DISPLAY")
    for x in (.65,1.90):
        table(x,1.40,"05_DISPLAY");chair(x,1.85,"05_DISPLAY")
        table(x,-.90);chair(x-.38,-.90);chair(x+.38,-.90)
    return w,h,[-1.72],["Return face is a genuine perpendicular facade, concept proportions only.","Outdoor furniture requires measured sidewalk clearance.","No claim that the actual building is two floors; this is a cropped study."]
BUILD={"bar_valentina":bar,"scarrs":scarrs,"colbo":colbo,"sunday_to_sunday":sunday,"leisure_centre":leisure}
w,h,doors,notes=BUILD[A.asset]()
# Glazing is optional by design, so all interior geometry is visible for editing.
C["07_GLASS"].hide_viewport=True;C["07_GLASS"].hide_render=True
if A.asset=="sunday_to_sunday":
    box("Front preview sidewalk",(0,-.82,-.085),(w+.60,1.64,.17),"concrete","90_PREVIEW_ONLY",1.2)
    box("Return preview sidewalk",(-w/2-.76,2.0,-.085),(1.52,4.0,.17),"concrete","90_PREVIEW_ONLY",1.2)
else:
    box("Preview sidewalk",(0,-.78,-.085),(w+.50,1.65,.17),"concrete","90_PREVIEW_ONLY",1.2)
for j in range(1,round(w/1.1)):
    x=-w/2+j*1.1;box("Preview sidewalk seam",(x,-.80,.001),(.009,1.60,.002),"dark","90_PREVIEW_ONLY")
# Camera from left for corner return, from right for other assets.
def aim(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
target=(0,.45,h*.48)
camx=-w*1.5 if A.asset=="sunday_to_sunday" else w*1.45
bpy.ops.object.camera_add(location=(camx,-max(w*1.9,8),h*1.35))
cam=move(bpy.context.object,"91_REVIEW_CAMERA");aim(cam,target);cam.data.type="ORTHO";cam.data.ortho_scale=max(w*1.55,h*1.40);S.camera=cam
for p,power,size in (((3,-6,8),1250,5),((-5,-3,5),650,5)):
    bpy.ops.object.light_add(type="AREA",location=p);o=move(bpy.context.object,"91_REVIEW_CAMERA");o.data.energy=power;o.data.shape="DISK";o.data.size=size;aim(o,target)
S.world=bpy.data.worlds.new("Neutral review");S.world.use_nodes=True
S.world.node_tree.nodes.get("Background").inputs[0].default_value=(.48,.48,.48,1)
S.world.node_tree.nodes.get("Background").inputs[1].default_value=.6
S.render.engine="BLENDER_EEVEE";S.render.resolution_x=1100;S.render.resolution_y=1100;S.render.resolution_percentage=100;S.view_settings.view_transform="Standard"
bpy.ops.object.select_all(action="DESELECT")
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=="VIEW_3D":
            sp=area.spaces.active;sp.shading.type="MATERIAL";sp.region_3d.view_distance=max(w,h)*1.75;sp.region_3d.view_location=target;sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            sp.overlay.show_extras=False
counts={}
for k,c in C.items():
    if k.startswith("9"):continue
    tri=0
    for o in c.objects:
        if o.type=="MESH":o.data.calc_loop_triangles();tri+=len(o.data.loop_triangles)
    counts[k]=tri
report={"asset":A.asset,"revision":A.revision,"source":"owner-approved generated concept, not measured photography","style":"retro_low_poly_game_asset/1.0.0","width_m":w,"height_m":h,"door_centers_x_m":doors,"mesh_triangles_excluding_text":sum(counts.values()),"triangles_by_collection":counts,"production_integration":False,"owner_visual_approval":False,"notes":notes+["Editable study; geometry counts may exceed 800–2500 target, especially upper-facade and interior modules. Optimize after visual approval.","Packed 256px placeholder diffuse textures. Optional glass disabled. No NPCs, no runtime GLB."]}
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
(OUT/(A.asset+"_"+A.revision+".json")).write_text(json.dumps(report,indent=2)+"\n")
if A.render:
    S.render.filepath=str(OUT/(A.asset+"_"+A.revision+".png"));bpy.ops.render.render(write_still=True)
print(json.dumps(report,indent=2))
