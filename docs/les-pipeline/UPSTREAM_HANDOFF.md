# LES upstream pilot (2026-12-21) — draft

Branch: feature/les-asset-pipeline-upstream, based on feature/les-asset-pipeline at 3bbf6e970f7403e022870fd5610f5a92730e0211 (M03 baseline, not latest M05). This is an isolated proposed upstream contract; Claude owns downstream integration. Do not merge automatically or replace existing world/hero assets. No edits to the existing Godot world or project settings.

## Pilot result

Five adjacent NYC building footprints on the east side of Orchard south of Broome: BINs 1005273, 1005272, 1005271, 1005270, 1005269. Data reused from versioned NYC Open Data building footprints already in this repo, retrieved 2026-12-13 (not a new NYC fetch). The exact surveyed projected footprint rings, documented roof heights and existing EPSG:32118 origin are retained; the existing flattened grade policy is retained too. Road-facing candidate edges are inferred using road centerline proximity and outward direction; this is not storefront verification. Existing registered business buildings are excluded from generated replacement. The matching source ID is DOITT_ID.

Five survey massings (96 triangles total) and five material/frontage **hypotheses** (3900 triangles total) export as GLB and editable procedural Blender source. The study colors, windows, ground storefronts and story counts are invented hypotheses, not a depiction of the actual buildings. They have original tiled brick textures; there is no reference-derived texture or architectural classification yet. Fire escapes are deliberately not guessed; observed present fire escapes require an authored override, not an arbitrary side placement. The generic study is a technical smoke test, not the aesthetic target. See pilot/preview.jpg. No production approval is claimed.

## Imagery results and decision

Live public KartaView metadata queries succeeded for all five buildings on 2026-12-21, using 100m requests. Each returned nine raw metadata records with no pagination reported. Ranked candidates are distance- and heading-filtered, not visibility-verified. Their nearest ranked panoramas are 58.53–65.30m away (captured Oct 2024). Downloaded and visually inspected panorama 2481485305: it is on Allen Street (Allen Hotel visible), not a direct view of the pilot frontage. It is **rejected for the pilot facade**. Other photos remain unreviewed. No imagery was approved for classification or texture generation; no third-party imagery is committed. This result is a coverage gap, not five buildings with usable references. Candidate release requires verification and specific attribution. Date metadata alone does not establish geometry visibility.

KartaView docs: https://kartaview.org/doc/faq and https://kartaview.org/doc/photos. Terms: https://kartaview.org/terms (CC BY-SA 4.0 imagery, credit Grab/contributors; review derivative/share-alike obligations and model-upload terms before any release). Google Street View is excluded: https://developers.google.com/maps/documentation/streetview/policies prohibits using Maps content for derived 3D models. Next test Mapillary with an authorized token and appropriate terms review, or select a pilot row with verified close coverage. Do not bypass the missing coverage by guessing.

Gemini/Nano Banana: offline prompts and an explicit opt-in adapter are provided; no API key was configured and no paid API request made. The adapter follows Python SDK image-input pattern at https://codelabs.developers.google.com/gemini-for-developers. The paid adapter is **not live-tested**. Classification prompts are prepared, but automated classification, validated reference matching, panorama rectification/cropping and asset-texture ingestion remain future work. A reviewed commercial-elevation draft mode accepts story/bay counts and a palette; unsupported building classes and observed fire escapes fail closed or require authored overrides.

## Run from repository root

Use Python 3.12+ and Blender 4.3.2 (tested). Core pipeline uses standard library; optional schema validation uses jsonschema; optional Gemini adapter uses google-genai and Pillow in a separate environment. No new game dependencies.

```bash
python tools/les_pipeline/pipeline.py --out /tmp/les-pilot
# Opt-in public metadata discovery, no paid API and no image download:
python tools/les_pipeline/pipeline.py --out /tmp/les-pilot --discover
python tools/les_pipeline/visual_jobs.py prepare --specs /tmp/les-pilot/building_specs.json --out /tmp/les-pilot/visual_jobs.json
blender -b --python-exit-code 1 --python tools/les_pipeline/blender_generate.py -- --specs /tmp/les-pilot/building_specs.json --out /tmp/les-pilot/massings
blender -b --python-exit-code 1 --python tools/les_pipeline/blender_generate.py -- --specs /tmp/les-pilot/building_specs.json --out /tmp/les-pilot/studies --study
python tools/les_pipeline/verify_glb.py --specs /tmp/les-pilot/building_specs.json --assets /tmp/les-pilot/studies
blender -b --python-exit-code 1 --python tools/les_pipeline/preview.py -- --assets /tmp/les-pilot/studies --out /tmp/les-pilot/preview.png
(cd tools/les_pipeline && python -m unittest -v test_pipeline.py)
```

GLBs and index are checked in under tools/les_pipeline/pilot, ignored by Godot using .gdignore; generated .blend files are not checked in, but the exact editable source-generating script and data are retained. Run the commands above to create local blends. Review and explicitly copy GLBs into a separate test project to inspect in Godot. No collision mesh or production world placement is provided by this upstream work.

## Proposed boundary for Claude (not final)

- building_spec.schema.json is a draft upstream record; pilot/building_specs.json contains five actual instances. Preserve original source and verified vs unobserved distinctions.
- Each source polygon is offset to a deterministic vertex-mean anchor. GLB local axes are +X east, +Y up, -Z north. The existing world origin is unchanged; apply geometry.godot_position_m or index position_godot_m **once**, with identity rotation and unit scale. Do not center each asset using its AABB.
- The exact survey shell is named *_survey_shell. Ground elevation is inherited from existing flattening; no transform is baked into the shell. Detail geometry must not enlarge the survey shell, but may protrude slightly subject to review. Separate candidate frontage geometry is not walkable collision.
- Asset index includes GLB hash, triangle count, source, status and recoverable source-model filename. Existing art-contract fields and Claude's final manifest should be reconciled in an adapter; no breaking changes to downstream conventions yet.
- Use stable BIN as a building ID and do not displace any protected hero override. Do not load study art into playable scenes without owner review.
- Future observed architecture input needs independently verified image refs, per-facade observations, explicit unknowns, optional authored overrides and licensing before release. No floor plan/egress inferred from an exterior photo.

## Verification

- 7 standard-library unit tests passed: deterministic IDs, footprint area preservation, protected/unknown IDs, candidate facade status, photo rank filtering and model-upload gate.
- 5 building records checked with JSON Schema Draft 2020-12.
- Blender 4.3.2 exported 10 GLBs. GLB parser verified hash, triangle counts and exact survey shell bounding coordinates within 0.1 mm for all 10.
- Godot 4.8 Compatibility isolated headless project imported/instantiated all ten GLBs; no full-game or interactive playtest performed. Example check script provided.
- Preview rendered in Blender Cycles CPU; EEVEE unavailable with this execution environment's EGL context. Study thumbnail is not visual approval.
- Explicitly unverified: production performance, collisions, native Mac execution, true facade fidelity, rear/party-wall visual accuracy, any Gemini roundtrip, current-day imagery coverage, irregular multi-part/hole buildings and downtown-wide scale. Existing project untouched.

## Next decision

Reconcile Claude's contract; test Mapillary coverage with a user-approved token (or change pilot selection to a genuinely photographed block); approve a usable imagery license and reference set; run one real visual-classification + Nano Banana render/texture job; encode the actual architecture and compare the result to the source. Only then consider scaling.
