"""Standalone interpretive fire-escape module. NOT an egress design or parcel asset.

Decks/steps are coarse solid meshes. Railings use one original 128px
binary-alpha nearest texture, saved separately. Never added to a survey GLB.
"""
import argparse,hashlib,json,math,struct,sys,zlib
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_generate import mesh_obj,box_batch

def rail_texture(path):
    rows=[]
    for y in range(128):
        row=bytearray([0])
        for x in range(128):
            alpha=255 if (y<7 or y>=121 or x<4 or x>=124 or x%16<3) else 0
            g=38+((x*7+y*11)%8)
            row.extend((g,g-3,g-6,alpha))
        rows.append(bytes(row))
    def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",128,128,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(rows),9))+chunk(b"IEND",b""))

def materials(path):
    solid=bpy.data.materials.new("les_iron_solid");solid.use_nodes=True
    n=solid.node_tree.nodes;l=solid.node_tree.links
    rgb=n.new("ShaderNodeRGB");rgb.outputs[0].default_value=(.055,.046,.037,1)
    l.new(rgb.outputs[0],n.get("Material Output").inputs["Surface"])
    rail=bpy.data.materials.new("les_iron_cutout");rail.use_nodes=True
    n=rail.node_tree.nodes;l=rail.node_tree.links
    tx=n.new("ShaderNodeTexImage");tx.image=bpy.data.images.load(str(path));tx.image.pack();tx.interpolation="Closest"
    clip=n.new("ShaderNodeMath");clip.operation="ROUND";l.new(tx.outputs["Alpha"],clip.inputs[0])
    tr=n.new("ShaderNodeBsdfTransparent");mix=n.new("ShaderNodeMixShader")
    l.new(clip.outputs[0],mix.inputs[0]);l.new(tr.outputs[0],mix.inputs[1])
    l.new(tx.outputs["Color"],mix.inputs[2]);l.new(mix.outputs[0],n.get("Material Output").inputs["Surface"])
    return solid,rail

def module(width,rise,levels,path):
    if not 2.5<=width<=5.5 or not 2.4<=rise<=3.6 or not 2<=levels<=5:raise ValueError("generic component dimensions outside design range")
    solid,rail=materials(path);boxes=[];verts=[];faces=[];uv=[]
    tangent=(1,0);out=(0,-1);d=.90;left=-width/2;right=width/2
    def box(x,y,z,w,depth,h):boxes.append(((x,-y,z),tangent,out,(w,depth,h),0))
    def quad(points):
        k=len(verts);verts.extend((x,-y,z) for x,y,z in points);faces.append(tuple(range(k,k+4)));uv.append([(0,0),(1,0),(1,1),(0,1)])
    def beam(p,q,thick):
        # Coarse rectangular stringer supports stair treads.
        a=Vector((p[0],-p[1],p[2]));b=Vector((q[0],-q[1],q[2]));delta=b-a
        bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)/2)
        o=bpy.context.object;o.name="concept_stringer";o.rotation_mode="QUATERNION";o.rotation_quaternion=delta.to_track_quat("Z","Y");o.scale=(thick,thick,delta.length);o.data.materials.append(solid)
    for k in range(levels):
        z=k*rise
        box(0,d/2,z,width,d,.085)
        quad([(left+.38,d,z+.04),(right-.38,d,z+.04),(right-.38,d,z+.94),(left+.38,d,z+.94)])
        for x in (left,right):
            quad([(x,.05,z+.04),(x,d,z+.04),(x,d,z+.94),(x,.05,z+.94)])
            # Structural support bracket kept as a chunky angular solid.
            beam((x,.06,z-.5),(x,d-.12,z-.025),.06)
        if k:
            prev=z-rise;sign=1 if k%2 else -1;x0=sign*(left+.30);x1=sign*(right-.30)
            for y in (d,d+.42):beam((x0,y,prev-.06),(x1,y,z-.06),.07)
            for i in range(11):
                t=(i+.5)/11;box(x0+(x1-x0)*t,d+.21,prev+rise*t,max(.20,abs(x1-x0)/11+.03),.43,.055)
            quad([(x0,d+.43,prev+.05),(x1,d+.43,z+.05),(x1,d+.43,z+.95),(x0,d+.43,prev+.95)])
    # Lowest ladder suggested as a cutout, no actual connection to street asserted.
    quad([(left+.1,.72,-1.8),(left+.5,.72,-1.8),(left+.5,.72,0),(left+.1,.72,0)])
    # Ladder uses same generic rail pattern rotated to horizontal rungs.
    uv[-1]=[(0,1),(0,0),(1,0),(1,1)]
    box_batch("concept_iron_decks_steps",boxes,[solid]);mesh_obj("concept_iron_rail_planes",verts,faces,[rail],uvs=uv)

def inspect(path):
    data=path.read_bytes();n=struct.unpack_from("<I",data,12)[0];d=json.loads(data[20:20+n])
    mats=d["materials"]
    mask=[m for m in mats if m.get("alphaMode")=="MASK"]
    if len(mask)!=1 or "KHR_materials_unlit" not in mask[0].get("extensions",{}) or mask[0].get("alphaCutoff",.5)!=.5 or any(m.get("alphaMode")=="BLEND" for m in mats):raise ValueError("binary MASK material export failed")
    if not d.get("samplers") or any(s.get("magFilter")!=9728 for s in d["samplers"]):raise ValueError("cutout sampler not nearest")
    tris=sum(d["accessors"][p["indices"]]["count"]//3 for m in d["meshes"] for p in m["primitives"])
    return {"triangles":tris,"alpha_mode":"MASK","alpha_cutoff":.5,"texture_size":[128,128],"production_approved":False,"status":"standalone generic study only","sha256":hashlib.sha256(data).hexdigest()}

def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--width",type=float,default=4.0);p.add_argument("--rise",type=float,default=3.0);p.add_argument("--levels",type=int,default=3)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None);a.out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex=a.out.resolve()/"rail_mask.png";rail_texture(tex)
    module(a.width,a.rise,a.levels,tex)
    glb=a.out.resolve()/"ironwork_concept.glb";bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",export_yup=True,export_apply=True,export_animations=False)
    result=inspect(glb);result.update(width_m=a.width,rise_m=a.rise,levels=a.levels)
    (a.out/"ironwork_audit.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
