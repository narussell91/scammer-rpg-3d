# M03 urban detail kit
Status: source generator committed; Blender execution and visual approval pending.
Build from repository root:
```sh
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tools/art/businesses/generate_urban_details.py
```
Outputs 19 editable BLEND files, 19 GLBs, 12 transparent decal textures, two street-sign textures and DETAIL_MANIFEST.json. All outputs are provisional original generic art. This is a separate library; do not overwrite the business MANIFEST.json or M02 assets.

Placement guidelines for integration owner:
- Preserve surveyed surfaces, building edges, business marker transforms and the existing M03 world changes. No new global placements are authored here.
- Selectively replace existing M02 trash cans and trees rather than double-instancing them.
- Intercoms: on tenant entrance jamb, bottom 1.10–1.25 m above local sidewalk, front +Z outward; avoid retail doors unless reference supports it.
- Street signs: use actual intersection names and surveyed street tangents; the blades are orthogonal in the source prototype, rotate each to match local road orientation if necessary. Pole position remains estimated.
- Trash: cluster near service edges and existing curbside collection areas; keep entrance approaches clear. Avoid repeated evenly spaced piles.
- Litter: deterministic sparse clusters near curbs, bins and drains; keep sidewalks readable; instance by asset/material and spatial chunk. Decorative only.
- Manholes and storm drains: place flush or slightly above actual surface to avoid z-fighting; do not cut collision holes. Locations provisional unless surveyed.
- Trees: replace existing instances only after clearance check; simple trunk proxy, never canopy trimesh. Keep door sight lines and pedestrian clearances.
- Tags/stickers: sparse, fictional markings on appropriate utility boxes, shutters, poles and lower party walls; bake into existing textures where feasible or use alpha scissor with depth offset. No collision; avoid excessive alpha-blended draw calls. Do not represent any specific real business as actually vandalized.
- Keep 1.5 m target clear pedestrian path where sidewalk geometry permits; if insufficient room omit the prop. Do not change curb or facade geometry to accommodate a prop.
- Reuse existing rendering budgets; measure before/after using same M03 route. Do not instantiate every kit item merely because it exists.
- Review actual Blender/Godot renders, triangle budgets, UVs, pivot alignment, street-sign legibility and decal alpha before publishing. No runtime test claimed at this stage.
