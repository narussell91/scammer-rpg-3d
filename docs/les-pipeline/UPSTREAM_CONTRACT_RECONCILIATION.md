# Upstream / Godot contract reconciliation — 2026-12-21

**Technical pass, not art approval.** Upstream branch is based on M03 and separate from Claude's `feature/les-asset-pipeline`. Validator/schema/CRS files were fetched read-only at Claude's recorded commit `3bead330266be1d5d827039b11582d2a0df8d89e` and run unmodified in an isolated Godot 4.8 Compatibility project. Git clone failed on a certificate chain, so the full game was not checked out or run. No downstream files or integration/main branches modified.

## Delivery

`tools/les_pipeline/contract_pilot/manifest.json` and adjacent `models/` form a single block delivery. The folder is ignored by the Godot editor so existing gameplay and project imports remain unaffected. Validate using an absolute path on disk before copying or adding the assets to any scene. No mesh converter is required at runtime. Original upstream visual studies are left alone and are not included in this delivery.

- Five real BINs: 1005273, 1005272, 1005271, 1005270, 1005269.
- Exact NYC normalized outer rings and roof heights from the repository, EPSG:32118 and existing origin. Rings normalized CCW; 1005269's two contiguous collinear frontage segments used together.
- Frontage midpoint anchor at y=0; compass bearing ~291.229 degrees (west/northwest), GLB front local +Z. Geometry is transformed into this frame **before** export.
- Party edges inferred from collinear nearby surveyed boundaries, not observed physical party walls. All edges have zero projection until review. Street edges inferred from existing road geometry; exposed means no detected street or adjacent edge, not confirmed visual condition.
- Ground heights retained where supplied; no sloping world.
- `exception` used only because the 0.1 schema lacks an unclassified archetype; the per-building x_upstream field explicitly says this is a placeholder classification.
- Every facade, storefront and fire-escape observation remains unknown. No made-up visuals or storefront slots. No current photographic sources. Survey massing is not a faithful facade or replacement for an approved hero.
- Five GLBs, 96 triangles total, one neutral shared-intent material and one surface per building. No texture usage or material batching claims yet.
- Editable Blender files are regenerated locally by the recipe, not committed in this delivery.

## Test evidence

Blender 4.3.2 exported 5 GLBs. JSON Schema validation passes. Six additional Python tests pass: exact survey vertices and roof height, local frame/ground, no unobserved art/projection, protected building gate, inverse projection at known origin, determinism. Claude's **actual** `validate_block.gd` loaded/validated the files in Godot 4.8.stable.official.6b1d9928d: 5 buildings, 0 errors, 0 warnings; see `contract_pilot/validation.json` (absolute paths refer to the temporary validation project). No interactive, collision walk, visual equivalence, macOS, web-export or performance test was performed for this delivery.

Recreate locally from upstream branch:
```sh
python tools/les_pipeline/contract_export.py prepare --out /tmp/les-delivery
blender -b --python-exit-code 1 --python tools/les_pipeline/contract_export.py -- export --out /tmp/les-delivery
(cd tools/les_pipeline && python -m unittest -v test_contract_export.py)
```
On Claude's branch or a future owner-approved combined worktree:
```sh
godot --headless --path . --editor --import
godot --headless --path . -s res://systems/les_pipeline/validate_block.gd -- \
  --manifest=/tmp/les-delivery/manifest.json --json=/tmp/les-delivery/validation.json
```

## Answers to the seven contract questions (proposal for Claude)

1. **Shared materials and atlas:** yes. Canonical shared opaque atlas with content-hashed material identity; block-specific atlas for unique facades/storefront signage when necessary. Keep compatible render state/sampler/UVs. Transparency/emissive may require separate materials. Pack 128–512px textures; do not assume same shared_key magically batches GLBs. Runtime/compiled block batching must be measured with real assets; retain independently replaceable source assets and hero overrides. Pilot shares a single untextured material intent.
2. **Modular vs merged:** one GLB per building, separate named shopfronts/fire escapes; bake repeated geometry within the building where practical. Block-level batching is derived and rebuildable, never the editable source. Defer MultiMesh/components list until profiling.
3. **Courtyard holes:** add explicit footprint_holes_en_m with opposite winding and validation, triangulation, collision and edge metadata for inner rings. Do not split a real building into artificial IDs to evade a hole. Current 0.1 export fails closed on holes and multipart records; not implemented here.
4. **Placeholder BINs:** allow doitt:<id> where no unique valid BIN exists; preserve original BIN/BBL/DOITT as metadata. For multiply represented parts decide explicit part IDs with stable building grouping; never reuse placeholder BIN or lot BBL as identity. Schema/validator extension needed.
5. **Multiple fronts:** primary consecutive frontage remains anchor; edge classifications support additional street-facing walls; propose explicit secondary frontage groups if needed for multi-edge shops. One lot can hold multiple buildings; BBL is grouping, not primary key.
6. **Variants:** defer seasonal art, reserve optional emissive night window material flags. Use named authored shop overrides for signage; do not introduce time-of-day dependencies in renderer until needed.
7. **Blender:** 4.3.2 production baseline (used in both upstream exports); Claude's fixture generator was tested on 5.3.1. Keep fixture compatibility where possible; pin versions in test records.

## Next gate

Use the Mapillary token to check exact facade coverage without downloading or sending it until rights/review; owner photos are a targeted fallback, not a requirement to walk the entire LES. Need user-approved compliant references and Gemini API access before running the real facade/image-generation pipeline. Current agent has no credentials, and no billable calls were made. No need to merge anything for Claude to test these files. After approval reconcile branches and migrate independently of the M08 grid.
