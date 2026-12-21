"""Merge provider packs into an explicitly unapproved architectural reference catalog.
Never infer a target parcel or grant model-upload rights from photograph proximity.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

PROVIDERS={"mapillary","kartaview"}

def catalog(pack_dirs):
    seen=set(); entries=[]
    for directory in pack_dirs:
        root=directory.resolve()
        payload=json.loads((root/"references.json").read_text())
        for ref in payload["references"]:
            provider=ref.get("provider") or payload.get("provider") or ("mapillary" if "mapillary.com/" in ref.get("source_url","") else None)
            if provider not in PROVIDERS: raise ValueError("Unsupported provider")
            identifier=str(ref.get("image_id",ref.get("id","")))
            if not re.fullmatch(r"[0-9]{1,30}",identifier): raise ValueError("Invalid source ID")
            filename=ref.get("filename","")
            if not isinstance(filename,str) or Path(filename).name!=filename or not filename.endswith(".jpg"): raise ValueError("Unsafe reference filename")
            path=(root/filename).resolve()
            if path.parent!=root or not path.is_file(): raise ValueError("Missing or unsafe reference image")
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            if digest!=ref.get("sha256"): raise ValueError("Reference hash mismatch")
            src=ref.get("source_url","")
            host=urlsplit(src).hostname or ""
            domain="mapillary.com" if provider=="mapillary" else "kartaview.org"
            if urlsplit(src).scheme!="https" or not (host==domain or host.endswith("."+domain)): raise ValueError("Unexpected reference source")
            attribution=ref.get("attribution") or (f"{ref['creator']} / Mapillary; {ref['license']}" if ref.get("creator") else None)
            if not attribution or not ref.get("license"): raise ValueError("Missing license or attribution")
            key=provider+":"+identifier
            if key in seen: continue
            seen.add(key)
            entries.append({"reference_id":key,"provider":provider,"image_id":identifier,
                "source_url":src,"local_image":str(path),"sha256":digest,"captured_at":ref.get("captured_at"),
                "license":ref["license"],"license_url":ref.get("license_url",ref.get("license_info")),
                "attribution":attribution,"intended_use":"archetype_research_only",
                "review_status":"needs_visual_review","model_upload_approved":False,
                "candidate_buildings":ref.get("candidate_buildings",[]),"verified_building_ids":[]})
    return {"schema":"les-reference-catalog","version":"0.1.0","reference_count":len(entries),
            "references":entries,"model_calls":0}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack",type=Path,action="append",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(json.dumps(catalog(a.pack),indent=2)+"\n")
