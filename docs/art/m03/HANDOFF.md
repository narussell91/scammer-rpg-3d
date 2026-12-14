# M03 storefront batch 01

Status: generator committed; Blender execution and visual validation pending.
Owner accepted the generated storefront concepts for provisional in-game use, not as surveyed photographs or final model approval.

## Build
From repository root, in a disposable Blender process:
```sh
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tools/art/businesses/generate_storefronts.py
```
Optional JSON overrides keyed by business ID, with width, height, door (fraction from left), bays:
```sh
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tools/art/businesses/generate_storefronts.py -- --spec-overrides /path/to/overrides.json
```
Each run resets the Blender scene between assets. Do not execute within an active modeling session.

Outputs: five editable .blend files under tools/art/businesses/source/, five GLBs under assets/models/businesses/, original PNG textures under assets/textures/businesses/, and MANIFEST.json only after successful generation of all five assets. Packed textures in source files. Commit generated outputs after inspecting Blender and Godot. Source directory is already beneath tools/.gdignore on main.

## Placement
No global coordinates authored. GLB local X right, Y up, +Z outward, ground baseline midpoint origin. Match exact commercial interval, regenerate width/door fraction instead of scaling the entire model, preserve tenant doors and upper geometry. BIN 1005447 contains Luke's, Bar Valentina and Dudley's: never place three full building shells or let their intervals overlap. Dudley's and Sunday to Sunday primary modules only; additional corner-return modules require actual frontage measurements. Existing marker transforms remain authoritative for gameplay but are estimated door positions.
 
## Provenance and limitations
Business identity/address sources: https://lukes.store/pages/about-luke ; https://barvalentinanyc.com/ ; https://www.dudleysnyc.com/ ; https://sundaytosundaynyc.com/ ; https://kallmeyer.nyc/shop .
These are not photographic verification of the facade. Prior generated concept images are not photographs. Layouts, sign lettering, colors and widths remain provisional. No source photographs embedded. Painted bitmap lettering is not exact brand typography. Interior illusion is an opaque stylized display texture, not an interior scene. Grime and sticker residue are stylized, not documented tags. No sidewalk litter authored here; world owner controls placement and collision. No final character/clothing assets.

Acceptance: run Blender, inspect bounds and actual triangle/material budgets, render front and oblique views, import GLBs in Godot, inspect signs, texture readability, door alignment and scale. No tests claimed here. No owner approval of 3D assets yet.
