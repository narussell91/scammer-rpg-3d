"""Fetch a bounded set of attributed pilot references; never calls a model."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener
from mapillary_probe import NoRedirect, ProbeError, time_string, LICENSE_URL

# Exact deduplicated top-three candidates of the approved metadata pilot.
CANDIDATES = {
    "1005273": ["591064305441818","477539477000424","795477918040434"],
    "1005272": ["591064305441818","795477918040434","477539477000424"],
    "1005271": ["795477918040434","3011359509093868","1647696893301660"],
    "1005270": ["3011359509093868","795477918040434","1647696893301660"],
    "1005269": ["240947551116514","3011359509093868","1647696893301660"],
}
MAX_IMAGE = 12 * 1024 * 1024
OPENER = build_opener(NoRedirect)

def request(url, cap, headers=None):
    try:
        with OPENER.open(Request(url, headers=headers or {}), timeout=25) as r:
            data = r.read(cap + 1)
        if len(data) > cap:
            raise ProbeError("Response exceeds limit")
        return data
    except Exception:
        # Signed URLs and credentials must never reach logs.
        raise ProbeError("Request failed or exceeded size limit") from None

def cdn_url(url):
    try:
        p = urlsplit(url)
        host = p.hostname or ""
        return (p.scheme == "https" and not p.username and not p.password and
                p.port in (None,443) and any(host == s or host.endswith("." + s)
                for s in ("fbcdn.net","mapillary.com","facebook.com")))
    except (ValueError, TypeError):
        return False

def acquire(image_id, token, out):
    if not re.fullmatch(r"[0-9]{1,30}", image_id):
        raise ProbeError("Invalid image identifier")
    raw = request("https://graph.mapillary.com/" + image_id + "?" +
                  urlencode({"fields":"id,thumb_2048_url,creator,captured_at,camera_type,is_pano"}),
                  512*1024, {"Authorization":"OAuth "+token,"Accept":"application/json"})
    try:
        payload = json.loads(raw)
        url = payload["thumb_2048_url"]
        creator = payload["creator"]["username"]
        if str(payload["id"]) != image_id or not isinstance(creator,str) or not creator.strip() or not cdn_url(url):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ProbeError("Missing attributable image metadata or untrusted CDN") from None
    data = request(url, MAX_IMAGE)  # no auth header or redirects for CDN
    if not data.startswith(b"\xff\xd8\xff"):
        raise ProbeError("Expected JPEG thumbnail")
    filename=image_id+".jpg"
    (out/filename).write_bytes(data)
    return {"image_id":image_id,"filename":filename,"sha256":hashlib.sha256(data).hexdigest(),
            "source_url":"https://www.mapillary.com/app/?pKey="+image_id,
            "creator":creator,"captured_at":time_string(payload.get("captured_at")),
            "license":"CC BY-SA","license_info":LICENSE_URL,"modifications":"None; provider thumbnail",
            "candidate_buildings":[k for k,v in CANDIDATES.items() if image_id in v],
            "status":"needs_visual_review","model_upload_approved":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    token=os.getenv("MAPILLARY_ACCESS_TOKEN","")
    if not token or any(c.isspace() for c in token):
        raise SystemExit("Missing or invalid Mapillary token")
    args.out.mkdir(parents=True,exist_ok=False)
    records=[]; errors=[]
    for image_id in dict.fromkeys(i for v in CANDIDATES.values() for i in v):
        try:
            records.append(acquire(image_id, token, args.out))
            print("Retrieved attributed candidate",image_id)
        except ProbeError as e:
            errors.append({"image_id":image_id,"error":str(e)})
            print("Reference unavailable",image_id,str(e))
    (args.out/"references.json").write_text(json.dumps({"references":records,"errors":errors,"model_calls":0},indent=2)+"\n")
    credits=["# Mapillary candidate photography","", "These unmodified provider thumbnails are not approved facade references.",""]
    for x in records:
        credits.append(f"- [{x['filename']}]({x['source_url']}) by {x['creator']}, [CC BY-SA]({LICENSE_URL}).")
    (args.out/"ATTRIBUTION.md").write_text("\n".join(credits)+"\n")
    if not records:
        raise SystemExit("No attributable images retrieved")

if __name__=="__main__":
    main()
