"""Three new individually authored M05 location studies, not production replacements.
Blender X right, -Y toward street, Z up. All dimensions are provisional.
Run one asset per invocation. Existing artist files are protected.
"""
import argparse, json, math, random, sys
from pathlib import Path
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[3]
P=argparse.ArgumentParser()
P.add_argument("--asset",required=True,choices=["corner_cafe_blue","narrow_bar","corner_restaurant_red"])
P.add_argument("--revision",default="v001")
P.add_argument("--out",type=Path)
P.add_argument("--render",action="store_true")
P.add_argument("--cpu-render",action="store_true", help="Use CPU Cycles for headless machines without working EGL.")
P.add_argument("--export-study",action="store_true", help="Export provisional separate GLBs, never a production placement.")
A=P.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
assert A.revision.isalnum()
OUT=(A.out or ROOT/"art_source/blender/m05"/A.asset).resolve()
OUT.mkdir(parents=True,exist_ok=True)
BLEND=OUT/(A.asset+"_"+A.revision+".blend")
if any(OUT.glob(A.asset+"_"+A.revision+".*")) or any(OUT.glob(A.asset+"_"+A.revision+"_*")):raise FileExistsError("Revision already exists; choose a new revision")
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

# New concepts intentionally use original fictional lettering until sign approval.
add("slate_blue",(.18,.27,.31),"wear",71)
add("navy_canvas",(.075,.11,.23),"wear",72)
add("wine_canvas",(.30,.055,.085),"wear",73)
add("red_iron",(.43,.085,.075),"wear",74)
add("dark_curtain",(.28,.25,.16),"wear",75)
add("linen",(.62,.56,.41),"wear",76)

def transform_new(fn, center, angle):
    from mathutils import Matrix
    old={o.as_pointer() for o in S.objects}
    fn()
    bpy.context.view_layer.update()
    T=Matrix.Translation(Vector(center))@Matrix.Rotation(angle,4,"Z")
    for o in S.objects:
        if o.as_pointer() not in old:o.matrix_world=T@o.matrix_world

def curtain(a,b,z0,z1,y=.11,m="linen"):
    # Shallow angular folds and a scalloped top, with physical thickness unnecessary.
    n=max(4,round((b-a)/.13));v=[];f=[]
    for i in range(n+1):
        x=a+(b-a)*i/n
        yy=y+(.045 if i%2 else -.025)
        v.extend([(x,yy,z0+.035*(i%3)),(x,yy,z1-.07*math.sin(math.pi*i/2)**2)])
        if i:f.append((2*i-2,2*i,2*i+1,2*i-1))
    mesh("Gathered cafe curtain",v,f,m,"05_DISPLAY")
    rod("Curtain rod",(a,y-.06,z1),(b,y-.06,z1),.014,"brass","05_DISPLAY")

def narrow_bar():
    w=6.8;h=3.55
    room(w,3.33,2.5)
    for x in (-w/2+.12,-2.05,2.06,w/2-.12):
        pier(x,.20,h,"stone" if abs(x)>3 else "black")
    box("Worn fascia backing",(0,.03,3.27),(w,.28,.56),"black","01_MASONRY")
    box("Shutter housing",(0,-.22,3.36),(4.05,.47,.33),"black","04_SIGN")
    for x in (-2.72,2.74):
        # Adjacent tenant door study, never a second shop entrance.
        box("Adjacent dark door",(x,.11,1.31),(1.13,.15,2.62),"dark","03_DOOR")
        for z in (.25,2.36):box("Door raised molding",(x,-.02,z),(1.02,.12,.065),"black")
        box("Weathered poster panel",(x,-.025,1.10),(.46,.025,.55),"stone")
    for a,b in ((-1.94,-.58),(.58,1.94)):
        window(a,b,.51,2.81,"black",-.03,False)
        box("Dark base panel",((a+b)/2,-.02,.27),(b-a,.20,.54),"black")
        curtain(a+.08,b-.08,.59,1.40)
    # Recessed open central door: dark shallow backing rather than a hole into world.
    door(0,1.05,2.72,.25,"black")
    box("Recessed dark vestibule",(0,1.20,1.34),(1.02,.10,2.68),"dark","05_DISPLAY")
    curtain(-.48,-.18,.12,2.62,.47,"dark_curtain")
    curtain(.18,.48,.12,2.62,.47,"dark_curtain")
    label("Provisional gold window lettering","LOW KEY",-1.26,-.067,2.16,1.02,.24,"brass")
    label("Window hours placeholder","OPEN",1.27,-.067,1.91,.53,.16,"cream")
    box("Bar counter",(1.25,1.65,.56),(1.30,.65,1.12),"wood","05_DISPLAY")
    for x in (-1.45,-.82,.95,1.5):
        cyl("Warm globe",(x,.63,2.44),.10,.08,"cream","05_DISPLAY",8)
    return w,h,2.5,[0.0],False

