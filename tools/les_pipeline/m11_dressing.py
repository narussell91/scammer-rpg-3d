"""Standalone batched dressing mesh, from original low-poly primitives."""
import argparse, hashlib, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_generate import mesh_obj
from dressing_layout import layout,load_profiles
from dressing_atlas import write_atlas,uv
from retro_style import audit_glb
class Batch:
    def __init__(self):self.v=[];self.f=[];self.uv=[]
    def face(self,pts,tile):
        k=len(self.v);self.v.extend(pts);self.f.append(tuple(range(k,k+len(pts))))
        self.uv.append([uv(tile,s,t) for s,t in [(0,0),(1,0),(1,1),(0,1)][:len(pts)]])
class Prop:
    def __init__(self,m,r):self.m=m;self.r=r;self.o=r["position_en_z"];self.t=r["tangent"];self.n=r["outward"]
    def p(self,x,y,z):return (self.o[0]+x*self.t[0]+y*self.n[0],self.o[1]+x*self.t[1]+y*self.n[1],self.o[2]+z)
    def quad(self,points,tile):self.m.face([self.p(*q) for q in points],tile)
    def front(self,x0,x1,z0,z1,d,tile):self.quad([(x0,d,z0),(x1,d,z0),(x1,d,z1),(x0,d,z1)],tile)
    def box(self,x,y,z,w,d,h,tile,front=None):
        pts=[(x+u*w/2,y+v*d/2,z+k*h/2) for u,v,k in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
        for i,f in enumerate(((0,3,2,1),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7))):
            self.quad([pts[j] for j in reversed(f)],front if i==3 and front else tile)
    def column(self,x,y,levels,tile,n=8,phase=0):
        rings=[]
        for z,r in levels:rings.append([(x+r*math.cos(phase+i*2*math.pi/n),y+r*math.sin(phase+i*2*math.pi/n),z) for i in range(n)])
        for lo,hi in zip(rings,rings[1:]):
            for i in range(n):
                j=(i+1)%n;self.quad([lo[j],lo[i],hi[i],hi[j]],tile)
        # fan caps, no n-gon UV ambiguity
        for ring,rev in ((rings[0],False),(rings[-1],True)):
            z=ring[0][2]
            for i in range(n):
                j=(i+1)%n;self.quad([(x,y,z),ring[j] if rev else ring[i],ring[i] if rev else ring[j]],tile)

def construct(m,r):
    p=Prop(m,r);k=r["kind"];q=r["parameters"]
    if k=="sign":
        p.front(-q["width"]/2,q["width"]/2,-q["height"]/2,q["height"]/2,0,q["label"])
    elif k=="ac":
        w=q["width"];p.box(0,0,0,w,.53,.34,"metal","AC")
        p.box(0,.255,-.16,w+.05,.035,.035,"metal")
    elif k=="awning":
        w=q["width"]/2;d=q["projection"]
        p.quad([(-w,0,0),(-w,d,-.32),(w,d,-.32),(w,0,0)],"fabric")
        p.front(-w,w,-.45,-.32,d,"fabric")
        for x in (-w,w):p.quad([(x,0,0),(x,0,-.32),(x,d,-.32)],"fabric")
    elif k=="sticker":
        p.front(-.065,.065,-.065,.065,.002,"poster" if q["index"]%2==0 else "paper")
    elif k=="tag":
        # Original abstract paint marks, narrow strokes with no copied tag or logo.
        width=q["width"];points=[(-.5,-.03),(-.36,.08),(-.26,-.04),(-.12,.08),(0,-.04),(.13,.08),(.25,-.03),(.4,.04)]
        for (x,z),(xx,zz) in zip(points,points[1:]):
            p.quad([(x*width,0,z-.015),(xx*width,0,zz-.015),(xx*width,0,zz+.015),(x*width,0,z+.015)],"paper")
    elif k=="bag":
        s=1 if q["index"]==0 else .75
        p.column(0,0,[(.015,.14*s),(.09*s,.23*s),(.26*s,.23*s),(.39*s,.075*s),(.43*s,.035*s)],"bag",7,phase=.35*q["index"])
        p.box(0,0,.435*s,.08*s,.055*s,.05*s,"bag")
    elif k=="box":
        p.box(0,0,.14,.43,.35,.28,"cardboard")
    elif k=="planter":
        p.column(0,0,[(0,.13),(.32,.19),(.36,.19)],"pot",7)
        p.column(0,0,[(.33,.13),(.46,.22),(.65,.07)],"leaf",7)
    elif k=="hydrant":
        p.column(0,0,[(0,.13),(.12,.15),(.15,.10),(.55,.10),(.57,.15),(.65,.12),(.69,.06)],"red",8)
        p.box(0,.115,.35,.13,.16,.13,"red");p.box(.12,0,.35,.15,.13,.13,"red")
    elif k=="street_pole":
        p.column(0,0,[(0,.07),(.08,.07),(.1,.036),(2.64,.036)],"metal",6)
        p.box(0,0,2.42,.32,.035,.48,"metal","poster")
    else:raise ValueError(k)

def run(manifest,output):
    doc=json.loads(manifest.read_text());records=layout(doc,load_profiles())
    output.mkdir(parents=True,exist_ok=False);atlas=output/"dressing_atlas.png";write_atlas(atlas)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat=bpy.data.materials.new("les_dressing_diffuse_v1");mat.use_nodes=True;n=mat.node_tree.nodes;l=mat.node_tree.links
    tex=n.new("ShaderNodeTexImage");tex.image=bpy.data.images.load(str(atlas.resolve()));tex.image.pack();tex.interpolation="Closest"
    color=n.new("ShaderNodeVertexColor");color.layer_name="BakedLight";mix=n.new("ShaderNodeMixRGB");mix.blend_type="MULTIPLY";mix.inputs[0].default_value=1
    l.new(tex.outputs["Color"],mix.inputs[1]);l.new(color.outputs["Color"],mix.inputs[2]);l.new(mix.outputs[0],n.get("Material Output").inputs["Surface"])
    m=Batch()
    for r in records:construct(m,r)
    obj=mesh_obj("LES_interpretive_dressing",m.v,m.f,[mat],uvs=m.uv)
    cc=obj.data.color_attributes.new(name="BakedLight",type="FLOAT_COLOR",domain="CORNER");obj.data.color_attributes.active_color=cc
    sun=Vector((-.7,.35,.7)).normalized()
    for f in obj.data.polygons:
        shade=.55+.45*max(0,f.normal.dot(sun))
        for i in f.loop_indices:cc.data[i].color=(shade,shade,shade,1)
    model=output/"dressing.glb";bpy.ops.export_scene.gltf(filepath=str(model.resolve()),export_format="GLB",export_yup=True,export_apply=True,export_vertex_color="ACTIVE",export_animations=False)
    audit=audit_glb(model)
    if audit["errors"]:raise ValueError(audit)
    package={"schema":"les-review-dressing-v1","production_approved":False,"coordinate_frame":"survey local east/north/up; GLB +X east +Y up -Z north","base_manifest_sha256":hashlib.sha256(manifest.read_bytes()).hexdigest(),"model":model.name,"sha256":hashlib.sha256(model.read_bytes()).hexdigest(),"audit":audit,"records":records,"notes":"All labels fictitious/generic. Not registered as game collision, verified storefront or fire escape. Sidewalk layout assumed for preview."}
    (output/"placement.json").write_text(json.dumps(package,indent=2)+"\n")
    print(len(records),audit)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--manifest",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:]);run(a.manifest,a.out)
