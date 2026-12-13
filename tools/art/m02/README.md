# M02 asset production

This branch owns tools/art/m02/ and generated assets/models/street/. Do not replace geographic meshes, collision, entrance markers or gameplay here.

## Street props batch 01
From the repository root on macOS:
```sh
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tools/art/m02/generate_street_props.py
```
The generator deletes objects in its current scene between assets; use the factory-startup background command, never run in an open working model. It exports seven individual GLBs and a manifest with measured triangle counts and dimensions in Godot axis order. Original procedural geometry, flat materials, no external textures. Origin at ground center; Blender -Y front becomes glTF +Z. Traffic signal lenses are decorative, not animated. These are generic NYC-inspired designs, not surveyed replicas.

## Acceptance before placement
- Run generator successfully; inspect all seven outputs and budgets.
- Import into Godot Compatibility renderer; inspect scale, materials, pivots and silhouettes.
- Commit generated GLBs and manifest only after review.
- Grok owns placement, collision policy and world modifications. Avoid obstructing walkable sidewalk widths or entrance markers; use simple collision proxies only where appropriate.
- No claim of runtime or visual validation until actually performed.

## Next building batch
Refactor approved tenement V3 and corner studies into footprint-aware facade modules. Keep source footprints and collision authoritative, derive facade width and height from geography, and flag nonrectangular lots rather than stretching a rectangle to fit. Use repeatable image-based brick textures and consolidated geometry for glTF; preserve material variation and deterministic seeds. Validate one real building before bulk placement.