def umbrella(x,y,r,m):
    c="09_STREET_PROPS";z=2.28
    rod("Umbrella pole",(x,y,0),(x,y,z+.38),.025,"black",c)
    n=8
    v=[(x,y,z+.34)]+[(x+r*math.cos(i*math.tau/n),y+r*math.sin(i*math.tau/n),z) for i in range(n)]
    # Thin solidified fabric roof; valance is separate.
    faces=[(0,i+1,(i+1)%n+1) for i in range(n)]
    o=mesh("Faceted umbrella canopy",v,faces,m,c)
    mod=o.modifiers.new("Fabric thickness","SOLIDIFY");mod.thickness=.012
    for i in range(n):
        a=i*math.tau/n;b=(i+1)*math.tau/n
        u=(x+r*math.cos(a),y+r*math.sin(a));vv=(x+r*math.cos(b),y+r*math.sin(b))
        mesh("Canopy valance",[(u[0],u[1],z),(vv[0],vv[1],z),(vv[0],vv[1],z-.13),(u[0],u[1],z-.13)],[(0,1,2,3)],m,c)

def seating(x,y,shade=None,red=False):
    before={o.as_pointer() for o in S.objects}
    c="09_STREET_PROPS"
    cyl("Cafe round table",(x,y,.73),.33,.055,"red_iron" if red else "wood",c,10)
    rod("Table stem",(x,y,.06),(x,y,.70),.035,"black",c)
    for dx in (-1,1):
        rod("Table foot",(x-.18,y+dx*.18,.06),(x+.18,y-dx*.18,.06),.018,"black",c)
    for xx,yy,ang in ((x-.57,y,-math.pi/2),(x+.57,y,math.pi/2),(x,y+.58,0)):
        old={ob.as_pointer() for ob in S.objects}
        transform_new(lambda:chair(0,0,c),(xx,yy,0),ang)
        if red:
            for ob in S.objects:
                if ob.as_pointer() not in old and ob.type=="MESH":
                    ob.data.materials.clear();ob.data.materials.append(M["red_iron"])
    if shade:umbrella(x,y,1.0,shade)
    for o in S.objects:
        if o.as_pointer() not in before:o["m05_prop_group"]=f"seating_{x:.2f}_{y:.2f}"

def square_planter(x,y):
    before={o.as_pointer() for o in S.objects}
    c="09_STREET_PROPS"
    box("Rectangular planter",(x,y,.25),(.68,.55,.50),"black",c)
    box("Recess soil",(x,y,.51),(.56,.45,.025),"brown",c)
    for j in range(8):
        a=j*math.tau/8
        ico("Angular foliage",(x+.17*math.cos(a),y+.13*math.sin(a),.70),(.23,.18,.32),"green" if j%2 else "leaf_light",c)
    for o in S.objects:
        if o.as_pointer() not in before:o["m05_prop_group"]=f"planter_{x:.2f}_{y:.2f}"

