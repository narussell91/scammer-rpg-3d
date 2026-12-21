"""Inspect Orchard near-street coverage without treating compass as visibility."""
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from mapillary_probe import primary_targets,bbox_for,fetch,point,direction,angle_delta,NoRedirect,time_string,finite

def mapillary():
    targets=primary_targets(json.loads(Path("tools/les_pipeline/contract_pilot/manifest.json").read_text()))
    rows,truncated=fetch(bbox_for(targets),os.environ["MAPILLARY_ACCESS_TOKEN"])
    output={}
    for t in targets:
        close=[]
        for r in rows:
            p,_=point(r)
            if p is None: continue
            d,b=direction(t["anchor_lonlat"],p)
            if d>25: continue
            close.append({"id":str(r.get("id")),"distance_m":round(d,1),"off_front_deg":round(angle_delta(b,t["front_bearing_deg"]),1),
                "pano":r.get("is_pano"),"date":time_string(r.get("captured_at")),"heading":r.get("computed_compass_angle",r.get("compass_angle"))})
        output[t["building_id"]]=sorted(close,key=lambda x:x["distance_m"])
    return {"truncated":truncated,"nearby_unfiltered":output}

def karta():
    lat,lon=40.71784,-73.9904
    url="https://api.kartaview.org/2.0/photo/?"+urlencode({"lat":lat,"lng":lon,"zoomLevel":18,"radius":60,"join":"sequence"})
    try:
        with build_opener(NoRedirect()).open(Request(url,headers={"Accept":"application/json"}),timeout=25) as r:
            raw=r.read(2*1024*1024+1)
        if len(raw)>2*1024*1024: return {"error":"response too large"}
        obj=json.loads(raw)
        # Keep metadata geometry/IDs only; do not emit contributor data, signed URLs or full provider responses.
        found=[]
        def walk(v):
            if isinstance(v,dict):
                la=v.get("lat",v.get("latitude")); lo=v.get("lng",v.get("longitude"))
                try:
                    d,_=direction([lon,lat],[float(lo),float(la)])
                    if d<=100: found.append({"id":str(v.get("id","")),"lat":float(la),"lon":float(lo),"distance_m":round(d,1)})
                except (ValueError,TypeError): pass
                for x in v.values(): walk(x)
            elif isinstance(v,list):
                for x in v: walk(x)
        walk(obj)
        return {"status":obj.get("status",{}).get("apiCode") if isinstance(obj,dict) and isinstance(obj.get("status"),dict) else None,
                "nearby":sorted(found,key=lambda x:x["distance_m"])[:30]}
    except Exception: return {"error":"request or response failed"}

if __name__=="__main__":
    mode=os.environ.get("COVERAGE_PROVIDER","")
    if mode=="mapillary": print(json.dumps(mapillary(),indent=2))
    elif mode=="kartaview": print(json.dumps(karta(),indent=2))
    else: raise SystemExit("Unknown provider")
