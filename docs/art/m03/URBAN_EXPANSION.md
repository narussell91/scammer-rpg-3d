# Urban expansion: batch 03
Status: source authored, Blender execution and visual review pending. 57 model definitions and 24 weathering decal definitions. No geography, gameplay, or other agent files modified.

Run from repository root:
```sh
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tools/art/businesses/generate_urban_expansion.py
```
Requires the earlier generate_urban_details.py and generate_storefronts.py scripts in the same directory. Writes editable BLEND source files under tools/art/businesses/source/urban_expansion, runtime GLBs and EXPANSION_MANIFEST.json under assets/models/businesses/urban_expansion, and PNGs under assets/textures/businesses/urban_expansion. Do not execute in an open modeling session. Inspect all results; source definitions are not verified binaries. Model budgets are caps, not measured values.

## Integration
- Vehicles are static generic archetypes, not traffic or physics systems. Align longitudinal axes to street tangent; car front +Z; bicycles are longitudinal along X. Preserve travel lanes, hydrant clearance, crosswalks and door approaches. Use simple collision proxies only after clearance tests.
- Cellar doors, grates and markings require actual ground contact; never create collision holes or cover tactile/curb ramps. Crosswalks and one-way signs require verified orientation or explicit estimate. Generic sign labels are not a claim of actual parking rules.
- Mount wall modules using actual facade normals and local sill/jamb elevations. Roof tanks and hatches need surveyed roof height and sufficient area. Scaffolding must leave a navigable path, and its location is fictional unless supported by reference.
- Place commercial furniture only if clear pedestrian routes remain; do not invent outdoor dining at a named establishment as a factual claim.
- Bake or batch weathering decals; keep sparse and irregular, do not use Godot Forward+-only decals. No decal collision.
- Use existing M03 batching/MultiMesh approach and measure the combined scene on the same route. Avoid loading unused kit models in the browser export. Preserve business and gameplay interfaces.
- Validate actual exported bounds, normals, UVs, material count, pivots, and mesh budgets; render front and oblique contact sheets before placement. Repair any generator failures before committing binaries. Do not label unrun tests PASS.

## Exclusions
Audio assets and actual sound recordings are not included. No characters, clothing, traffic simulation, functional utility systems, or real business interiors. Asset geometry and weathering are stylized prototypes, not verified surveys. No actual brand logos or copied graffiti.