def corner(blue):
    w,d=(8.4,6.6) if blue else (9.2,7.4)
    g=3.55;floors=1 if blue else 3;step=2.85;h=g+floors*step+.38
    frame="slate_blue" if blue else "wine_canvas"
    # Ground-floor shell excludes the two street faces; separate upper module
    # closes all faces. Dimensions are conceptual, not surveyed.
    box("Interior party wall",(w/2-.10,d/2,g/2),(.20,d,g),"wall","05_DISPLAY")
    box("Interior rear wall",(0,d-.12,g/2),(w,.24,g),"wall","05_DISPLAY")
    box("Shop floor",(0,d/2,.04),(w,d,.08),"wood","05_DISPLAY",1.6)
    box("Shop ceiling",(0,d/2,g-.10),(w,d,.2),"dark","05_DISPLAY")
    def lower(length,entry):
        for x in (-length/2+.13,length/2-.13):pier(x,.26,g,frame)
        box("Continuous fascia",(0,-.06,g-.31),(length,.30,.62),frame,"01_MASONRY")
        count=4
        bw=(length-.54)/count
        for i in range(count):
            a=-length/2+.27+i*bw;b=a+bw;x=(a+b)/2
            if i==entry:
                door(x,min(1.25,bw-.14),2.55,.13,frame,True)
                for xx in (a+.09,b-.09):pier(xx,.17,2.61,frame)
                # Dark vestibule inside the shallow shop.
                box("Entry backdrop",(x,1.60,1.32),(min(1.25,bw-.14),.10,2.62),"dark","05_DISPLAY")
            else:
                window(a+.08,b-.08,.36,2.58,frame,-.05,False,2)
                box("Kickplate",(x,.01,.18),(bw-.15,.24,.36),frame)
            window(a+.08,b-.08,2.63,2.98,frame,-.05,False,2)
        if not blue:awning(-length/2+.22,length/2-.22,3.08,.91,"wine_canvas",True)
    lower(w,1)
    transform_new(lambda:lower(d,2),(-w/2,d/2,0),-math.pi/2)
    box("Corner fascia closure",(-w/2-.065,-.065,g-.31),(.26,.26,.61),frame,"01_MASONRY")
    box("Corner column",(-w/2+.03,.03,1.50),(.25,.25,3.0),frame,"01_MASONRY")
    if blue:label("Editable fascia plaque","CORNER CAFE",0,-.225,g-.31,2.3,.24,"cream")
    else:label("Editable fascia plaque","RED TABLE",0,-.98,2.69,2.1,.13,"cream")
    box("Main counter",(w*.19,d*.60,.53),(w*.44,.77,1.06),"wood","05_DISPLAY")
    box("Counter top",(w*.19,d*.60,1.08),(w*.46,.88,.10),"cream","05_DISPLAY")
    for z in (1.23,1.75,2.22):
        box("Rear shelf",(-w*.13,d-.44,z),(w*.59,.46,.065),"wood","05_DISPLAY")
        for j in range(7):
            x=-w*.38+j*w*.085
            box("Shelf package",(x,d-.47,z+.13),(.17,.20,.22),["cream","brown","dark"][j%3],"05_DISPLAY")
    for x in (0,w*.25):
        table(x,1.8,"05_DISPLAY");chair(x,2.3,"05_DISPLAY")
    c="08_UPPER_FACADE"
    box("Closed brick upper volume",(0,d/2,g+floors*step/2),(w,d,floors*step),"red_brick",c,1.0)
    box("Closed roof slab",(0,d/2,g+floors*step+.035),(w,d,.07),"dark",c,1.2)
    def uppers(length,n,escape):
        for j in range(floors):
            z=g+step*(j+.48)
            for i in range(n):
                x=-length/2+(i+.5)*length/n
                upper_window(x,z,.83,1.50,blue)
                if (i+j)%3==1:ac(x,z-.64)
        for z,hh in ((g+.07,.12),(g+floors*step-.12,.14),(h-.13,.18)):
            box("Continuous masonry belt",(0,-.10,z),(length,.24,hh),"stone" if blue else "red_brick",c,1.0)
        box("Parapet",(0,.035,h-.19),(length,.20,.38),"red_brick",c,1.0)
        if blue:
            for j in range(round(length/.34)):
                box("Cornice dentil",(-length/2+.16+j*.34,-.18,h-.57),(.13,.14,.12),"stone",c)
        if escape:
            # Landings and ladders stop well above the walking area.
            ex=length*.22;fw=1.16;depth=.86
            for j in range(floors+1):
                z=g+.10+j*step
                box("Shared fire escape landing",(ex,-.48,z),(fw,depth,.075),"black",c)
                for xx in (ex-fw/2,ex+fw/2):
                    rod("Landing upright",(xx,-.91,z),(xx,-.91,z+.81),.016,"black",c,4)
                    rod("Side rail",(xx,-.91,z+.81),(xx,-.06,z+.81),.018,"black",c,4)
                rod("Front rail",(ex-fw/2,-.91,z+.81),(ex+fw/2,-.91,z+.81),.019,"black",c,4)
                for i in range(4):
                    xx=ex-fw/2+(i+1)*fw/5
                    rod("Baluster",(xx,-.91,z),(xx,-.91,z+.81),.012,"black",c,4)
            for j in range(floors):
                z=g+.10+j*step
                for xx in (ex-.24,ex+.24):
                    rod("Ladder side",(xx,-.84,z+.06),(xx,-.21,z+step+.06),.021,"black",c,4)
                for i in range(10):
                    t=(i+1)/11;yy=-.84+.63*t;zz=z+.06+step*t
                    rod("Ladder rung",(ex-.24,yy,zz),(ex+.24,yy,zz),.015,"black",c,4)
    uppers(w,4,not blue)
    transform_new(lambda:uppers(d,3,True),(-w/2,d/2,0),-math.pi/2)
    for z,hh in ((g+.07,.12),(g+floors*step-.12,.14),(h-.13,.18)):
        box("Outer cornice corner cap",(-w/2-.10,-.10,z),(.24,.24,hh),"stone" if blue else "red_brick",c,1.0)
    # Rear and party-wall parapets keep the isolated upper study sealed.
    box("Back parapet",(0,d-.10,h-.19),(w,.20,.38),"red_brick",c,1.0)
    box("Party-wall parapet",(w/2-.10,d/2,h-.19),(.20,d,.38),"red_brick",c,1.0)
    # Furniture deliberately separated so world team can move it.
    for x in (-w*.35,w*.31):
        seating(x,-1.8,"navy_canvas" if blue else None,not blue)
    for y in (1.3,4.5):
        seating(-w/2-1.72,y,"navy_canvas" if blue else None,not blue)
    for x,y in ((-w/2-.55,-2.55),(w/2-.36,-2.55),(-w/2-2.55,d-.45)):
        square_planter(x,y)
    return w,h,d,[-w/2+.27+1.5*(w-.54)/4],True

