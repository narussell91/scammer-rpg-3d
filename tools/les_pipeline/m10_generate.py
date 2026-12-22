"""M10 architectural catalog review delivery. Original retro geometry and textures."""
import argparse,hashlib,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract_export import local
from pipeline import read,write
from retro_style import STYLE_ID,STYLE_VERSION,audit_glb
from m09_components import DetailMesh,atlas
from m10_components import facade
from architectural_profiles import load_catalog,resolve
from m09_profiles import compile_profiles

def build(b,p,path,catalog,style):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat=bpy.data.materials.new("les_m10_diffuse_v1");mat.use_nodes=True
    nodes=mat.node_tree.nodes;links=mat.node_tree.links
    img=bpy.data.images.load(str(path));img.pack()
    tx=nodes.new("ShaderNodeTexImage");tx.image=img;tx.interpolation="Closest"
    vc=nodes.new("ShaderNodeVertexColor");vc.layer_name="BakedLight"
    mix=nodes.new("ShaderNodeMixRGB");mix.blend_type="MULTIPLY";mix.inputs[0].default_value=1
    links.new(tx.outputs["Color"],mix.inputs[1]);links.new(vc.outputs["Color"],mix.inputs[2])
    links.new(mix.outputs[0],nodes.get("Material Output").inputs["Surface"])
    place=b["placement"];ring=[local(v,place["anchor_en_m"],place["front_bearing_deg"]) for v in b["footprint_en_m"]]
    h=b["dimensions"]["roof_height_m"];front=b["frontage_edges"];m=DetailMesh()
    for i,a in enumerate(ring):
        if i not in front:m.large_wall(a,ring[(i+1)%len(ring)],h,p["wall"])
    a=ring[front[0]];c=ring[(front[-1]+1)%len(ring)];facade(m,a,c,h,p,catalog,style)
    vec=[Vector((x,y,0)) for x,y in ring]
    for tri in tessellate_polygon([vec]):
        pts=[vec[t] if isinstance(t,int) else t for t in tri]
        m.face([(v.x,v.y,h) for v in pts],"roof")
        m.face([(v.x,v.y,0) for v in reversed(pts)],"roof")
    obj=m.object(b["building_id"].replace(":","_")+"_m10",mat)
    cc=obj.data.color_attributes.new(name="BakedLight",type="FLOAT_COLOR",domain="CORNER");obj.data.color_attributes.active_color=cc
    # Baked local directional light and muted wear modulation. Low light at ground.
    light=Vector((-.35,-.75,.58)).normalized()
    amplitude={"light":.015,"medium":.045,"heavy":.075}[p["wear"]]
    for face in obj.data.polygons:
        face.use_smooth=False
        base=.48+.52*max(0,face.normal.dot(light))
        for idx in face.loop_indices:
            v=obj.data.vertices[obj.data.loops[idx].vertex_index].co
            dirt=amplitude*(.5+.5*math.sin(v.x*1.7+v.z*.8))
            ao=.10*max(0,1-v.z/.65)
            shade=max(.45,round((base-dirt-ao)*31)/31)
            cc.data[idx].color=(shade,shade,shade,1)
    obj.data.calc_loop_triangles();return len(obj.data.loop_triangles)

def run(manifest,concept,out):
    doc=read(manifest);concept_doc=read(concept);profiles=compile_profiles(concept_doc,doc);catalog=load_catalog()
    out=out.resolve();out.mkdir(parents=True,exist_ok=False)
    (out/"models").mkdir();(out/"sources").mkdir()
    path=out/"original_atlas.png";atlas(path);digest=hashlib.sha256(path.read_bytes()).hexdigest()
    checks=[]
    for b in doc["buildings"]:
        p=profiles[b["building_id"]];style=resolve(catalog,catalog["pilot"][b["building_id"]]);tri=build(b,p,path,catalog,style);p["architecture"]=style
        # Explicit art-review envelope only; no surveyed clearance claim.
        for edge in b["edges"]:
            if edge["index"] in b["frontage_edges"] and edge["condition"]=="street":
                edge["max_projection_m"]=max(edge["max_projection_m"],style["cornice"]["overhang"])
        model=out/b["asset"]["model"]
        bpy.ops.export_scene.gltf(filepath=str(model),export_format="GLB",export_yup=True,export_apply=True,export_animations=False,export_vertex_color="ACTIVE")
        audit=audit_glb(model)
        if audit["errors"] or tri<800 or tri>2500:raise ValueError((b["building_id"],audit))
        checks.append(audit); print(b["building_id"],tri)
        blend=out/"sources"/(model.stem+".blend");bpy.ops.wm.save_as_mainfile(filepath=str(blend))
        b["asset"].update(triangle_count=tri,materials=[{"name":"les_m10_diffuse_v1","textured":True,"shared_key":"les_atlas_"+digest[:16]}],sha256=hashlib.sha256(model.read_bytes()).hexdigest(),source_blend="sources/"+blend.name)
        b["archetype"]="narrow_tenement"
        b["x_upstream"].update(release_status="m10_catalog_review_only",archetype_status="authored assignment of generated concept vocabulary, not verified facade",design_profile=p,atlas_sha256=digest,source_recipe="tools/les_pipeline/m10_generate.py")
    doc["manifest_id"]="orchard_south_m10_catalog"
    doc["generator"].update(name="tools/les_pipeline/m10_generate.py",version="1.0.0")
    doc["x_upstream"]={"production_approved":False,"status":"survey geometry unchanged; concept interpretation, no parcel observation","style_id":STYLE_ID,"style_version":STYLE_VERSION,"concept_file_sha256":hashlib.sha256(concept.read_bytes()).hexdigest()}
    write(out/"manifest.json",doc);write(out/"style_audit.json",{"style_id":STYLE_ID,"version":STYLE_VERSION,"buildings":checks});write(out/"compiled_profiles.json",profiles)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--manifest",type=Path,required=True);p.add_argument("--concept",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None);run(a.manifest,a.concept,a.out)

