"""Bounded anonymous KartaView reference discovery for the Orchard pilot.
Photos are candidates for archetype research, NOT exact facade evidence or model-upload approval.
"""
import argparse
import base64
import hashlib
import json
import math
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from mapillary_probe import NoRedirect, direction, angle_delta

API = "https://api.kartaview.org/2.0/"
LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
TERMS = "https://kartaview.org/terms"
MAX_JSON = 8*1024*1024
MAX_IMAGE = 10*1024*1024
MAX_REQUESTS = 54
MAX_PHOTOS = 5
SAMPLES = [(40.71812820,-73.99024200),(40.71784,-73.9904),(40.71765,-73.99047)]
OPENER = build_opener(NoRedirect)

class AdapterError(Exception): pass

def number(v):
    try:
        x=float(v)
        return x if math.isfinite(x) else None
    except (ValueError,TypeError): return None

def ident(v):
    return str(v) if re.fullmatch(r"[0-9]{1,30}",str(v)) else None

def photo_rows(obj):
    """Read only documented result.data, never nested sequence/user IDs."""
    if not isinstance(obj,dict) or obj.get("status",{}).get("apiCode") not in (600,"600"):
        raise AdapterError("API returned non-success status")
    v=obj.get("result",{}).get("data")
    if isinstance(v,dict): return [v]
    if isinstance(v,list): return [x for x in v if isinstance(x,dict)]
    raise AdapterError("Unexpected result.data shape")

def normalize(row):
    pid=ident(row.get("id")); lat=number(row.get("lat")); lon=number(row.get("lng"))
    if not pid or lat is None or lon is None or abs(lat)>90 or abs(lon)>180: return None
    if row.get("visibility") not in (None,"public") or row.get("status") not in (None,"active"): return None
    seq=row.get("sequence") if isinstance(row.get("sequence"),dict) else {}
    sid=ident(row.get("sequenceId") or seq.get("id"))
    if not sid: return None
    idx=number(row.get("sequenceIndex"))
    if idx is None or idx<0 or idx!=int(idx): return None
    creator=row.get("username") or row.get("userName") or seq.get("username") or seq.get("userName")
    uid=ident(row.get("userId") or seq.get("userId"))
    return {"id":pid,"sequence_id":sid,"sequence_index":int(idx),"position":[lon,lat],
            "heading":number(row.get("heading")),"captured_at":row.get("shotDate"),
            "creator":creator if isinstance(creator,str) and creator.strip() else None,
            "creator_id":uid,"processed":row.get("autoImgProcessingResult"),
            "source_url":f"https://kartaview.org/details/{sid}/{int(idx)}"}

def cdn_allowed(url):
    if not isinstance(url,str): return False
    try:
        p=urlsplit(url); host=p.hostname or ""
        if p.scheme!="https" or p.username or p.password or p.port not in (None,443): return False
        if any(host==x or host.endswith("."+x) for x in ("kartaview.org","openstreetcam.org")): return True
        if host=="storage.googleapis.com":
            return p.path.split("/")[1].lower().startswith(("kartaview","openstreetcam","osc-"))
        if host.endswith(".storage.googleapis.com"):
            return host.split(".")[0].lower().startswith(("kartaview","openstreetcam","osc-"))
        if host.endswith(".amazonaws.com"):
            return host.split(".")[0].lower().startswith(("kartaview","openstreetcam","osc-"))
        return False
    except (ValueError,IndexError): return False

def delivery_url(url):
    """Use the provider's public CDN route for public legacy photo renditions.

    Never forward arbitrary hosts, paths, credentials, or signed URLs to the
    image proxy. This transformation is restricted to API-returned photos.
    """
    if not cdn_allowed(url):
        raise AdapterError("Unapproved image URL")
    p=urlsplit(url)
    if re.fullmatch(r"storage\d*\.openstreetcam\.org",p.hostname or ""):
        if p.query or p.fragment or p.netloc!=p.hostname or not re.fullmatch(r"/files/photo/[A-Za-z0-9_./-]+\.jpe?g",p.path,re.I) or ".." in p.path.split("/"):
            raise AdapterError("Unexpected legacy photo path")
        return "https://cdn.kartaview.org/insecure/"+base64.urlsafe_b64encode(url.encode("ascii")).decode("ascii")
    return url

class CDNRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not cdn_allowed(newurl):
            raise AdapterError("CDN redirect target not approved")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

CDN_OPENER=build_opener(CDNRedirect)

class Client:
    def __init__(self): self.calls=0
    def request(self,url,cap,image=False):
        if self.calls>=MAX_REQUESTS: raise AdapterError("Request budget exhausted")
        self.calls+=1
        try:
            with (CDN_OPENER if image else OPENER).open(Request(url,headers={"User-Agent":"LES-architecture-pilot/1.0","Accept":"image/jpeg,image/*" if image else "application/json"}),timeout=12) as r:
                data=r.read(cap+1)
        except HTTPError as e: raise AdapterError(f"HTTP {e.code}") from None
        except AdapterError: raise
        except (URLError,TimeoutError,OSError): raise AdapterError("Network request failed") from None
        if len(data)>cap: raise AdapterError("Response exceeds byte budget")
        return data
    def api(self,path,params=None):
        url=API+path+("?" + urlencode(params) if params else "")
        try: return photo_rows(json.loads(self.request(url,MAX_JSON)))
        except (ValueError,TypeError,AttributeError): raise AdapterError("Invalid API payload") from None

def nearest(record,targets):
    return min(direction(t["geo"]["anchor_lonlat"],record["position"])[0] for t in targets)

def select(rows,targets):
    """Prefer close frames, retain variety; heading is not a facade proof."""
    usable=[r for r in rows if nearest(r,targets)<=35]
    chosen=[]; used=set()
    for t in targets:
        ll=t["geo"]["anchor_lonlat"]
        candidates=sorted(usable,key=lambda r:(direction(ll,r["position"])[0],r["id"]))
        for r in candidates[:2]:
            if r["id"] not in used:
                chosen.append(r);used.add(r["id"])
    # A nearest frame per target, then geographically spread extras.
    for r in sorted(usable,key=lambda r:(nearest(r,targets),r["id"])):
        if r["id"] not in used:
            chosen.append(r);used.add(r["id"])
    return chosen[:MAX_PHOTOS]

def acquire(client,record,row,out):
    if record.get("processed") not in ("BLURRED",None):
        raise AdapterError("Provider processing result not approved for download")
    # Prefer explicitly processed rendition; never knowingly download raw/unblurred photos.
    urls=list(dict.fromkeys(row.get(k) for k in ("fileurlProc","fileUrlProc","fileurlTh","fileUrlTh","fileurlLTh") if isinstance(row.get(k),str)))
    if not urls: raise AdapterError("No image URL in response")
    who=record.get("creator") or ("KartaView contributor ID "+record["creator_id"] if record.get("creator_id") else None)
    if not who: raise AdapterError("Missing creator attribution")
    issues=[]
    data=None
    for url in dict.fromkeys(urls):
        host=urlsplit(url).hostname or "unknown"
        if not cdn_allowed(url):
            issues.append(f"{host}: unapproved host or scheme")
            continue
        try:
            delivery=delivery_url(url)
            candidate=client.request(delivery,MAX_IMAGE,image=True)
            if not candidate.startswith(b"\xff\xd8\xff"):
                raise AdapterError("Expected JPEG")
            data=candidate
            break
        except AdapterError as e: issues.append(f"{host} via KartaView delivery: {e}")
    if data is None: raise AdapterError("; ".join(issues))
    filename="kartaview_"+record["id"]+".jpg"
    (out/filename).write_bytes(data)
    return {**record,"provider":"kartaview","filename":filename,"sha256":hashlib.sha256(data).hexdigest(),
            "license":"CC BY-SA 4.0","license_url":LICENSE,"terms_url":TERMS,
            "attribution":f"{who}, Grab / KartaView contributors; CC BY-SA 4.0",
            "review_status":"needs_visual_review","model_upload_approved":False,
            "intended_use":"archetype_research_only","modifications":"None; provider rendition","delivery_host":urlsplit(delivery).hostname}

