"""Prepare per-facade reference/texture jobs; optional explicit Gemini image call.

Image inputs require verified provenance and approval. Output is never treated as
measured geometry or production-approved. No API calls in normal pipeline.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

from pipeline import read, write


def build_jobs(specs):
    jobs=[]
    for b in specs:
        for f in b["facade_candidates"]:
            jobs.append({
                "building_id":b["building_id"],"edge_index":f["edge_index"],
                "status":"blocked_until_reference_visually_verified",
                "classification_prompt":(
                    "Analyze ONLY the target facade in the approved image(s). Return JSON observations: "
                    "archetype, visible story count including ground floor, ground floor arrangement, "
                    "window bays per story, masonry and trim colors, cornice, roof silhouette, "
                    "fire escape presence and windows/landings served. Distinguish unknown/occluded from absent. "
                    "Do not infer rear or party walls. Do not invent floor plans or egress. "
                    "Preserve source image IDs and confidence per claim. Dimensions are external survey values."
                ),
                "render_prompt":(
                    "Produce a straight-on orthographic architectural elevation of ONLY the approved target "
                    f"facade. Survey edge width {f['width_m']} m and building roof height "
                    f"{b['geometry']['height_m']} m. Match the observed story and bay rhythms, masonry, "
                    "window geometry, ground-level openings, cornice and documented fire escapes. "
                    "Restrained early-2000s low-poly game art, original texture interpretation, neutral diffuse light. "
                    "No perspective, transient people or cars, neighboring structures, fake signage, or invented "
                    "details behind occlusions. No shadows spanning separate surfaces. This is a concept reference, "
                    "not a survey, mesh, or automatically approved texture."
                ),
                "texture_prompt":(
                    "Make a flat tileable diffuse material sample ONLY from the approved masonry/trim design; "
                    "orthographic, no windows, signs, fire escapes, lighting gradients or perspective. "
                    "Preserve characteristic color and material pattern. Target 128 or 256 px after review. "
                    "Do not insert generated image directly as surveyed facade or approved asset."
                )
            })
    return jobs


def verified_image(record):
    """Fail closed: foreign API image rights must be reviewed before model upload."""
    required=("local_image","source_url","license","attribution","sha256","reviewed_by",
              "building_id","edge_index")
    if any(not record.get(key) and record.get(key)!=0 for key in required):
        raise ValueError("Missing approved-image provenance")
    if record.get("review_status")!="visually_verified" or record.get("model_upload_approved") is not True:
        raise ValueError("Image is not approved for model upload")
    if record.get("provider")=="google_street_view" or "streetview" in record["source_url"].lower():
        raise ValueError("Google Street View imagery is not accepted")
    path=Path(record["local_image"])
    if hashlib.sha256(path.read_bytes()).hexdigest()!=record["sha256"]:
        raise ValueError("Approved image hash mismatch")
    return path


def gemini_call(job, refs, model, output, kind):
    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        raise RuntimeError("Configure Gemini credentials outside the repo")
    if not refs: raise ValueError("No approved imagery")
    if kind not in ("render","texture"): raise ValueError("Unsupported job kind")
    paths=[]
    for r in refs:
        if (r["building_id"],r["edge_index"])!=(job["building_id"],job["edge_index"]):
            raise ValueError("Reference belongs to another facade")
        paths.append(verified_image(r))
    from google import genai
    from PIL import Image
    client=genai.Client()
    images=[Image.open(p) for p in paths]
    try:
        response=client.models.generate_content(model=model,contents=[job[kind+"_prompt"],*images])
        parts=[part for part in response.parts if part.inline_data is not None and
               (part.inline_data.mime_type or "").startswith("image/")]
        if len(parts)!=1: raise RuntimeError("Expected exactly one generated image; inspect response")
        output.mkdir(parents=True,exist_ok=True)
        image_path=output/(kind+".png")
        parts[0].as_image().save(image_path)
        write(output/(kind+"_provenance.json"),{
            "status":"generated_unreviewed","model":model,"job":job,"references":refs,
            "sha256":hashlib.sha256(image_path.read_bytes()).hexdigest(),
            "production_approved":False,"derivative_license_review_required":True})
    finally:
        for im in images: im.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("prepare");a.add_argument("--specs",required=True);a.add_argument("--out",required=True)
    g=sub.add_parser("generate");g.add_argument("--job",required=True);g.add_argument("--approved-refs",required=True)
    g.add_argument("--model",required=True,help="Explicit Gemini image model name")
    g.add_argument("--kind",choices=["render","texture"],required=True);g.add_argument("--out",type=Path,required=True)
    g.add_argument("--allow-billed-api",action="store_true")
    args=p.parse_args()
    if args.command=="prepare": write(args.out,build_jobs(read(args.specs)))
    else:
        if not args.allow_billed_api: p.error("Explicit billing opt-in required")
        gemini_call(read(args.job),read(args.approved_refs),args.model,args.out,args.kind)


if __name__=="__main__":
    main()
