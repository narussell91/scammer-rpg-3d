"""Bounded LES reference sampling, not a parcel-level facade matcher."""
import argparse
import json
from collections import Counter
from pathlib import Path
import kartaview_adapter as kv

# Sample points approximate surveyed street centerlines around Broome/Orchard.
ORIGIN=(-73.990234700678,40.718132325263014)
SITES=[("orchard_south",-20,-51),("orchard_north",17,45),
       ("allen_south",-61,-35),("allen_north",-48,58),
       ("broome_west",-83,33),("broome_east",95,-38),
       ("ludlow_north",82,19),("ludlow_south",44,-77),
       ("grand_west",-61,-95),("delancey",68,77)]
MAX_PHOTOS=26
MAX_PAGES=24

def sites():
    return [(name,[ORIGIN[0]+e/84300,ORIGIN[1]+n/111100]) for name,e,n in SITES]

def distance(a,b):
    return kv.direction(a,b)[0]

def near(r,locations):
    return min((distance(r["position"],p),name) for name,p in locations)

def select_diverse(rows,locations,limit=MAX_PHOTOS):
    # Prefer spatial diversity and different passes. One continuous pass cannot
    # dominate; headings only break ties, and do not prove visibility.
    candidates=[r for r in rows if near(r,locations)[0]<=45 and r.get("processed")=="BLURRED"]
    chosen=[]; groups=Counter(); seqs=Counter()
    while candidates and len(chosen)<limit:
        available=[r for r in candidates if seqs[r["sequence_id"]]<7 and
            all(r["sequence_id"]!=c["sequence_id"] or
                (abs(r["sequence_index"]-c["sequence_index"])>=3 and distance(r["position"],c["position"])>=10)
                for c in chosen)]
        if not available: break
        def score(r):
            dist,site=near(r,locations)
            gap=min((distance(r["position"],c["position"]) for c in chosen),default=100)
            return (groups[site],seqs[r["sequence_id"]],-min(gap,80),dist,r["id"])
        r=min(available,key=score); chosen.append(r);candidates.remove(r)
        groups[near(r,locations)[1]]+=1; seqs[r["sequence_id"]]+=1
    return chosen

def run(out):
    out.mkdir(parents=True,exist_ok=False)
    locations=sites(); kv.MAX_REQUESTS=160
    client=kv.Client(); records={}; raw={}; errors=[]
    def collect(rows):
        for row in rows:
            r=kv.normalize(row)
            if not r: continue
            old=records.get(r["id"],{})
            records[r["id"]]={**r,"creator":r["creator"] or old.get("creator"),
                               "creator_id":r["creator_id"] or old.get("creator_id")}
            raw[r["id"]]={**raw.get(r["id"],{}),**row}
    for name,(lon,lat) in locations:
        try: collect(client.api("photo/",{"lat":lat,"lng":lon,"zoomLevel":18,"radius":60,"join":"sequence"}))
        except kv.AdapterError as e: errors.append({"site":name,"error":str(e)})
    seeds=sorted(records.values(),key=lambda r:near(r,locations))
    # Prioritize unique track pages first, then adjacent pages.
    base=list(dict.fromkeys((s["sequence_id"],s["sequence_index"]//50+1)
        for s in seeds if near(s,locations)[0]<=70))
    pages=[]
    for delta in (0,-1,1):
        for seq,p in base:
            item=(seq,max(1,p+delta))
            if item not in pages and len(pages)<MAX_PAGES: pages.append(item)
    for seq,p in pages:
        try: collect(client.api("photo/",{"sequenceId":seq,"page":p,"itemsPerPage":50}))
        except kv.AdapterError as e: errors.append({"sequence":seq,"page":p,"error":str(e)})
    chosen=select_diverse(list(records.values()),locations)
    refs=[]; creators={}
    for s in chosen:
        try:
            detail=client.api("photo/"+s["id"])
            if detail and kv.ident(detail[0].get("id"))==s["id"]: collect(detail)
        except kv.AdapterError as e: errors.append({"id":s["id"],"stage":"detail","error":str(e)})
        r=records[s["id"]]; seq=r["sequence_id"]
        if not r.get("creator") and not r.get("creator_id"):
            if seq not in creators:
                try:
                    rows=client.api("sequence/"+seq)
                    if rows and kv.ident(rows[0].get("id"))==seq:
                        creators[seq]=kv.ident(rows[0].get("userId"))
                except kv.AdapterError: pass
            r["creator_id"]=creators.get(seq)
        try:
            ref=kv.acquire(client,r,raw[r["id"]],out)
            ref["research_site"]=near(r,locations)[1];refs.append(ref)
            print("Retrieved",r["id"],ref["research_site"],flush=True)
        except kv.AdapterError as e: errors.append({"id":r["id"],"stage":"image","error":str(e)})
    doc={"provider":"kartaview","requests":client.calls,"candidate_count":len(records),
         "sites":[{"name":n,"lonlat":p} for n,p in locations],"sequence_pages":len(pages),
         "selected_count":len(chosen),"references":refs,"errors":errors,"model_calls":0,
         "sequence_counts":dict(Counter(r["sequence_id"] for r in refs)),
         "site_counts":dict(Counter(r["research_site"] for r in refs))}
    (out/"references.json").write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n")
    (out/"ATTRIBUTION.md").write_text("# Candidate photographs\n\n"+"\n".join(
        f"- [{r['filename']}]({r['source_url']}) — {r['attribution']}; {kv.LICENSE}" for r in refs)+"\n")
    print(json.dumps({k:v for k,v in doc.items() if k not in ("references","sites")},indent=2))
    if not refs: raise RuntimeError("No images retrieved")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True)
    run(p.parse_args().out)
