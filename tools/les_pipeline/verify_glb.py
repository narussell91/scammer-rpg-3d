"""Verify artifact hashes, exact massing extents and triangle counts in glTF coordinates."""
import argparse
import hashlib
import json
import math
import struct
from pathlib import Path


def document(path):
    data=path.read_bytes()
    magic,ver,total=struct.unpack_from("<4sII",data,0)
    if magic!=b"glTF" or ver!=2 or total!=len(data): raise ValueError("Invalid GLB header")
    size,kind=struct.unpack_from("<I4s",data,12)
    if kind!=b"JSON": raise ValueError("Missing GLB JSON chunk")
    return json.loads(data[20:20+size])


def verify(specs,folder):
    by_id={b["building_id"]:b for b in specs}
    index=json.loads((folder/"asset_index.json").read_text())
    if len(index["assets"])!=len(specs): raise ValueError("Missing assets")
    for a in index["assets"]:
        path=folder/a["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest()!=a["sha256"]: raise ValueError("Hash mismatch")
        doc=document(path);acc=doc["accessors"]
        triangles=sum(acc[p["indices"]]["count"]//3 for m in doc["meshes"] for p in m["primitives"])
        if triangles!=a["triangles"]: raise ValueError("Triangle count mismatch")
        shell=next(n for n in doc["nodes"] if n["name"].endswith("_survey_shell"))
        if any(k in shell for k in ("translation","rotation","scale","matrix")): raise ValueError("Unexpected shell transform")
        positions=[acc[p["attributes"]["POSITION"]] for p in doc["meshes"][shell["mesh"]]["primitives"]]
        geometry=by_id[a["building_id"]]["geometry"]
        ring=geometry["local_footprint_east_north_m"]
        points=[(e,y,-n) for e,n in ring for y in (0,geometry["height_m"])]
        for i in range(3):
            for actual,expected in [(min(p["min"][i] for p in positions),min(p[i] for p in points)),
                                    (max(p["max"][i] for p in positions),max(p[i] for p in points))]:
                if not math.isclose(actual,expected,abs_tol=1e-4): raise ValueError("Axis/scale mismatch")
    return len(index["assets"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--specs",type=Path,required=True);p.add_argument("--assets",type=Path,required=True)
    args=p.parse_args()
    print("Verified exact survey shell bounds, hashes and triangle counts:",verify(json.loads(args.specs.read_text()),args.assets))
