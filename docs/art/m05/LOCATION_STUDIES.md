# M05 — Three location studies (asset handoff)

**Branch:** feature/m05-location-assets; target: integration/m05-hero-block.
**Status:** provisional editable studies, not site surveys, no owner visual approval and no production placement.
These are based on Nate's three Nano Banana references (blue corner cafe, narrow dark bar, red corner restaurant). Fictional names are intentionally used while venue participation and signage are unresolved.

## Reproduce on macOS
From the root of the asset worktree, with Blender 4.x installed:
```bash
BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
for asset in narrow_bar corner_cafe_blue corner_restaurant_red; do
  "$BLENDER" --background --factory-startup --python-exit-code 1 \
    --python tools/art/m05/generate_location_studies.py -- \
    --asset "$asset" --revision v003 --export-study --render || break
done
```
Use `--cpu-render` when graphics rendering fails. Omit `--render` to build source and GLBs quickly. Default output `art_source/blender/m05/<asset>/`; use `--out /absolute/directory` to keep outputs elsewhere. Revisions refuse overwrite, including partial builds; select a new revision for iteration. Save manually revised Blender files under a distinct artist filename. Preview camera and sidewalk remain in the .blend only. Generator textures are packed 256px first-pass diffuse maps; replace or paint localized age, grime and signage on artist copies.

## Export groups / contract
- `<asset>_v003_ground.glb`: masonry at street level, shop framing, signage and shallow display. No full accessible interior.
- `<asset>_v003_upper.glb` (corners): volumetric upper masonry, roof, windows, cornices, fire escapes and AC units. Only substitute after matching surveyed footprint and height.
- `<asset>_v003_props.glb` (corners): furniture, planters and umbrellas, positioned for concept layout. Treat as movable dressing, not a fixed sidewalk attachment.
- Each group shares the same origin; instantiate at identical local transform before adjusting props independently. Blender axes X right, -Y street, Z up. glTF/Godot X right, +Z street, +Y up. Origin is front facade center at ground level, units meters. JSON reports include Blender-space evaluated bounds and triangle counts. Godot conversion (x,y,z) -> (x,z,-y). 
- Glass is omitted from the study GLB; layer restrained glazing only after artist approval. No NPCs, lamps/cameras, preview slab or collision in export. Keep existing Godot interaction markers and collision until correct fit has been verified.
- Door centers in report are provisional reference positions, not navigation markers; corner return positions use the Blender convention. Keep actual entrance IDs and measured coordinates.
- No assumption that a concept venue lies inside playable geographic coverage. Grok's placement audit determines suitable building/frontage IDs; otherwise hold assets for later map expansion or use as fictional variants with approval. Never stretch an entire building, erase tenant entrances, or move a surveyed footprint just to fit an art study.

## Review before integration
The designs are intentionally editable and not final. Current storefronts need more localized weathering, believable glass, richer interiors, and signage/art approval. Upper floors and fire escapes are low-poly conceptual architecture, not surveyed construction. Complex corner upper/prop sets may exceed the canonical 800–2500 triangle chunk target. Optimize with atlas/mesh merging where evidence warrants it rather than sacrificing silhouette or imposing browser-specific limits. The authored storefront skill and JSON in this branch remain canonical. Review at pedestrian height in game after import, including front/return views, clear door paths, party-wall continuity, and unchanged game state.

## Handoff
Grok owns permanent world placement, surveyed fit and replacement boundaries. Claude owns visual checks, world tests and regressions. No new production game assets are registered here; source generators and measured validation docs are sufficient to regenerate and inspect local studies. No main or integration branch changes made.

v003 exports evaluated temporary copies: static ground and upper components each batch into one multi-material mesh. The props group keeps seven independently movable seating/planter clusters for each corner asset. Authored source meshes are not joined or replaced. The v002 isolated renders demonstrate identical source geometry before the batching pass; v003 is the recommended export revision.

## Measured validation (Linux)
Blender 4.3.2 built all three v003 source files and seven GLBs without render dependency. Godot 4.8 imported all seven in a clean isolated Compatibility project (exit 0); the validator instantiated each (exit 0). Triangle counts and AABBs match v002 within 5 mm. Mesh instances dropped from 1439 to 19; this is an instance-count reduction, not a measured FPS or draw-call benchmark. Surface counts and model bounds are in LOCATION_STUDIES_VALIDATION.json. All three v002 CPU renders were visually inspected. No full game launch or macOS run was performed. To reproduce the isolated check, copy the seven GLBs into an empty Godot project's models directory and copy tools/art/m05/validate_location_exports.gd into its root, then run:
```bash
godot --headless --path /path/to/fixture --editor --import
godot --headless --path /path/to/fixture --script res://validate_location_exports.gd
```
Review imports for errors independently, even when the editor returns status zero.
