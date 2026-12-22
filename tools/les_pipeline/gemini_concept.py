"""One text-only image study; no street photographs or user data sent."""
import argparse, base64, hashlib, json, os
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

MODEL="gemini-3.1-flash-lite-image"
URL="https://generativelanguage.googleapis.com/v1beta/interactions"
from retro_style import concept_prompt, STYLE_ID, STYLE_VERSION
PROMPT=concept_prompt(
    "five distinct narrow attached mixed-use buildings inspired by Lower East Side Manhattan",
    "Worn cream masonry with articulated sash surrounds, dark red brick and stone lintels, painted altered masonry retail base, brown brick with restrained cornice and stepped roof heights. Independent ground floors with distinct residential and retail entrances. For illustrative historic buildings only, front-facing iron platforms align with neighboring window bays; never add them on a blank party wall. No exact parcel claims. Muted masonry, dark green and black storefront frames.",
    view="elevation")
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def run(out):
    key=os.environ.get("GEMINI_API_KEY")
    if not key:raise SystemExit("Missing GEMINI_API_KEY")
    out.mkdir(parents=True,exist_ok=False)
    body={"model":MODEL,"input":PROMPT,"response_format":{"type":"image","aspect_ratio":"16:9","image_size":"1K"}}
    req=Request(URL,data=json.dumps(body).encode(),method="POST",headers={"x-goog-api-key":key,"Content-Type":"application/json","Api-Revision":"2026-05-20"})
    try:
        with build_opener(NoRedirect).open(req,timeout=180) as r:
            raw=r.read(24*1024*1024+1)
    except HTTPError as e:
        raise SystemExit(f"Gemini HTTP {e.code}; no retry") from None
    except (URLError,TimeoutError,OSError):
        raise SystemExit("Gemini network failure; no retry") from None
    if len(raw)>24*1024*1024:raise SystemExit("Oversize response")
    result=json.loads(raw)
    outputs=[c for s in result.get("steps",[]) if s.get("type")=="model_output" for c in s.get("content",[]) if c.get("type")=="image"]
    if not outputs:raise SystemExit("No model output image; no retry")
    img=base64.b64decode(outputs[0]["data"],validate=True)
    if img.startswith(b"\x89PNG\r\n\x1a\n"): ext="png"
    elif img.startswith(b"\xff\xd8\xff"): ext="jpg"
    else: raise SystemExit("Unexpected output image format")
    path=out/("original_archetype_concept."+ext);path.write_bytes(img)
    (out/"provenance.json").write_text(json.dumps({"model":MODEL,"prompt":PROMPT,"source":"independently authored text only","provider_photos_uploaded":0,"requests":1,"output_images_returned":len(outputs),"sha256":hashlib.sha256(img).hexdigest(),"production_approved":False,"style_id":STYLE_ID,"style_version":STYLE_VERSION,"usage":result.get("usage")},indent=2)+"\n")
    print("Generated one concept image; no photographs sent.")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);run(p.parse_args().out)

