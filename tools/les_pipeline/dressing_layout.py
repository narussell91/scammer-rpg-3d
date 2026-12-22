"""Deterministic curated layout in survey east/north metres.

No claims about actual businesses, attachments or sidewalk dimensions.
The pilot only accepts the five M10 study buildings and never hero assets.
"""
import json, math
from pathlib import Path
SIGN_NAMES=("DELI","TAILOR","CAFE","RECORDS","GROCERY")
PROFILE_PATH=Path(__file__).with_name("dressing_profiles.json")
def load_profiles(path=PROFILE_PATH):return json.loads(Path(path).read_text())

def layout(manifest,profiles):
    if manifest["x_upstream"]["production_approved"] is not False or manifest["manifest_id"]!="orchard_south_m10_catalog":
        raise ValueError("requires review-only M10")
    config=profiles["buildings"]
    if profiles["version"]!=1 or set(config)!={b["building_id"] for b in manifest["buildings"]}:raise ValueError("unexpected pilot")
    records=[]
    for b in manifest["buildings"]:
        bid=b["building_id"];p=b["x_upstream"]["design_profile"];q=config[bid]
        if b["fire_escapes"] or b["storefront_slots"]:raise ValueError("protected building")
        if set(q)!={"sign","ac","awning","posters","trash","planter","tag"} or q["sign"] not in SIGN_NAMES:raise ValueError("unknown dressing field")
        if any(type(q[k]) is not bool for k in ("awning","posters","trash","planter","tag")):raise ValueError("invalid toggle")
        ring=b["footprint_en_m"];a=ring[b["frontage_edges"][0]];c=ring[(b["frontage_edges"][-1]+1)%len(ring)]
        w=math.dist(a,c);t=((c[0]-a[0])/w,(c[1]-a[1])/w);out=(t[1],-t[0]);g=p["base"];h=b["dimensions"]["roof_height_m"]
        def add(kind,u,d,z,**params):
            if not 0<=u<=w or not -0.4<=d<=2.7 or not 0<=z<=h:raise ValueError("outside review envelope")
            records.append({"id":f"{bid}:{kind}:{sum(x['building_id']==bid and x['kind']==kind for x in records)}","building_id":bid,"kind":kind,"position_en_z":[a[0]+u*t[0]+d*out[0],a[1]+u*t[1]+d*out[1],z],"front_u_m":u,"outward_m":d,"tangent":list(t),"outward":list(out),"parameters":params,"status":"interpretive_review_only"})
        # Exact storefront fascia generated in M09/M10, mirror the same way.
        start=1.37;stop=w-.31
        center=(start+stop)/2 if p["entry_side"]=="left" else w-(start+stop)/2
        add("sign",center,.005,g-.50,label=q["sign"],width=stop-start-.14,height=.34)
        if q["awning"]:add("awning",center,.01,g-.78,width=stop-start-.18,projection=.95)
        pitch=(h-.78-g)/p["stories"];wh=min(1.83,pitch*.58)
        ww=min(1.46 if p["bays"]==2 else 1.16,w/(p["bays"]+1)*.64)
        seen=set()
        for floor,bay in q["ac"]:
            if type(floor) is not int or type(bay) is not int or not 0<=floor<p["stories"] or not 0<=bay<p["bays"] or (floor,bay) in seen:raise ValueError("invalid window address")
            seen.add((floor,bay))
            u=w*(bay+1)/(p["bays"]+1);bottom=g+floor*pitch+(pitch-wh)*.43
            add("ac",u,-.04,bottom+.22,width=min(.62,ww-.16),floor=floor,bay=bay)
        pilaster=.195 if p["entry_side"]=="left" else w-.195
        other=w-.195 if p["entry_side"]=="left" else .195
        if q["posters"]:
            for k,z in enumerate((1.08,1.33,1.58)):add("sticker",other,.003,z,index=k)
        if q["tag"]:add("tag",center,-.116,.36,width=min(1.0,stop-start-.2))
        # Preview sidewalk is 2.65m wide. Props at curb, leaving central corridor free.
        if q["trash"]:
            for k in range(2):add("bag",w-.55-k*.44,2.30,.15,index=k)
            add("box",w-1.43,2.27,.15)
        if q["planter"]:add("planter",other,.27,.15)
        if bid=="bin:1005273":add("hydrant",.55,2.23,.15)
        if bid=="bin:1005270":add("street_pole",.48,2.37,.15)
    return records
