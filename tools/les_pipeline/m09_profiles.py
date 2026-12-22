"""Map generic concept profiles to an explicit interpretive survey composition.

No parcel identity is inferred from the image. All assignments are a design
choice; geometry and protected locations remain authoritative.
"""
from concept_profiles import validate,IMAGE_SHA
# Left-to-right concept index assignment is an authored design mapping.
ASSIGN={
 "bin:1005273":3,
 "bin:1005272":1,
 "bin:1005271":4,
 "bin:1005270":2,
 "bin:1005269":5,
}
# Manual visual review of the generated concept (not street imagery).
# Model omitted the angular lintel profile on front 2 and used the same
# gray fascia for fronts 2 and 5; the fifth is visibly near-black.
REVIEW_OVERRIDES={2:{"lintel":"pediment"},5:{"shop":"black"}}
HEIGHT_FIT={
 "bin:1005273":(2,3.3,3,"right"),
 "bin:1005272":(3,3.15,3,"left"),
 "bin:1005271":(3,3.0,2,"right"),
 "bin:1005270":(4,3.65,3,"left"),
 "bin:1005269":(4,3.55,3,"right"),
}
def compile_profiles(concept,manifest):
    if concept.get("source_sha256")!=IMAGE_SHA or concept.get("production_approved") is not False:
        raise ValueError("unexpected or approved source")
    rows=validate({"profiles":concept["profiles"]})
    ids={b["building_id"] for b in manifest["buildings"]}
    if ids!=set(ASSIGN) or len(manifest["buildings"])!=5:raise ValueError("only the five non-hero pilot bins are supported")
    result={}
    for b in manifest["buildings"]:
        bid=b["building_id"];o=rows[ASSIGN[bid]-1];overrides=REVIEW_OVERRIDES.get(o["index"],{});o={**o,**overrides}
        if b["fire_escapes"] or b["storefront_slots"] or b["fire_escape_status"]!="unknown":
            raise ValueError("do not overwrite verified or authored features")
        stories,base,bays,side=HEIGHT_FIT[bid]
        h=b["dimensions"]["roof_height_m"];pitch=(h-base-.50)/stories
        if not 2.2<=pitch<=3.6:raise ValueError("survey height incompatible with interpreted stories")
        # Story/bay counts fit surveyed geometry, not the concept's arbitrary dimensions.
        result[bid]={"concept_index":o["index"],"stories":stories,"base":base,"bays":bays,"entry_side":side,
          "wall":o["wall"],"trim":o["trim"],"shop":o["shop"],"cornice":o["cornice"],"lintel":o["lintel"],
          "shop_style":o["base"],"wear":o["wear"],"concept_escape_observation":o["escape"],
          "placement_evidence":"interpretive assignment, not a parcel observation","review_overrides":overrides}
    return result
