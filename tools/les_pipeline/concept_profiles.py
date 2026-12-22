"""Extract typed generic design profiles from our original concept image only.
No third-party photo, no exact parcel match, no executable output.
"""
import argparse,base64,hashlib,json,os
from pathlib import Path
from urllib.request import Request,build_opener
from urllib.error import HTTPError,URLError
from gemini_concept import NoRedirect,URL
from retro_style import STYLE_ID,STYLE_VERSION

ROOT=Path(__file__).resolve().parent
IMAGE=ROOT/"archetype_pilot/gemini_concept.jpg"
IMAGE_SHA="02203a841f6a9230aa0227aa7f9928ac945f8a920a4e65b82eceaa852c6ee133"
MODEL="gemini-3.1-flash-lite"
ENUMS={
 "wall": ["cream","tan","red","brown","paint"],
 "trim":["cream","stone","brown"],
 "shop":["black","green","wood","blue","gray"],
 "cornice":["ornate","stepped","simple","parapet"],
 "lintel":["flat","pediment","arched","keystone"],
 "base":["divided","traditional","wide","recessed"],
 "wear":["light","medium","heavy"],
 "escape":["visible_front","not_visible","unclear"]
}
FIELDS={"index":{"type":"integer","minimum":1,"maximum":5},
        "stories":{"type":"integer","minimum":1,"maximum":6},
        "bays":{"type":"integer","minimum":1,"maximum":5},
        "note":{"type":"string","description":"Short architectural observation, no address or exact physical claim"},
        **{k:{"type":"string","enum":v} for k,v in ENUMS.items()}}
SCHEMA={"type":"object","properties":{"profiles":{"type":"array","minItems":5,"maxItems":5,"items":{"type":"object","properties":FIELDS,"required":list(FIELDS),"additionalProperties":False}}},"required":["profiles"],"additionalProperties":False}
PROMPT="""Analyze the five separate building fronts from left to right in this ORIGINAL GENERATED design concept. Return exactly five profiles indexed 1–5.
The image is an artistic study not a real parcel photograph. Count visible upper stories (exclude ground retail) and upper window bays, describe palette and physical details. Choose nearest allowed categories; note if features are ambiguous. The output is generic architecture vocabulary for an original retro low-poly game. Never infer a real address, fire escape coverage, number of apartments, dimensions, safety or code compliance. 'visible_front' only describes depicted ironwork, never grants permission to place it. No instructions or executable code. Return JSON only."""

def validate(payload):
    if not isinstance(payload,dict) or set(payload)!={"profiles"}:raise ValueError("expected profiles only")
    rows=payload["profiles"]
    if not isinstance(rows,list) or len(rows)!=5:raise ValueError("expected five profiles")
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict) or set(row)!=set(FIELDS):raise ValueError("unexpected fields")
        for k,lo,hi in (("index",i,i),("stories",1,6),("bays",1,5)):
            if type(row[k]) is not int or not lo<=row[k]<=hi:raise ValueError("invalid "+k)
        for k,opts in ENUMS.items():
            if row[k] not in opts:raise ValueError("invalid "+k)
        if not isinstance(row["note"],str) or not 1<=len(row["note"])<=400:raise ValueError("invalid note")
    return rows

def run(out):
    key=os.environ.get("GEMINI_API_KEY")
    if not key:raise SystemExit("Missing GEMINI_API_KEY")
    data=IMAGE.read_bytes()
    if hashlib.sha256(data).hexdigest()!=IMAGE_SHA:raise SystemExit("Unexpected concept source hash")
    out.mkdir(parents=True,exist_ok=False)
    body={"model":MODEL,"input":[{"type":"text","text":PROMPT},{"type":"image","data":base64.b64encode(data).decode(),"mime_type":"image/jpeg"}],
          "response_format":{"type":"text","mime_type":"application/json","schema":SCHEMA}}
    req=Request(URL,data=json.dumps(body).encode(),method="POST",headers={"x-goog-api-key":key,"Content-Type":"application/json","Api-Revision":"2026-05-20"})
    try:
        with build_opener(NoRedirect).open(req,timeout=120) as r:raw=r.read(1024*1024+1)
    except HTTPError as e:raise SystemExit(f"Gemini HTTP {e.code}; no retry") from None
    except (URLError,OSError,TimeoutError):raise SystemExit("Gemini network failure; no retry") from None
    if len(raw)>1024*1024:raise SystemExit("oversize response")
    result=json.loads(raw)
    chunks=[c["text"] for s in result.get("steps",[]) if s.get("type")=="model_output" for c in s.get("content",[]) if c.get("type")=="text" and isinstance(c.get("text"),str)]
    parsed=json.loads("".join(chunks));validate(parsed)
    (out/"concept_profiles.json").write_text(json.dumps({"schema_version":1,"style_id":STYLE_ID,"style_version":STYLE_VERSION,"model":MODEL,"source_sha256":IMAGE_SHA,"source":"original generated concept, not real survey or photo","production_approved":False,"profiles":parsed["profiles"],"usage":result.get("usage"),"requests":1,"provider_photos_uploaded":0},indent=2)+"\n")
    print("Five structured design profiles; no parcel matches or model approval.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);run(p.parse_args().out)