BUILD={"corner_cafe_blue":lambda:corner(True),"narrow_bar":narrow_bar,"corner_restaurant_red":lambda:corner(False)}
w,h,d,doors,is_corner=BUILD[A.asset]()
C["07_GLASS"].hide_viewport=True;C["07_GLASS"].hide_render=True
# No characters, no pavement in exported groups.
box("Front preview sidewalk",(0,-1.55,-.09),(w+(.5 if not is_corner else 6.4),3.1,.18),"concrete","90_PREVIEW_ONLY",1.2)
if is_corner:
    box("Return preview sidewalk",(-w/2-1.55,d/2,-.09),(3.1,d,.18),"concrete","90_PREVIEW_ONLY",1.2)
for j in range(1,round(w/1.1)):
    box("Preview paving seam",(-w/2+j*1.1,-1.55,.002),(.012,3.1,.003),"dark","90_PREVIEW_ONLY")
def aim(o,t):o.rotation_euler=(Vector(t)-o.location).to_track_quat("-Z","Y").to_euler()
target=((-1.1 if is_corner else 0),d*.18-.35,h*.43)
bpy.ops.object.camera_add(location=(-w*1.65,-max(w*2.2,9),h*.90+3.0))
cam=move(bpy.context.object,"91_REVIEW_CAMERA");aim(cam,target);cam.data.type="ORTHO";cam.data.ortho_scale=max(w*(2.07 if is_corner else 1.35),h*1.72);S.camera=cam
for pos,power,size in (((3,-7,12),2200,7),((-7,-5,8),1250,6)):
    bpy.ops.object.light_add(type="AREA",location=pos);o=move(bpy.context.object,"91_REVIEW_CAMERA");o.data.energy=power;o.data.shape="DISK";o.data.size=size;aim(o,target)
S.world=bpy.data.worlds.new("Neutral review");S.world.use_nodes=True
S.world.node_tree.nodes.get("Background").inputs[0].default_value=(.48,.48,.48,1)
S.world.node_tree.nodes.get("Background").inputs[1].default_value=.75
try:S.render.engine="BLENDER_EEVEE"
except TypeError:S.render.engine="BLENDER_EEVEE_NEXT"
S.render.resolution_x=1000;S.render.resolution_y=1000;S.render.resolution_percentage=100;S.view_settings.view_transform="Standard"
bpy.ops.object.select_all(action="DESELECT")
def evaluated_stats(objects):
    dg=bpy.context.evaluated_depsgraph_get();tri=0;bounds=[]
    for o in objects:
        if o.type not in ("MESH","FONT"):continue
        ev=o.evaluated_get(dg);me=ev.to_mesh()
        if me is None:continue
        me.calc_loop_triangles();tri+=len(me.loop_triangles)
        bounds.extend([tuple(ev.matrix_world@Vector(v)) for v in ev.bound_box])
        ev.to_mesh_clear()
    return {"triangles":tri,"bounds_blender_m":{"min":[round(min(v[i] for v in bounds),3) for i in range(3)],"max":[round(max(v[i] for v in bounds),3) for i in range(3)]}} if bounds else {"triangles":0}
