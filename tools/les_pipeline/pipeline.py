"""Offline building preparation and opt-in KartaView metadata discovery.
No imagery is automatically approved, downloaded, or sent to a model.
"""
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PILOT = ("1005273", "1005272", "1005271", "1005270", "1005269")
SOURCE = "https://data.cityofnewyork.us/City-Government/Building-Footprints/5zhs-2jue"
KARTA = "https://api.kartaview.org/2.0/photo/"
KARTA_TERMS = "https://kartaview.org/terms"
SCHEMA_VERSION = "0.1-draft"
ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads(Path(path).read_text())


def write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def mean(points):
    return [sum(p[k] for p in points) / len(points) for k in (0, 1)]


def segment_nearest(p, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    t = max(0, min(1, ((p[0]-a[0])*dx + (p[1]-a[1])*dy) / max(dx*dx+dy*dy, 1e-12)))
    return [a[0]+t*dx, a[1]+t*dy]


def ring_area(ring):
    # Translate first to avoid cancellation for longitude/latitude.
    x0, y0 = ring[0]
    return sum((a[0]-x0)*(b[1]-y0)-(b[0]-x0)*(a[1]-y0)
               for a,b in zip(ring,ring[1:]+ring[:1]))/2


def candidate_edges(ring, centerlines):
    """Candidates from road alignment only, not verified facades."""
    area = ring_area(ring)
    results = []
    for i, (a,b) in enumerate(zip(ring, ring[1:]+ring[:1])):
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=math.hypot(dx,dy)
        if length < 2: continue
        normal=[dy/length,-dx/length] if area>0 else [-dy/length,dx/length]
        p=mean([a,b])
        best=None
        for f in centerlines:
            if f["geometry"]["type"] != "LineString": continue
            line=f["geometry"]["coordinates"]
            for c,d in zip(line,line[1:]):
                nearest=segment_nearest(p,c,d)
                delta=[nearest[k]-p[k] for k in (0,1)]
                distance=math.hypot(*delta)
                if not 1 < distance < 14: continue
                alignment=sum(normal[k]*delta[k] for k in (0,1))/distance
                if alignment < 0.85: continue
                if best is None or distance < best["road_distance_m"]:
                    best={"edge_index":i,"street":f["properties"]["full_street_name"],
                          "road_distance_m":round(distance,3),"width_m":round(length,3),
                          "status":"candidate_only"}
        if best: results.append(best)
    return sorted(results,key=lambda r:r["road_distance_m"])


def prepare(root, bins=PILOT):
    geo=root/"world/geography"
    normalized=read(geo/"normalized/buildings.geojson")
    if normalized["coordinate_space"]!="local_east_north_meters":
        raise ValueError("Unexpected coordinate space")
    raw=read(geo/"raw/buildings.geojson")["features"]
    lines=read(geo/"normalized/centerlines.geojson")["features"]
    origin=read(geo/"WORLD_ORIGIN.json")
    source=next(s for s in read(geo/"SOURCE_MANIFEST.json")["sources"] if s["id"]=="buildings")
    protected={x["building_id"] for x in read(geo/"LOCATION_REGISTER.json")["locations"]}
    records=[]
    for bin_id in bins:
        bid="bin:"+str(bin_id)
        if bid in protected: raise ValueError(f"Protected hero/business building: {bid}")
        features=[f for f in normalized["features"] if f["properties"]["building_id"]==bid]
        if len(features)!=1: raise ValueError(f"{bid}: multipart/absent geometry requires manual handling")
        f=features[0]; props=f["properties"]; geom=f["geometry"]
        if geom["type"]!="Polygon" or len(geom["coordinates"])!=1 or not props["extrude"]:
            raise ValueError(f"{bid}: unsupported non-simple polygon")
        ring=geom["coordinates"][0][:-1]
        if len(ring)<3 or abs(ring_area(ring))<1 or props["height_m"]<=0:
            raise ValueError(f"{bid}: invalid geometry")
        anchor=mean(ring)
        raws=[r for r in raw if str(r["properties"]["doitt_id"])==str(props["doitt_id"])]
        if len(raws)!=1: raise ValueError(f"{bid}: ambiguous WGS84 match")
        rg=raws[0]["geometry"]
        if rg["type"]=="MultiPolygon" and len(rg["coordinates"])==1:
            ll=rg["coordinates"][0][0][:-1]
        elif rg["type"]=="Polygon": ll=rg["coordinates"][0][:-1]
        else: raise ValueError(f"{bid}: unsupported raw geometry")
        lon,lat=mean(ll)
        records.append({
            "schema_version":SCHEMA_VERSION,"building_id":bid,"asset_id":"nyc_bin_"+str(bin_id),
            "geometry":{"crs":origin["crs_epsg"],"world_origin":origin["origin"],
                "godot_position_m":[anchor[0],props["base_y_m"],-anchor[1]],
                "local_footprint_east_north_m":[[p[0]-anchor[0],p[1]-anchor[1]] for p in ring],
                "height_m":props["height_m"],"height_method":props["height_method"],
                "base_method":props["base_method"],"footprint_area_m2":props["footprint_area_m2"]},
            "geography":{"bin":str(bin_id),"doitt_id":props["doitt_id"],"bbl":props["base_bbl"],
                "construction_year":props["construction_year"],"search_point_wgs84":[lon,lat]},
            "provenance":{"source_url":SOURCE,"retrieved_at":source["retrieved_at"],
                "license":source["license"],"attribution":"City of New York, Office of Technology and Innovation",
                "repository_path":"world/geography/normalized/buildings.geojson"},
            "facade_candidates":candidate_edges(ring,lines),"references":[],
            "architecture":{"status":"unobserved","archetype":None,"facades":[]},
            "release_status":"massing_only_unapproved"
        })
    return records


def distance_bearing(lon1,lat1,lon2,lat2):
    x=math.radians(lon2-lon1)*math.cos(math.radians((lat1+lat2)/2))
    y=math.radians(lat2-lat1)
    return 6371008.8*math.hypot(x,y), math.degrees(math.atan2(x,y))%360


def rank_photos(rows, search_point, radius=100):
    results=[]
    for row in rows:
        try:
            lon,lat=float(row["lng"]),float(row["lat"])
            if row.get("visibility")!="public" or row.get("status")!="active": continue
            distance,bearing=distance_bearing(lon,lat,*search_point)
            if distance>radius: continue
            sphere=row.get("projection")=="SPHERE"
            heading=float(row["heading"]) if row.get("heading") not in (None,"") else None
            delta=abs((bearing-heading+180)%360-180) if heading is not None else None
            # Direction is a heuristic only; planar FOV may be unknown.
            if not sphere and delta is not None and delta>65: continue
            if not sphere and delta is None: continue
            pid=str(row["id"])
            results.append({
                "provider":"kartaview","photo_id":pid,"sequence_id":str(row.get("sequenceId","")),
                "source_url":f"{KARTA}{pid}","image_url":row.get("imageProcUrl") or row.get("fileurlProc"),
                "captured_at":row.get("shotDate"),"camera_wgs84":[lon,lat],"projection":row.get("projection"),
                "heading_deg":heading,"distance_m":round(distance,2),"bearing_to_building_deg":round(bearing,2),
                "heading_error_deg":None if sphere or delta is None else round(delta,2),
                "license":"CC-BY-SA-4.0","license_url":"https://creativecommons.org/licenses/by-sa/4.0/",
                "terms_url":KARTA_TERMS,"attribution":"Grab and KartaView contributors; individual contributor pending",
                "review_status":"candidate_not_visually_verified","release_status":"blocked_pending_attribution_and_review"
            })
        except (ValueError,KeyError,TypeError): continue
    return sorted(results,key=lambda r:(r["distance_m"]+(r["heading_error_deg"] or 0)*0.7, r["photo_id"]))


def query_karta(point,radius=100):
    query=urlencode({"lat":point[1],"lng":point[0],"radius":radius,"itemsPerPage":100,"page":1})
    with urlopen(Request(KARTA+"?"+query,headers={"User-Agent":"ScammerLES-pilot/0.1"}),timeout=20) as response:
        payload=json.load(response)
    status=payload.get("status",{})
    if int(status.get("httpCode",0))!=200: raise ValueError(f"KartaView status: {status}")
    result=payload["result"]
    if not isinstance(result["data"],list): raise ValueError("Unknown KartaView response")
    return result["data"], bool(result.get("hasMoreData"))


def discover(records,radius):
    reports=[]
    for b in records:
        pt=b["geography"]["search_point_wgs84"]
        try:
            rows,more=query_karta(pt,radius)
            candidates=rank_photos(rows,pt,radius)
            reports.append({"building_id":b["building_id"],"api_results":len(rows),
                "truncated":more,"candidates":candidates,"status":"needs_visual_review" if candidates else "no_ranked_candidates"})
        except (OSError,ValueError,KeyError) as exc:
            reports.append({"building_id":b["building_id"],"status":"provider_error","error":str(exc),"candidates":[]})
    return {"provider":"kartaview","retrieved_at":datetime.now(timezone.utc).isoformat(),
            "radius_m":radius,"coverage_verified":False,"buildings":reports}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repo",type=Path,default=ROOT)
    cli.add_argument("--out",type=Path,required=True)
    cli.add_argument("--bins",nargs="+",default=PILOT)
    cli.add_argument("--discover",action="store_true",help="Perform public metadata requests only")
    cli.add_argument("--radius",type=int,default=100,choices=range(20,201),metavar="20..200")
    args=cli.parse_args()
    buildings=prepare(args.repo,args.bins)
    write(args.out/"building_specs.json",buildings)
    if args.discover:
        write(args.out/"imagery_candidates.json",discover(buildings,args.radius))
    print(f"Prepared {len(buildings)} building specifications in {args.out}")


if __name__=="__main__":
    main()