def run(out,manifest):
    out.mkdir(parents=True,exist_ok=False)
    targets=json.loads(manifest.read_text())["buildings"]
    if not 1<=len(targets)<=10: raise AdapterError("Expected pilot manifest of 1–10 buildings")
    c=Client(); records={}; errors=[]; raw={}
    def collect(rows):
        for row in rows:
            r=normalize(row)
            if r:
                old=records.get(r["id"],{})
                records[r["id"]]={**r,"creator":r["creator"] or old.get("creator"),"creator_id":r["creator_id"] or old.get("creator_id")}
                raw[r["id"]]={**raw.get(r["id"],{}),**row}
    for lat,lon in SAMPLES:
        try: collect(c.api("photo/",{"lat":lat,"lng":lon,"zoomLevel":18,"radius":60,"join":"sequence"}))
        except AdapterError as e: errors.append({"phase":"nearby","error":str(e)})
    seeds=sorted(records.values(),key=lambda r:nearest(r,targets))
    # Nearby endpoint may return representative frames of a longer track; page around those indices.
    pages=set()
    for s in seeds:
        if nearest(s,targets)>60: continue
        base=s["sequence_index"]//50+1
        for p in (base,max(1,base-1),base+1):
            if (s["sequence_id"],p) in pages or len(pages)>=9: continue
            pages.add((s["sequence_id"],p))
            try: collect(c.api("photo/",{"sequenceId":s["sequence_id"],"page":p,"itemsPerPage":50}))
            except AdapterError as e: errors.append({"phase":"sequence_page","sequence_id":s["sequence_id"],"page":p,"error":str(e)})
    selected=select(list(records.values()),targets)
    refs=[]
    for s in selected:
        try:
            detail=c.api("photo/"+s["id"])
            if detail and ident(detail[0].get("id"))==s["id"]: collect(detail)
        except AdapterError as e: errors.append({"phase":"detail","id":s["id"],"error":str(e)})
        r=records[s["id"]]
        if not r.get("creator_id") and not r.get("creator"):
            try:
                seq=c.api("sequence/"+r["sequence_id"])
                if seq and ident(seq[0].get("id"))==r["sequence_id"]:
                    r["creator_id"]=ident(seq[0].get("userId"))
                    name=seq[0].get("username")
                    if isinstance(name,str) and name.strip(): r["creator"]=name
            except AdapterError: pass
        try:
            refs.append(acquire(c,r,raw[r["id"]],out))
            print("Retrieved attributed KartaView candidate",r["id"])
        except AdapterError as e:
            errors.append({"phase":"image","id":r["id"],"error":str(e)})
    doc={"provider":"kartaview","requests":c.calls,"nearby_seed_count":len(seeds),"sequence_pages":len(pages),
         "candidate_count":len(records),"within_35m":sum(nearest(x,targets)<=35 for x in records.values()),
         "selected":selected,"references":refs,"errors":errors,"model_calls":0}
    (out/"references.json").write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n")
    (out/"ATTRIBUTION.md").write_text("# Candidate photographs\n\n"+"\n".join(
        f"- [{r['filename']}]({r['source_url']}) — {r['attribution']}; {LICENSE}" for r in refs)+"\n")
    print(json.dumps({k:doc[k] for k in ("requests","nearby_seed_count","sequence_pages","candidate_count","within_35m","errors","model_calls")},indent=2))
    print(f"Downloaded {len(refs)} attributed candidate photographs; none approved.")
    if not refs: print("::warning::No candidate image files retrieved; generation remains blocked")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    a=p.parse_args();run(a.out,a.manifest)
