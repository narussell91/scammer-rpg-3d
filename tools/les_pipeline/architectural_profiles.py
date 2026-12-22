"""Data-driven architectural vocabulary; authored choices, never parcel evidence."""
import json, math
from pathlib import Path
CATALOG = Path(__file__).with_name("architectural_catalog.json")
GROUPS = {"cornice":"cornices","window_head":"window_heads","sill":"sills","surround":"surrounds"}
def load_catalog(path=CATALOG):
    data=json.loads(Path(path).read_text())
    if data["version"]!=1: raise ValueError("unknown catalog version")
    for name,points in data["profiles"].items():
        if len(points)<3 or len(points)>12 or points[0]!=[0,0] or points[-1]!=[1,0]:
            raise ValueError(f"invalid endpoints: {name}")
        if any(not (0<=z<=1 and 0<=d<=1) for z,d in points):
            raise ValueError(f"out of range: {name}")
        if any(a[0]>b[0] or a==b for a,b in zip(points,points[1:])):
            raise ValueError(f"nonmonotonic profile: {name}")
    for group in ("cornices","window_heads","sills"):
        for name,part in data[group].items():
            if part["profile"] not in data["profiles"] or not 0<part["height"]<=.45 or not 0<part["depth"]<=.245:
                raise ValueError(f"invalid component {name}")
    for part in data["cornices"].values():
        if not 0<=part["overhang"]<=.20: raise ValueError("invalid review overhang")
    for aid, archetype in data["archetypes"].items():
        for key,group in GROUPS.items():
            if not archetype[key] or not set(archetype[key])<=set(data[group]):
                raise ValueError(f"invalid archetype {aid}/{key}")
    return data

def resolve(data, selection):
    if set(selection)!={"archetype",*GROUPS}: raise ValueError("unknown or missing selection fields")
    family=data["archetypes"][selection["archetype"]]
    result={"archetype":selection["archetype"],"stringcourse":family["stringcourse"]}
    for key,group in GROUPS.items():
        choice=selection[key]
        if choice not in family[key]: raise ValueError(f"incompatible {key}: {choice}")
        result[key]={"id":choice,**data[group][choice]}
    return result

def choose(data, archetype, stable_id):
    """Deterministic compatible fallback for *interpretive* architecture only."""
    import hashlib
    family=data["archetypes"][archetype]
    selection={"archetype":archetype}
    for key in GROUPS:
        options=family[key]
        digest=hashlib.sha256(f"{stable_id}/{archetype}/{key}".encode()).digest()
        selection[key]=options[int.from_bytes(digest[:4],"big")%len(options)]
    return selection
