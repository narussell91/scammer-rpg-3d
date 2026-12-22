"""Project style profile, prompt compiler and strict GLB style audit."""
import json,struct
from pathlib import Path
CONTRACT=Path(__file__).with_name("retro_style_contract.json")
STYLE=json.loads(CONTRACT.read_text())
STYLE_ID=STYLE["asset_specification"]["style_id"]
STYLE_VERSION=STYLE["asset_specification"]["version"]
TRIANGLE_MIN=800
TRIANGLE_MAX=2500
TEXTURE_MIN=128
TEXTURE_MAX=256

def concept_prompt(subject,features,view="elevation",signage="no readable signage",props="no people or props"):
    if view=="asset":
        prompt=STYLE["prompt_template"]["base_template"].format(subject_description=subject,architectural_features_and_geometry=features,signage_and_text=signage,low_poly_props_and_npcs=props)
    elif view=="elevation":
        prompt=f"""Original early-2000s low-poly game architecture concept: {subject}.
Straight-on orthographic elevation, neutral light-gray background, flat baseline, no perspective or grid, no occlusion. {features}. {signage}. {props}.
Chunky angular geometry, visible hard planar facets, sparse extrusions, no high density bevels. Pixelated 128–256px diffuse texture sheets, flat baked vertex lighting, painted shadows, no normal/specular maps, no modern PBR. Keep true window, entrance, cornice, storefront and roof height proportions; simplify thin iron railing silhouettes as binary cutouts where appropriate. Draw original architecture; do not imitate a specific existing game's assets."""
    else: raise ValueError("unknown view")
    return prompt+"\nAvoid: "+STYLE["replication_parameters"]["negative_guidance"]+"."

def audit_glb(path):
    data=Path(path).read_bytes()
    if data[:4]!=b"glTF" or struct.unpack_from("<I",data,8)[0]!=len(data):raise ValueError("Invalid GLB")
    n,typ=struct.unpack_from("<II",data,12)
    if typ!=0x4e4f534a:raise ValueError("missing JSON")
    doc=json.loads(data[20:20+n]);binary=data[28+n:]
    problems=[]
    primitives=[p for m in doc.get("meshes",[]) for p in m["primitives"]]
    tri=sum(doc["accessors"][p["indices"]]["count"]//3 for p in primitives)
    # Below target is acceptable for simple props, above max is not for ordinary buildings.
    if tri>TRIANGLE_MAX:problems.append(f"{tri} triangles exceeds {TRIANGLE_MAX}")
    for p in primitives:
        if "COLOR_0" not in p["attributes"]:problems.append("missing baked vertex color")
    for m in doc.get("materials",[]):
        if "KHR_materials_unlit" not in m.get("extensions",{}):problems.append("material is lit/PBR")
        if any(x in m for x in ("normalTexture","occlusionTexture","emissiveTexture")):problems.append("non-diffuse material maps")
        if m.get("alphaMode","OPAQUE") not in ("OPAQUE","MASK"):problems.append("blended transparency")
        if m.get("alphaMode")=="MASK" and m.get("alphaCutoff",.5)!=.5:problems.append("nonstandard cutoff")
    sizes=[]
    for i in doc.get("images",[]):
        v=doc["bufferViews"][i["bufferView"]];start=v.get("byteOffset",0);img=binary[start:start+v["byteLength"]]
        if img[:8]!=b"\x89PNG\r\n\x1a\n":problems.append("expected embedded PNG");continue
        w,h=struct.unpack_from(">II",img,16);sizes.append([w,h])
        if w not in (128,256) or h not in (128,256):problems.append(f"{w}x{h} invalid diffuse sheet")
    if not sizes:problems.append("missing diffuse sheet")
    for s in doc.get("samplers",[]):
        if s.get("magFilter")!=9728 or s.get("minFilter") not in (9728,9984,9986):problems.append("non-nearest sampler")
    if not doc.get("samplers"):problems.append("missing explicit sampler")
    return {"file":Path(path).name,"triangles":tri,"textures":sizes,"errors":problems}
