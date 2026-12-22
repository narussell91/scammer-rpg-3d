"""One text-only image study; no street photographs or user data sent."""
import argparse, base64, hashlib, json, os
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

MODEL="gemini-3.1-flash-lite-image"
URL="https://generativelanguage.googleapis.com/v1beta/interactions"
PROMPT="""Create one original game-environment architectural concept sheet for a stylized, grounded Lower East Side Manhattan neighborhood. Front orthographic elevation, not perspective, five distinct narrow attached mixed-use buildings on a flat baseline, three to five stories. A worn cream masonry tenement with projecting cornice and articulated sash surrounds, a dark red brick tenement with stone lintels and varied storefront glazing, a painted altered masonry retail base, a brown brick building with restrained cornice and stepped roof heights, and another distinct narrow tenement. Each building has an independently designed ground floor with a separate residential door and retail entrance. For historic illustrative buildings only, coherent frontal iron escape balconies align with windows and span neighboring window bays with visible access; do not put fire escapes on blank party walls. Natural weathering, muted warm bricks, stone and dark green or black storefront frames; low-poly game visual language, readable shapes, no brand logos, no readable signage, no people, no vehicles, no real addresses, no map or photography, no copy of an existing property. Neutral daylight, straight-on elevation. This is an independent generic design study, not a geographic reconstruction."""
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
    (out/"provenance.json").write_text(json.dumps({"model":MODEL,"prompt":PROMPT,"source":"independently authored text only","provider_photos_uploaded":0,"requests":1,"output_images_returned":len(outputs),"sha256":hashlib.sha256(img).hexdigest(),"production_approved":False,"usage":result.get("usage")},indent=2)+"\n")
    print("Generated one concept image; no photographs sent.")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);run(p.parse_args().out)
