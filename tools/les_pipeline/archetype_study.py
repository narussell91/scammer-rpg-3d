"""Interpretive LES facade studies on exact survey geometry; NOT verified facades.

All relief is inset. No claimed storefront or fire escape, no image-derived
pixels, no photo/model uploads. One shared original 512px atlas and one mesh
per building. Run in Blender 4.3.2.
"""
import argparse, hashlib, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract_export import local
from blender_generate import mesh_obj
from pipeline import read,write
from retro_style import STYLE_ID,STYLE_VERSION,audit_glb

# A deliberately authored block composition, not a random facade seed or BIN observation.
PROFILES={
 "bin:1005273":dict(family="painted_commercial",wall="paint",trim="stone",shop="green",stories=2,bays=3,base=3.3,cornice="simple",shop_bays=1,entry_side="right",shop_style="wide"),
 "bin:1005272":dict(family="ornate_light_masonry",wall="tan",trim="cream",shop="black",stories=3,bays=3,base=3.15,cornice="ornate",shop_bays=2,entry_side="left",shop_style="divided"),
 "bin:1005271":dict(family="red_brick_tenement",wall="red",trim="stone",shop="wood",stories=3,bays=2,base=3.0,cornice="stepped",shop_bays=2,entry_side="right",shop_style="traditional"),
 "bin:1005270":dict(family="brown_brick_tenement",wall="brown",trim="stone",shop="black",stories=4,bays=3,base=3.65,cornice="stepped",shop_bays=3,entry_side="left",shop_style="divided"),
 "bin:1005269":dict(family="ornate_light_masonry",wall="tan",trim="cream",shop="green",stories=4,bays=3,base=3.55,cornice="ornate",shop_bays=2,entry_side="right",shop_style="traditional"),
}
# sRGB authored palette; dense brick courses, off-white stone and nearly black metal.
TILES={
 "red":((142,80,63),"brick"),"brown":((113,79,66),"brick"),
 "tan":((176,154,116),"brick"),"paint":((139,149,143),"brick"),
 "cream":((194,179,150),"stone"),"stone":((150,139,121),"stone"),
 "black":((42,43,39),"paint"),"green":((47,67,58),"paint"),
 "wood":((89,63,43),"paint"),"glass":((54,68,72),"glass"),
 "warmglass":((89,83,68),"glass"),"roof":((65,65,60),"stone"),
 "shadow":((24,25,24),"paint"),"mortar":((120,112,100),"stone"),
 "lightframe":((158,155,137),"paint"),"curtain":((111,110,96),"glass")
}
TILE_NAMES=list(TILES)
def atlas(path,retro=False):
    # Byte-exact deterministic original PNG: no external deps or reference photo pixels.
    import struct,zlib
    size=256 if retro else 512; tile=size//4; rows=[]
    for y in range(size):
        row=bytearray()
        for x in range(size):
            name=TILE_NAMES[(y//tile)*4+x//tile]; rgb,kind=TILES[name]
            X,Y=x%tile,y%tile
            # Tile padding, safe for linear interpolation at UV boundaries.
            X=max(2 if retro else 3,min(tile-3 if retro else 124,X));Y=max(2 if retro else 3,min(tile-3 if retro else 124,Y))
            if retro:X*=2;Y*=2
            noise=((X*73+Y*131+X*Y*7)%17)-8
            if kind=="brick":
                r=Y//8; c=(X+(8 if r%2 else 0))//16
                joint=Y%8==0 or (X+(8 if r%2 else 0))%16==0
                if joint: rgb=(112,104,91); noise*=.35
                else: noise+=((r*17+c*31)%19)-9;noise+=4 if Y%8==1 else 0
            elif kind=="glass":
                noise*=.2;noise+=(Y/128)*17-8
                if (X+Y//3)%100<3:noise+=10
            elif kind=="stone": noise*=.65
            else: noise*=.25
            row.extend(max(0,min(255,int((v+noise)/8)*8 if retro else int(v+noise))) for v in rgb)
        rows.append(b"\x00"+row)
    def chunk(t,data):return struct.pack(">I",len(data))+t+data+struct.pack(">I",zlib.crc32(t+data)&0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",size,size,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(rows),9))+chunk(b"IEND",b""))

def uv(tile,s,t,retro=False):
    i=TILE_NAMES.index(tile)
    size=256 if retro else 512; cell=size//4; pad=2 if retro else 3; span=cell-2*pad-1
    return ((i%4*cell+pad+s*span)/size,1-(i//4*cell+pad+(1-t)*span)/size)

class Mesh:
    def __init__(self,retro=False): self.v=[];self.f=[];self.uv=[];self.retro=retro
    def face(self,pts,tile,coords=None):
        k=len(self.v); self.v.extend(pts);self.f.append(tuple(range(k,k+len(pts))))
        if coords is None:coords=[(0,0),(1,0),(1,1),(0,1)][:len(pts)]
        self.uv.append([uv(tile,s,t,self.retro) for s,t in coords])
    def wall(self,a,b,u0,u1,z0,z1,inset,tile,repeat=False):
        if u1-u0<.001 or z1-z0<.001:return
        L=math.dist(a,b);t=((b[0]-a[0])/L,(b[1]-a[1])/L);n=(-t[1],t[0])
        def p(u,z):return (a[0]+u*t[0]+inset*n[0],a[1]+u*t[1]+inset*n[1],z)
        nx=max(1,math.ceil((u1-u0)/1.85)) if repeat else 1
        nz=max(1,math.ceil((z1-z0)/1.12)) if repeat else 1
        for j in range(nz):
            lo=z0+(z1-z0)*j/nz;hi=z0+(z1-z0)*(j+1)/nz
            for i in range(nx):
                l=u0+(u1-u0)*i/nx;r=u0+(u1-u0)*(i+1)/nx
                self.face([p(l,lo),p(r,lo),p(r,hi),p(l,hi)],tile)
    def reveal(self,a,b,u0,u1,z0,z1,front,back,tile):
        L=math.dist(a,b);t=((b[0]-a[0])/L,(b[1]-a[1])/L);n=(-t[1],t[0])
        def p(u,z,d):return (a[0]+u*t[0]+d*n[0],a[1]+u*t[1]+d*n[1],z)
        f=[p(u0,z0,front),p(u1,z0,front),p(u1,z1,front),p(u0,z1,front)]
        g=[p(u0,z0,back),p(u1,z0,back),p(u1,z1,back),p(u0,z1,back)]
        for i in range(4):
            j=(i+1)%4;self.face([f[i],g[i],g[j],f[j]],tile)
    def panel(self,a,b,u0,u1,z0,z1,front,back,tile):
        self.wall(a,b,u0,u1,z0,z1,front,tile)
        self.reveal(a,b,u0,u1,z0,z1,front,back,tile)
    def object(self,name,mat):return mesh_obj(name,self.v,self.f,[mat],uvs=self.uv)

def facade(m,a,b,h,p):
    w=math.dist(a,b); ground=p["base"];wall=p["wall"];trim=p["trim"];shop=p["shop"]
    def retail_span(x0,x1,z1):
        return (w-x1,w-x0) if p["entry_side"]=="right" and z1<=ground+.045 else (x0,x1)
    def rect(x0,x1,z0,z1,d,tex,rep=False):
        x0,x1=retail_span(x0,x1,z1);m.wall(a,b,x0,x1,z0,z1,d,tex,rep)
    def raised(x0,x1,z0,z1,tex,d=.008,back=.055):
        x0,x1=retail_span(x0,x1,z1);m.panel(a,b,x0,x1,z0,z1,d,back,tex)
    # Background, recessed storefront glazing; masonry pilasters interrupt the ground-floor retail.
    rect(0,w,0,h,.19,"shadow")
    rect(0,w,0,ground,.055,shop)
    rect(0,w,0,.22,.008,trim)
    side=.34;entry=.95
    raised(.10,.34,.22,ground-.12,trim)
    raised(w-.34,w-.10,.22,ground-.12,trim)
    # Separate apartment access; not a claim about actual doors.
    dx0=side;dx1=side+entry
    rect(dx0,dx1,.04,2.62,.036,"black")
    rect(dx0+.09,dx1-.09,1.25,2.43,.024,"warmglass")
    rect(dx0+.08,dx1-.08,.16,1.09,.024,shop)
    raised(dx1,dx1+.16,.18,ground-.24,trim)
    start=dx1+.23;end=w-side;pitch=(end-start)/p["shop_bays"]
    for k in range(p["shop_bays"]):
        l=start+k*pitch;r=l+pitch
        rect(l+.07,r-.07,.52,ground-.72,.018,"glass" if k else "warmglass")
        rect(l+.09,r-.09,ground-.98,ground-.90,.012,shop)
        if p["shop_style"]=="traditional":
            rect((l+r)/2-.038,(l+r)/2+.038,.52,ground-.74,.012,shop)
            rect(l+.09,r-.09,1.42,1.49,.012,shop)
        elif p["shop_style"]=="divided":
            rect((l+r)/2-.035,(l+r)/2+.035,.52,ground-.74,.012,shop)
        if p["shop_style"]=="wide":
            rect(l+.13,l+.85,.52,2.25,.010,"black")
            rect(l+.20,l+.78,.65,2.12,.008,"glass")
        raised(l+.02,l+.08,.25,ground-.64,shop)
        raised(r-.08,r-.02,.25,ground-.64,shop)
        rect(l+.04,r-.04,.23,.51,.014,shop)
    raised(start,end,ground-.70,ground-.22,shop)
    raised(.10,w-.10,ground-.19,ground+.045,trim)
    top=h-.42; pitch=(top-ground)/p["stories"]
    for f in range(p["stories"]):
        lo=ground+pitch*f;hi=lo+pitch
        centers=[w*(k+1)/(p["bays"]+1) for k in range(p["bays"])]
        ww=min(1.52 if p["bays"]==2 else 1.17,w/(p["bays"]+1)*.63);wh=min(1.83,pitch*.66)
        bottom=lo+(pitch-wh)*.48;topwin=bottom+wh
        # Wall openings are actual gaps in front panels, with recessed backing.
        rect(0,w,lo,bottom,.06,wall,True);rect(0,w,topwin,hi,.06,wall,True)
        last=0
        for k,u in enumerate(centers):
            l=u-ww/2;r=u+ww/2
            rect(last,l,bottom,topwin,.06,wall,True);last=r
            m.reveal(a,b,l,r,bottom,topwin,.06,.16,trim)
            rect(l,r,bottom,topwin,.16,"black")
            rect(l+.075,r-.075,bottom+.08,topwin-.08,.14,"glass" if (f+k)%4 else "curtain")
            rect(l+.075,r-.075,bottom+wh*.50-.035,bottom+wh*.50+.035,.13,"lightframe")
            rect(l+ww*.50-.025,l+ww*.50+.025,bottom+.08,topwin-.08,.13,"lightframe")
            raised(l-.11,r+.11,bottom-.13,bottom-.035,trim)
            if p["cornice"]=="ornate":
                raised(l-.115,l-.025,bottom-.025,topwin+.09,trim)
                raised(r+.025,r+.115,bottom-.025,topwin+.09,trim)
                raised(l-.15,r+.15,topwin,topwin+.13,trim)
                raised(u-.09,u+.09,topwin+.13,topwin+.23,trim)
            else:raised(l-.08,r+.08,topwin+.03,topwin+.125,trim)
        rect(last,w,bottom,topwin,.06,wall,True)
        if p["cornice"]=="ornate" or f==0:raised(.06,w-.06,lo+.03,lo+.10,trim)
    rect(0,w,h-.42,h,0,wall,True)
    raised(.02,w-.02,h-.38,h-.26,trim)
    raised(.02,w-.02,h-.16,h-.035,shop if p["cornice"]!="ornate" else trim)
    if p["cornice"]=="ornate":
        for i in range(int(w/.47)):
            u=.25+i*.47
            if u+.09<w:raised(u-.075,u+.075,h-.26,h-.16,trim)

def build(b,p,atlas_path,retro=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat=bpy.data.materials.new("les_retro_diffuse_v1" if retro else "les_archetype_atlas_v1");mat.use_nodes=True
    image=bpy.data.images.load(str(atlas_path));image.pack()
    bs=mat.node_tree.nodes.get("Principled BSDF");bs.inputs["Roughness"].default_value=.84
    tx=mat.node_tree.nodes.new("ShaderNodeTexImage");tx.image=image;tx.interpolation="Closest" if retro else "Linear"
    if retro:
        nodes=mat.node_tree.nodes;links=mat.node_tree.links
        vc=nodes.new("ShaderNodeVertexColor");vc.layer_name="BakedLight"
        mult=nodes.new("ShaderNodeMixRGB");mult.blend_type="MULTIPLY";mult.inputs[0].default_value=1
        links.new(tx.outputs["Color"],mult.inputs[1]);links.new(vc.outputs["Color"],mult.inputs[2])
        links.new(mult.outputs[0],nodes.get("Material Output").inputs["Surface"])
    else:mat.node_tree.links.new(tx.outputs["Color"],bs.inputs["Base Color"])
    place=b["placement"];ring=[local(v,place["anchor_en_m"],place["front_bearing_deg"]) for v in b["footprint_en_m"]]
    h=b["dimensions"]["roof_height_m"];front=b["frontage_edges"];m=Mesh(retro)
    for i,a in enumerate(ring):
        j=(i+1)%len(ring);c=ring[j]
        if i in front:continue
        # No invented rear or party-wall windows or fire escapes.
        m.wall(a,c,0,math.dist(a,c),0,h,0,p["wall"],True)
    a=ring[front[0]];c=ring[(front[-1]+1)%len(ring)]
    facade(m,a,c,h,p)
    # All original survey ring vertices retained by cap triangles, including concavity.
    vec=[Vector((x,y,0)) for x,y in ring]
    for tri in tessellate_polygon([vec]):
        points=[vec[t] if isinstance(t,int) else t for t in tri]
        m.face([(v.x,v.y,h) for v in points],"roof")
        m.face([(v.x,v.y,0) for v in reversed(points)],"roof")
    obj=m.object(b["building_id"].replace(":","_")+"_interpretive",mat)
    if retro:
        # Deterministic low-frequency face lighting. Color is multiplied with diffuse
        # texture in an unlit material, no screen-space or PBR shading required.
        cc=obj.data.color_attributes.new(name="BakedLight",type="FLOAT_COLOR",domain="CORNER")
        obj.data.color_attributes.active_color=cc
        light=Vector((-.35,-.75,.58)).normalized()
        for face in obj.data.polygons:
            shade=round((.63+.37*max(0,face.normal.dot(light)))*15)/15
            face.use_smooth=False
            for idx in face.loop_indices:cc.data[idx].color=(shade,shade,shade,1)
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--manifest",type=Path,required=True);parser.add_argument("--out",type=Path,required=True);parser.add_argument("--retro",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    (out/"models").mkdir();(out/"sources").mkdir()
    doc=read(args.manifest)
    if set(PROFILES)!={b["building_id"] for b in doc["buildings"]}:raise ValueError("Expected five unprotected pilot buildings only")
    atlas_path=out/"original_atlas.png";atlas(atlas_path,args.retro)
    atlas_hash=hashlib.sha256(atlas_path.read_bytes()).hexdigest()
    for b in doc["buildings"]:
        if b["fire_escapes"] or b["storefront_slots"]:raise ValueError("Refuse to replace authored features")
        p=PROFILES[b["building_id"]];tri=build(b,p,atlas_path,args.retro)
        model=out/b["asset"]["model"]
        bpy.ops.export_scene.gltf(filepath=str(model),export_format="GLB",export_yup=True,export_apply=True,export_animations=False,export_vertex_color="ACTIVE" if args.retro else "MATERIAL")
        if args.retro:
            result=audit_glb(model)
            if result["errors"]:raise ValueError(result)
        blend=out/"sources"/(model.stem+".blend")
        bpy.ops.wm.save_as_mainfile(filepath=str(blend))
        b["asset"].update(triangle_count=tri,materials=[{"name":"les_retro_diffuse_v1" if args.retro else "les_archetype_atlas_v1","textured":True,"shared_key":"les_atlas_"+atlas_hash[:16]}],sha256=hashlib.sha256(model.read_bytes()).hexdigest(),source_blend="sources/"+blend.name)
        b["archetype"]="narrow_tenement" if p["family"]!="painted_commercial" else "midblock_mixed_use"
        b["x_upstream"].update(release_status="interpretive_archetype_study_unapproved",archetype_status="authored interpretation, not parcel observation",design_profile=p,atlas_sha256=atlas_hash,source_recipe="tools/les_pipeline/archetype_study.py")
    doc["manifest_id"]="orchard_south_retro_study" if args.retro else "orchard_south_interpretive_study"
    doc["generator"].update(name="tools/les_pipeline/archetype_study.py",version="1.0.0")
    doc["x_upstream"]={"production_approved":False,"status":"interpretive architectural study; footprint and height surveyed; facade/shop/escape unknown"}
    if args.retro:
        doc["x_upstream"].update(style_id=STYLE_ID,style_version=STYLE_VERSION,style_status="technical subset; cutout ironwork, weathering and viewport presentation remain separate")
        write(out/"style_audit.json",{"style_id":STYLE_ID,"version":STYLE_VERSION,"buildings":[audit_glb(out/b["asset"]["model"]) for b in doc["buildings"]]})
    write(out/"manifest.json",doc)

if __name__=="__main__":main()