groups={"ground":("01_MASONRY","02_FRAME","03_DOOR","04_SIGN","05_DISPLAY","06_FIXTURES"),"upper":("08_UPPER_FACADE",),"props":("09_STREET_PROPS",)}
report={"return_door_centers_blender_m":[[-w/2, d/2-(-d/2+.27+2.5*(d-.54)/4),0]] if is_corner else [],"asset":A.asset,"revision":A.revision,"source":"owner concept image; not survey","study_only":True,"production_integration":False,"owner_visual_approval":False,"axis":"Blender X right, -Y street, Z up; glTF +Z street, +Y up, origin center facade at ground level","concept_width_m":w,"concept_height_m":h,"concept_depth_m":d,"front_door_centers_x_m":doors,"groups":{},"notes":["Provisional dimensions; fit surveyed frontage; no automatic stretching.","Sidewalk and optional glass excluded from GLBs. Upper and props separate. No NPCs or collision meshes. Ground group is a shallow interior visual study, not a navigable real interior.","Fictional provisional signage. Artist finish and evaluated triangle optimization required."]}
def export_batches(key,objs,glb):
    # Evaluate and join temporary copies only. The .blend retains all original,
    # individually editable objects, and prop clusters retain useful pivots.
    dg=bpy.context.evaluated_depsgraph_get()
    batches={}
    for o in objs:
        name=o.get("m05_prop_group","other_props") if key=="props" else key
        batches.setdefault(name,[]).append(o)
    outputs=[]
    temp=bpy.data.collections.new("TEMP_EXPORT_ONLY");S.collection.children.link(temp)
    try:
        for name,items in batches.items():
            copies=[]
            # Use an existing group center in XY as placement pivot; Z=0.
            pivot=Vector((0,0,0))
            if key=="props":
                pivot=sum((o.matrix_world.translation for o in items),Vector())/len(items)
                pivot.z=0
            for o in items:
                ev=o.evaluated_get(dg)
                me=bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=dg)
                me.transform(o.matrix_world)
                for v in me.vertices:v.co-=pivot
                ob=bpy.data.objects.new(name,me);temp.objects.link(ob);ob.location=pivot
                copies.append(ob)
            bpy.ops.object.select_all(action="DESELECT")
            for ob in copies:ob.select_set(True)
            bpy.context.view_layer.objects.active=copies[0]
            if len(copies)>1:bpy.ops.object.join()
            out=bpy.context.view_layer.objects.active;out.name=name;outputs.append(out)
        bpy.ops.object.select_all(action="DESELECT")
        for ob in outputs:ob.select_set(True)
        bpy.context.view_layer.objects.active=outputs[0]
        # Remove duplicate material slots introduced by joining. Godot imports
        # one surface per material instead of one mesh per original primitive.
        for ob in outputs:
            mats=list(ob.data.materials)
            unique=[];remap=[]
            for mat in mats:
                if mat not in unique:unique.append(mat)
                remap.append(unique.index(mat))
            indices=[remap[p.material_index] for p in ob.data.polygons]
            ob.data.materials.clear()
            for mat in unique:
                if mat is None:raise RuntimeError("Missing material in export")
                ob.data.materials.append(mat)
            for poly,i in zip(ob.data.polygons,indices):poly.material_index=i
        bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",use_selection=True,export_yup=True,export_apply=True)
        return len(outputs)
    finally:
        for ob in list(temp.objects):bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.collections.remove(temp)

for key,cols in groups.items():
    objs=[o for col in cols for o in C[col].objects if o.type in ("MESH","FONT")]
    report["groups"][key]=evaluated_stats(objs)
    if A.export_study and objs:
        glb=OUT/(A.asset+"_"+A.revision+"_"+key+".glb")
        report["groups"][key]["export_mesh_batches"]=export_batches(key,objs,glb)
        report["groups"][key]["glb"]=glb.name
bpy.ops.object.select_all(action="DESELECT")
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=="VIEW_3D":
            sp=area.spaces.active;sp.shading.type="MATERIAL";sp.region_3d.view_distance=max(w,h)*1.75;sp.region_3d.view_location=target;sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
(OUT/(A.asset+"_"+A.revision+".json")).write_text(json.dumps(report,indent=2)+"\n")
if A.render:
    if A.cpu_render:
        S.render.engine="CYCLES";S.cycles.device="CPU";S.cycles.samples=32;S.cycles.use_denoising=False
    S.render.filepath=str(OUT/(A.asset+"_"+A.revision+".png"));bpy.ops.render.render(write_still=True)
print(json.dumps(report,indent=2))
