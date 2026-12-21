"""Bounded metadata-only discovery of candidate facade references.

Does not download images, upload to an LLM, approve imagery, or follow paging
URLs. Use MAPILLARY_ACCESS_TOKEN from environment; never put it in a URL/log.
"""
import argparse
import datetime as dt
import json
import math
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

API="https://graph.mapillary.com/images"
FIELDS="id,geometry,computed_geometry,compass_angle,computed_compass_angle,captured_at,is_pano"
LIMIT=2000
MAX_RESPONSE=8*1024*1024
R=6371008.8
LICENSE_URL="https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data"


class ProbeError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        # Never forward Authorization to a redirected host.
        return None


def finite(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)


def point(row):
    for key in ("computed_geometry","geometry"):
        g=row.get(key)
        if not isinstance(g,dict) or g.get("type")!="Point":
            continue
        p=g.get("coordinates")
        if isinstance(p,list) and len(p)==2 and all(finite(v) for v in p) and -180<=p[0]<=180 and -90<=p[1]<=90:
            return p,key
    return None,None


def angle_delta(a,b):
    return abs((a-b+180)%360-180)


def direction(a,b):
    """Approximate local metric camera-to-target vector; only used within 60m."""
    e=R*math.radians(b[0]-a[0])*math.cos(math.radians((a[1]+b[1])/2))
    n=R*math.radians(b[1]-a[1])
    return math.hypot(e,n),math.degrees(math.atan2(e,n))%360


def time_string(ms):
    if not finite(ms): return None
    try: return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).isoformat()
    except (OSError,ValueError,OverflowError): return None


def primary_targets(manifest):
    if manifest.get("synthetic") is not False or manifest.get("frame",{}).get("crs_epsg")!="EPSG:32118":
        raise ProbeError("Expected real surveyed pilot manifest")
    targets=[]
    for b in manifest["buildings"]:
        lon,lat=b["geo"]["anchor_lonlat"]
        bearing=b["placement"]["front_bearing_deg"]
        if not all(finite(v) for v in (lon,lat,bearing)):
            raise ProbeError("Invalid survey target")
        targets.append({"building_id":b["building_id"],"anchor_lonlat":[lon,lat],"front_bearing_deg":bearing})
    if not 1<=len(targets)<=10: raise ProbeError("Pilot limited to 1–10 buildings")
    return targets


def bbox_for(targets,pad_m=60):
    lons,lats=zip(*(t["anchor_lonlat"] for t in targets))
    lat_pad=math.degrees(pad_m/R)
    lon_pad=lat_pad/math.cos(math.radians(max(abs(x) for x in lats)+lat_pad))
    bbox=[min(lons)-lon_pad,min(lats)-lat_pad,max(lons)+lon_pad,max(lats)+lat_pad]
    if (bbox[2]-bbox[0])*(bbox[3]-bbox[1])>=0.0001:
        raise ProbeError("Pilot bbox exceeds deliberately narrow request limit")
    return bbox


def fetch(bbox,token,opener=None):
    if not token or any(c.isspace() for c in token): raise ProbeError("MAPILLARY_ACCESS_TOKEN missing or malformed")
    params=urlencode({"bbox":",".join(f"{v:.8f}" for v in bbox),"fields":FIELDS,"limit":LIMIT})
    req=Request(API+"?"+params,headers={"Authorization":"OAuth "+token,"Accept":"application/json","User-Agent":"ScammerLES-pilot/1.0"})
    try:
        with (opener or build_opener(NoRedirect())).open(req,timeout=30) as response:
            raw=response.read(MAX_RESPONSE+1)
    except HTTPError as e:
        # Provider body and URLs may contain credentials; never log them.
        raise ProbeError(f"Mapillary returned HTTP {e.code}") from None
    except (URLError,TimeoutError,OSError,ValueError):
        raise ProbeError("Mapillary connection failed") from None
    if len(raw)>MAX_RESPONSE: raise ProbeError("Mapillary response exceeds bounded size")
    try: payload=json.loads(raw)
    except (ValueError,UnicodeError): raise ProbeError("Mapillary returned invalid JSON") from None
    if not isinstance(payload,dict) or "error" in payload or not isinstance(payload.get("data"),list):
        raise ProbeError("Mapillary returned unexpected data rather than an image list")
    if len(payload["data"])>LIMIT: raise ProbeError("Mapillary returned more than the requested limit")
    return payload["data"],len(payload["data"])>=LIMIT or bool(payload.get("paging",{}).get("next") if isinstance(payload.get("paging"),dict) else False)


