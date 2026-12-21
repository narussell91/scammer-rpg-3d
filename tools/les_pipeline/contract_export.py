"""Export survey-only pilot assets to downstream LES manifest 0.1.x.

Run with system Python to prepare a manifest; then run in Blender to emit GLBs:
  python tools/les_pipeline/contract_export.py prepare --out /tmp/les-delivery
  blender -b --python-exit-code 1 --python tools/les_pipeline/contract_export.py -- export --out /tmp/les-delivery

No photo-based architecture is claimed. The geometry is a surveyed massing.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from pipeline import ROOT, PILOT, candidate_edges, read, ring_area, write

SOURCE_BASE="3bbf6e970f7403e022870fd5610f5a92730e0211"
FRAME="les-epsg32118-broome-orchard"

def dot(a,b): return a[0]*b[0]+a[1]*b[1]
def sub(a,b): return [a[0]-b[0],a[1]-b[1]]
def unit(a):
    l=math.hypot(*a)
    if l<=0: raise ValueError("Zero-length survey edge")
    return [v/l for v in a]

def ccw(ring):
    r=[list(p) for p in ring]
    if r[0]==r[-1]: r.pop()
    if ring_area(r)<0: r.reverse()
    if len(r)<3 or ring_area(r)<1: raise ValueError("Invalid ring")
    return r

def primary(ring,candidates):
    if not candidates: raise ValueError("No road-facing candidate")
    by={c["edge_index"]:c for c in candidates}
    best=min(candidates,key=lambda c:c["road_distance_m"])
    i=best["edge_index"]; n=len(ring); run=[i]
    tangent=unit(sub(ring[(i+1)%n],ring[i]))
    def eligible(j):
        return j in by and j not in run and by[j]["street"]==best["street"] and dot(unit(sub(ring[(j+1)%n],ring[j])),tangent)>0.999
    while eligible((run[0]-1)%n): run.insert(0,(run[0]-1)%n)
    while eligible((run[-1]+1)%n): run.append((run[-1]+1)%n)
    start,end=ring[run[0]],ring[(run[-1]+1)%n]
    along=unit(sub(end,start)); outward=[along[1],-along[0]]
    anchor=[(a+b)/2 for a,b in zip(start,end)]
    bearing=math.degrees(math.atan2(*outward))%360
    return run,anchor,bearing

def local(p,anchor,bearing):
    b=math.radians(bearing); out=[math.sin(b),math.cos(b)]
    along=[-out[1],out[0]]
    d=sub(p,anchor)
    return [dot(d,along),-dot(d,out)] # Blender X, Y; glTF Z is negative Y

def unproject(easting,northing):
    # Prefer repository pyproj dependency. Fallback matches EPSG:32118's
    # documented Lambert conformal conic 2SP definition (GRS80).
    try:
        from pyproj import Transformer
        return list(Transformer.from_crs("EPSG:32118","EPSG:4326",always_xy=True).transform(easting,northing))
    except ImportError:
        f=1/298.257222101; e=math.sqrt(2*f-f*f)
        def m(phi): return math.cos(phi)/math.sqrt(1-(e*math.sin(phi))**2)
        def t(phi):
            es=e*math.sin(phi)
            return math.tan(math.pi/4-phi/2)/((1-es)/(1+es))**(e/2)
        s1,s2,p0=map(math.radians,(41+2/60,40+40/60,40+10/60))
        n=(math.log(m(s1))-math.log(m(s2)))/(math.log(t(s1))-math.log(t(s2)))
        af=6378137*m(s1)/(n*t(s1)**n)
        rho0=af*t(p0)**n; de=easting-300000; dn=rho0-northing
        tt=(math.hypot(de,dn)/af)**(1/n)
        phi=math.pi/2-2*math.atan(tt)
        for _ in range(8):
            es=e*math.sin(phi)
            phi=math.pi/2-2*math.atan(tt*((1-es)/(1+es))**(e/2))
        return [-74+math.degrees(math.atan2(de,dn)/n),math.degrees(phi)]

def shared_neighbor(a,b,others, own):
    """Near-collinear surveyed neighbor boundaries, not observed wall condition.
    Partial contact conservatively prevents projection along the whole edge.
    """
    tangent=unit(sub(b,a)); normal=[-tangent[1],tangent[0]]
    length=math.dist(a,b); matches=[]
    for bid,ring in others:
        if bid==own: continue
        for p,q in zip(ring,ring[1:]+ring[:1]):
            if math.dist(p,q)<.001: continue
            if abs(dot(unit(sub(q,p)),tangent))<.99: continue
            if max(abs(dot(sub(p,a),normal)),abs(dot(sub(q,a),normal)))>.12: continue
            t1,t2=sorted((dot(sub(p,a),tangent),dot(sub(q,a),tangent)))
            overlap=min(length,t2)-max(0,t1)
            if overlap>.25: matches.append((overlap,bid))
    return max(matches)[1] if matches else None

def prepare(root,bins=PILOT):
    geo=root/"world/geography"
    data=read(geo/"normalized/buildings.geojson"); lines=read(geo/"normalized/centerlines.geojson")["features"]
    origin=read(geo/"WORLD_ORIGIN.json")["origin"]
    source=next(s for s in read(geo/"SOURCE_MANIFEST.json")["sources"] if s["id"]=="buildings")
    protected={x["building_id"] for x in read(geo/"LOCATION_REGISTER.json")["locations"]}
    features=data["features"]
    if data["coordinate_space"]!="local_east_north_meters": raise ValueError("Wrong survey coordinate frame")
    others=[(f["properties"]["building_id"],ccw(f["geometry"]["coordinates"][0])) for f in features
            if f["geometry"]["type"]=="Polygon" and f["properties"]["extrude"]]
    records=[]
    for bin_id in bins:
        bid="bin:"+str(bin_id)
        if bid in protected: raise ValueError("Protected hero/business building "+bid)
        matches=[f for f in features if f["properties"]["building_id"]==bid]
        if len(matches)!=1: raise ValueError("Multipart or missing survey: "+bid)
        f=matches[0]; p=f["properties"]; g=f["geometry"]
        if g["type"]!="Polygon" or len(g["coordinates"])!=1 or not p["extrude"]:
            raise ValueError("Hole/multipart geometry is deferred: "+bid)
        ring=ccw(g["coordinates"][0])
        candidates=candidate_edges(ring,lines)
        fronts,anchor,bearing=primary(ring,candidates)
        bounds=[local(v,anchor,bearing) for v in ring]
        w,d=[max(v[i] for v in bounds)-min(v[i] for v in bounds) for i in (0,1)]
        edges=[]; by={c["edge_index"]:c for c in candidates}
        for i,a in enumerate(ring):
            b=ring[(i+1)%len(ring)]
            neighbor=shared_neighbor(a,b,others,bid)
            e={"index":i,"condition":"exposed","max_projection_m":0}
            if neighbor:
                e.update(condition="party",neighbor_id=neighbor)
                if i in fronts: raise ValueError("Primary frontage also marked party: "+bid)
            elif i in by:
                e.update(condition="street",street_name=by[i]["street"])
            edges.append(e)
        ll=unproject(origin["easting_m"]+anchor[0],origin["northing_m"]+anchor[1])
        ge={"anchor_lonlat":ll}
        if p.get("ground_elevation_ft") is not None: ge["ground_elevation_navd88_ft"]=p["ground_elevation_ft"]
        records.append({
            "building_id":bid,"bbl":p["base_bbl"],"tier":1,"archetype":"exception",
            "geo":ge,"placement":{"anchor_en_m":anchor,"base_elevation_m":0,"front_bearing_deg":bearing},
            "footprint_en_m":ring,"frontage_edges":fronts,"edges":edges,
            "dimensions":{"width_m":w,"depth_m":d,"roof_height_m":p["height_m"],"rooftop_allowance_m":0},
            "fire_escape_status":"unknown","fire_escapes":[],"storefront_slots":[],
            "asset":{"model":f"models/bin_{bin_id}.glb","origin":"frontage_midpoint_ground","front":"+Z",
                     "triangle_count":1,"materials":[{"name":"les_survey_massing","textured":False,"shared_key":"les_survey_massing"}]},
            "collision":{"mode":"footprint_extrusion"},"confidence":{"footprint":"high","height":"high" if p["height_method"]=="nyc_height_roof_feet" else "low","facade":"unknown","storefront":"unknown"},
            "reference_ids":["nyc_footprints_20261213"],"verification_status":"generated",
            "x_upstream":{"release_status":"survey_massing_only_unapproved","doitt_id":p["doitt_id"],
                "height_method":p["height_method"],"construction_year":p["construction_year"],
                "archetype_status":"unclassified; exception is schema-required placeholder, not an observed style",
                "edge_status":"geometry/road inferred; zero projection on every edge until visually reviewed",
                "facade_candidates":candidates}
        })
    return {"schema":"les-building-manifest","schema_version":"0.1.0","manifest_id":"orchard_south_survey_pilot","synthetic":False,
            "generator":{"name":"tools/les_pipeline/contract_export.py","version":"1.0.0","source_commit":SOURCE_BASE},
            "frame":{"frame_id":FRAME,"crs_epsg":"EPSG:32118","origin_easting_m":origin["easting_m"],"origin_northing_m":origin["northing_m"]},
            "references":[{"ref_id":"nyc_footprints_20261213","kind":"open_data","source":source["page"],"license":source["license"],
                           "retrieved_at":source["retrieved_at"][:10],"used_for":["footprint","height","identity"],
                           "note":"City of New York, Office of Technology and Innovation; normalized survey from repository. Road-facing edges inferred from existing city centerlines; no photo observations."}],
            "buildings":records,"x_upstream":{"production_approved":False,"status":"geometry_only; no reference-verified facades"}}

def export(out):
    import bpy
    from blender_generate import shell, mat
    doc=read(out/"manifest.json")
    for b in doc["buildings"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        pos=b["placement"]; g=b["dimensions"]
        ring=[local(v,pos["anchor_en_m"],pos["front_bearing_deg"]) for v in b["footprint_en_m"]]
        s={"asset_id":b["building_id"].replace(":","_"),"geometry":{"local_footprint_east_north_m":ring,"height_m":g["roof_height_m"]}}
        neutral=mat("les_survey_massing",(.47,.46,.43))
        # One material and one mesh per survey-only building.
        o=shell(s,neutral,neutral)
        for poly in o.data.polygons: poly.material_index=0
        o.data.materials.pop(index=1)
        o.data.calc_loop_triangles()
        model=out/b["asset"]["model"];model.parent.mkdir(parents=True,exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=str(model),export_format="GLB",export_yup=True,export_apply=True,export_animations=False)
        blend=out/"sources"/(model.stem+".blend");blend.parent.mkdir(parents=True,exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(blend))
        b["asset"].update(triangle_count=len(o.data.loop_triangles),sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                         source_blend=f"sources/{blend.name}")
    write(out/"manifest.json",doc)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=["prepare","export"])
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--repo",type=Path,default=ROOT)
    p.add_argument("--bins",nargs="+",default=PILOT)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    if args.mode=="prepare": write(args.out/"manifest.json",prepare(args.repo,args.bins))
    else: export(args.out)

if __name__=="__main__":main()
