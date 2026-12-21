"""Build exact footprint massings by default; optional UNVERIFIED facade studies.
Run Blender background --python-exit-code 1 --python this_file -- --specs ... --out ...
Blender (east,north,up) exports glTF (east,up,-north).
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

sys.path.insert(0, str(Path(__file__).parent))
from pipeline import ring_area, write

PALETTES = [
    ((0.43,0.23,0.15), (0.11,0.18,0.16), (0.61,0.51,0.39)),
    ((0.38,0.24,0.19), (0.23,0.10,0.07), (0.69,0.59,0.48)),
    ((0.56,0.44,0.31), (0.13,0.17,0.20), (0.46,0.38,0.29)),
    ((0.48,0.28,0.19), (0.18,0.19,0.12), (0.62,0.56,0.45)),
    ((0.33,0.19,0.14), (0.13,0.13,0.13), (0.50,0.44,0.35)),
]


def mat(name, rgb, image=None):
    m=bpy.data.materials.new(name); m.diffuse_color=(*rgb,1);m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*rgb,1);bs.inputs["Roughness"].default_value=.86
    if image:
        tex=m.node_tree.nodes.new("ShaderNodeTexImage");tex.image=image;tex.interpolation="Closest";tex.extension="REPEAT"
        m.node_tree.links.new(tex.outputs["Color"],bs.inputs["Base Color"])
    return m


def brick_image(name,color):
    """Original deterministic 128x128 repeatable brick pattern, no external imagery."""
    size=128; pixels=[]
    for y in range(size):
        row=y//8
        for x in range(size):
            xx=(x+(16 if row%2 else 0))%32
            mortar=(y%8==0 or xx==0)
            variation=((x*17+y*31+row*7)%11-5)*.003
            base=(.53,.48,.41) if mortar else color
            pixels.extend([max(0,min(1,c+variation)) for c in base]+[1])
    img=bpy.data.images.new(name,width=size,height=size,alpha=False)
    img.pixels= pixels; img.pack();return img


def mesh_obj(name,verts,faces,materials,indices=None,uvs=None):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o)
    for m in materials: mesh.materials.append(m)
    for poly in mesh.polygons:
        if indices: poly.material_index=indices[poly.index]
    if uvs:
        layer=mesh.uv_layers.new(name="UVMap")
        for poly,face_uv in zip(mesh.polygons,uvs):
            for loop,uv in zip(poly.loop_indices,face_uv): layer.data[loop].uv=uv
    return o


def shell(b, wall, roof):
    ring=b["geometry"]["local_footprint_east_north_m"]
    height=b["geometry"]["height_m"]; n=len(ring)
    verts=[(x,y,z) for z in (0,height) for x,y in ring]
    order=list(range(n))
    if ring_area(ring)<0: order.reverse()
    # Tessellate cap with original survey points; avoid fan across concave footprints.
    vectors=[Vector((ring[i][0],ring[i][1],0)) for i in order]
    indices={tuple(v):i for v,i in zip(vectors,order)}
    triangles=tessellate_polygon([vectors])
    tri=[[order[v] if isinstance(v,int) else indices[tuple(v)] for v in t] for t in triangles]
    faces=[];uvs=[];mi=[]
    for i,j in zip(order,order[1:]+order[:1]):
        w=math.dist(ring[i],ring[j])
        faces.append((i,j,j+n,i+n));uvs.append([(0,0),(w/2,0),(w/2,height/2),(0,height/2)]);mi.append(0)
    for t in tri:
        faces.append(tuple(reversed(t)));uvs.append([tuple(ring[i]) for i in reversed(t)]);mi.append(1)
        faces.append(tuple(i+n for i in t));uvs.append([tuple(ring[i]) for i in t]);mi.append(1)
    return mesh_obj(b["asset_id"]+"_survey_shell",verts,faces,[wall,roof],mi,uvs)


def box_batch(name, boxes, materials):
    """Each box: center, tangent, outward, (width,depth,height), material index.
    Build a single mesh to avoid hundreds of objects/draw calls.
    """
    verts=[];faces=[];inds=[]
    for center,tangent,outward,size,mi in boxes:
        w,d,h=[s/2 for s in size];base=len(verts)
        for x,y,z in [(-w,-d,-h),(w,-d,-h),(w,d,-h),(-w,d,-h),(-w,-d,h),(w,-d,h),(w,d,h),(-w,d,h)]:
            verts.append((center[0]+x*tangent[0]+y*outward[0],center[1]+x*tangent[1]+y*outward[1],center[2]+z))
        f=[(0,3,2,1),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)]
        if tangent[0]*outward[1]-tangent[1]*outward[0]<0: f=[tuple(reversed(t)) for t in f]
        faces.extend(tuple(base+i for i in q) for q in f);inds.extend([mi]*6)
    return mesh_obj(name,verts,faces,materials,inds) if boxes else None


def facade_study(b,palette, observed=False):
    """Hypotheses only: no windows or storefront from unverified photos; explicit opt-in.
    No fire escape inferred from building age or generated randomly.
    """
    ring=b["geometry"]["local_footprint_east_north_m"]
    h=b["geometry"]["height_m"]
    _,accent,stone=palette
    mats=[mat("limestone",stone),mat("wood_or_metal",accent),mat("dark_glass",(.075,.105,.12)),mat("roof_trim",(.23,.20,.17)),mat("recess_shadow",(.10,.075,.06))]
    boxes=[]
    configs = b["architecture"]["facades"] if observed else sorted(b["facade_candidates"],key=lambda f:f["edge_index"])
    if not observed:
        # Coalesce adjacent collinear segments of the same street frontage.
        merged=[]
        for f in configs:
            i=f["edge_index"]; f=dict(f,end_index=(i+1)%len(ring))
            if merged and merged[-1]["street"]==f["street"] and merged[-1]["end_index"]==i:
                a,mid,end=ring[merged[-1]["edge_index"]],ring[i],ring[f["end_index"]]
                u=Vector((mid[0]-a[0],mid[1]-a[1]));v=Vector((end[0]-mid[0],end[1]-mid[1]))
                if u.normalized().dot(v.normalized())>0.999:
                    merged[-1]["end_index"]=f["end_index"];continue
            merged.append(f)
        configs=merged
    for candidate in configs:
        i=candidate["edge_index"];a=ring[i];c=ring[candidate.get("end_index",(i+1)%len(ring))]
        w=math.dist(a,c);t=((c[0]-a[0])/w,(c[1]-a[1])/w)
        o=(t[1],-t[0]) if ring_area(ring)>0 else (-t[1],t[0])
        if w<3: continue
        def add(u,z,width,depth,height,m,offset=0.0):
            center=(a[0]+u*t[0]+(offset+depth/2)*o[0],a[1]+u*t[1]+(offset+depth/2)*o[1],z)
            boxes.append((center,t,o,(width,depth,height),m))
        ground=float(candidate["ground_height_m"]) if observed else min(3.45,h*.32)
        floors=int(candidate["upper_story_count"]) if observed else max(1,round((h-ground)/3.1))
        bay_counts=candidate["window_bays_per_story"] if observed else [max(2,int(w/1.8))]*floors
        spacing=(h-ground-.4)/max(1,floors)
        bays=int(candidate["ground_bays"]) if observed else max(2,int(w/1.8)); pitch=w/max(1,bays)
        add(w/2,ground,w-.05,.18,.20,0)
        add(w/2,h-.16,w-.05,.24,.30,3)
        # Ground retail varies by width, with a distinct side entrance.
        add(w/2,1.40,w-.24,.045,2.65,1)
        for k in range(bays):
            u=(k+.5)*pitch
            add(u,1.42,pitch*.72,.075,2.15,2,.05)
            add(u,.22,pitch*.8,.11,.32,1,.04)
            if k==0: add(u,1.1,.08,.12,1.2,1,.13)
        add(w/2,ground-.40,w-.36,.12,.45,1,.03)
        for floor in range(floors):
            z=ground+spacing*(floor+.5)
            bays=bay_counts[floor];pitch=w/max(1,bays)
            for k in range(bays):
                u=(k+.5)*pitch
                ww=min(pitch*.66,1.05);wh=min(spacing*.67,1.65)
                add(u,z,ww+.17,.075,wh+.16,0)
                add(u,z,ww,.085,wh,4,.075)
                add(u,z,ww-.12,.04,wh-.12,2,.165)
                add(u,z,.045,.035,wh-.10,1,.21)
                add(u,z-wh/2-.08,ww+.26,.18,.11,0)
    return box_batch(b["asset_id"]+("_REVIEWED_frontage" if observed else "_HYPOTHETICAL_frontage"),boxes,mats)


def clear():
    bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)


def validate_observed(b):
    a=b["architecture"]
    if a.get("status")!="human_reviewed" or not a.get("reviewed_by") or not a.get("facades"):
        raise ValueError("Observed generation requires reviewed architecture")
    refs={r.get("ref_id") for r in b.get("references",[]) if r.get("review_status")=="visually_verified"}
    for f in a["facades"]:
        if f.get("reference_id") not in refs:
            raise ValueError("Missing verified facade reference")
        if f.get("fire_escape") not in ("absent","unknown"):
            raise ValueError("Observed fire escapes require an authored geometry override; not implemented")
        if f.get("ground_type")!="commercial":
            raise ValueError("Only reviewed commercial ground facade supported in prototype")
        if f.get("edge_index") not in {c["edge_index"] for c in b["facade_candidates"]}:
            raise ValueError("Invalid facade edge")
        if len(f["window_bays_per_story"])!=f["upper_story_count"]:
            raise ValueError("Inconsistent story/bay counts")
        if not (0 < f["ground_height_m"] < b["geometry"]["height_m"]-.4):
            raise ValueError("Invalid ground height")
        if f["ground_bays"]<1 or any(n<0 or n>20 for n in f["window_bays_per_story"]):
            raise ValueError("Invalid bay counts")


def build_asset(b,out,study,index,observed=False):
    clear()
    palette=PALETTES[index%len(PALETTES)]
    if observed:
        validate_observed(b)
        palette=tuple(tuple(b["architecture"]["palette_srgb"][k]) for k in ("brick","accent","stone"))
    brick=mat("original_tile_brick",palette[0],brick_image("brick_tile",palette[0])) if study or observed else mat("unverified_massing",(.47,.46,.43))
    roof=mat("roof",(.16,.15,.14))
    shell(b,brick,roof)
    if study or observed: facade_study(b,palette,observed)
    objs=list(bpy.context.scene.objects)
    triangles=0
    for o in objs:
        if o.type=="MESH":
            o.data.calc_loop_triangles();triangles+=len(o.data.loop_triangles)
    prefix=b["asset_id"]+("_observed" if observed else "_study" if study else "_massing")
    glb=out/(prefix+".glb")
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",export_yup=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(prefix+".blend")))
    return {"asset_id":b["asset_id"],"building_id":b["building_id"],"path":glb.name,
            "source_model":prefix+".blend","position_godot_m":b["geometry"]["godot_position_m"],
            "height_m":b["geometry"]["height_m"],"triangles":triangles,
            "sha256":hashlib.sha256(glb.read_bytes()).hexdigest(),
            "status":"reviewed_input_generated_not_approved" if observed else "hypothetical_facade_study_not_approved" if study else "survey_massing_no_facade_approval",
            "source":b["provenance"],"texture_source":"original procedural tile" if study or observed else "none"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--specs",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--study",action="store_true")
    mode.add_argument("--observed",action="store_true")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.out.mkdir(parents=True,exist_ok=True)
    specs=json.loads(args.specs.read_text())
    records=[build_asset(b,args.out,args.study,i,args.observed) for i,b in enumerate(specs)]
    write(args.out/"asset_index.json",{"schema_version":"0.1-draft","assets":records,
        "coordinate_convention":"GLB local +X east +Y up -Z north; world placement applied exactly once",
        "production_approved":False})
    print(f"Generated {len(records)} assets / {sum(r['triangles'] for r in records)} triangles")


if __name__=="__main__": main()