def rank(rows,target,radius=60):
    candidates={}
    origin=target["anchor_lonlat"]
    for row in rows:
        if not isinstance(row,dict): continue
        pid=str(row.get("id",""))
        if not re.fullmatch(r"[0-9]{1,30}",pid): continue
        p,geo_source=point(row)
        if p is None: continue
        distance,out_bearing=direction(origin,p)
        if not 2<=distance<=radius: continue
        view_angle=angle_delta(out_bearing,target["front_bearing_deg"])
        if view_angle>65: continue # camera is behind the facade or nearly sideways
        pano=row.get("is_pano") is True
        heading=row.get("computed_compass_angle")
        heading_source="computed_compass_angle"
        if not finite(heading):
            heading=row.get("compass_angle");heading_source="compass_angle"
        if not finite(heading): heading=None;heading_source=None
        _,toward=direction(p,origin)
        heading_error=None if pano or heading is None else angle_delta(toward,heading)
        if not pano and (heading_error is None or heading_error>65): continue
        # Favor close, face-on, camera-facing candidates; not a visibility score.
        score=distance+view_angle*.40+(heading_error or 0)*.35+(0 if pano else 3)
        record={"image_id":pid,"source_url":"https://www.mapillary.com/app/?pKey="+pid,
                "distance_m":round(distance,2),"off_front_normal_deg":round(view_angle,2),
                "heading_error_deg":None if heading_error is None else round(heading_error,2),
                "is_pano":pano,"captured_at":time_string(row.get("captured_at")),
                "geometry_source":geo_source,"heading_source":heading_source,
                "rank_score":round(score,2),"status":"candidate_not_visually_verified"}
        if pid not in candidates or record["rank_score"]<candidates[pid]["rank_score"]: candidates[pid]=record
    return sorted(candidates.values(),key=lambda x:(x["rank_score"],x["image_id"]))


def report(targets,rows,incomplete,bbox):
    results=[]
    for t in targets:
        ranked=rank(rows,t)
        results.append({"building_id":t["building_id"],"front_bearing_deg":t["front_bearing_deg"],
                        "candidate_count":len(ranked),"close_candidates_within_25m":sum(r["distance_m"]<=25 for r in ranked),
                        "candidates":ranked[:8],"status":"needs_visual_review" if ranked else "no_ranked_candidates"})
    return {"provider":"mapillary","retrieved_at":dt.datetime.now(dt.timezone.utc).isoformat(),
            "mode":"metadata_only","raw_result_count":len(rows),"possibly_truncated":incomplete,"bbox_wgs84":bbox,
            "coverage_verified":False,"photos_downloaded":0,"model_calls":0,"license_info":LICENSE_URL,
            "release_status":"blocked_pending_visual_and_license_review","buildings":results}


def summary(doc):
    lines=["## LES Mapillary coverage probe","",
           f"Metadata rows: **{doc['raw_result_count']}**; possible result cap: **{doc['possibly_truncated']}**.",
           "No photographs downloaded. No Gemini calls. Visibility is not verified.","",
           "| Building | Ranked candidates | Within 25 m | Best candidate | Date |",
           "|---|---:|---:|---|---|"]
    for b in doc["buildings"]:
        c=b["candidates"][0] if b["candidates"] else None
        link=f"[{c['image_id']}]({c['source_url']}) ({c['distance_m']} m)" if c else "None"
        date=c["captured_at"][:10] if c and c["captured_at"] else "Unknown"
        lines.append(f"| {b['building_id']} | {b['candidate_count']} | {b['close_candidates_within_25m']} | {link} | {date} |")
    lines+=["","Candidate links are for manual verification; these are not approved references."]
    return "\n".join(lines)+"\n"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    try:
        targets=primary_targets(json.loads(args.manifest.read_text()))
        bbox=bbox_for(targets)
        rows,incomplete=fetch(bbox,os.getenv("MAPILLARY_ACCESS_TOKEN",""))
        doc=report(targets,rows,incomplete,bbox)
        args.out.mkdir(parents=True,exist_ok=True)
        (args.out/"mapillary_coverage.json").write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n")
        msg=summary(doc)
        (args.out/"summary.md").write_text(msg)
        print(msg)
        if os.getenv("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f: f.write(msg)
    except ProbeError as e:
        print(str(e),file=sys.stderr);return 1
    return 0

if __name__=="__main__": raise SystemExit(main())
