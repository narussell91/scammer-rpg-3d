# M06 street layout

Four playable 30 × 96 m blocks surround a 14 m intersection measured between building faces. Each sidewalk takes 3 m, leaving an 8 m roadway. The dimensions are design choices. This scene uses its own coordinate system. Never apply this layout to the surveyed meshes or reuse a saved position from an earlier world.

## Model ownership

- Edit the authored storefronts in tools/art/m05/. These are the source studies from feature/m05-location-assets, adapted for Blender 4.3. The batch exporter evaluates the frame, sign, display, door, fixtures and masonry collections at native scale. It omits optional glass, outdoor furniture and preview geometry. A new batch overwrites generated GLBs. Keep hand-edited work in art_source/ and export it separately.
- tools/art/m06/build.py owns each lot, its yaw, opening height and local entrance offset. Fronts use +Z out toward the sidewalk. The shell leaves a ground-floor opening for each authored insert. The lot width includes the entire shop. Update SHOPS when the source changes. Corner models include a left return.
- The M02 mesh and texture utilities supply the upper floors, fire escapes and generic infill. Shells in kit/ and inserts in shops/ can have matching filenames. The tenth shop reuses assets/models/businesses/fit_kallmeyer.glb.
- Red Table occupies the dudleys gameplay slot. Corner Cafe and Low Key are provisional names. Businesses respond to interaction. Interiors are visual only. World collision uses rectangular building, pavement and road shapes. Backdrop buildings are outside the playable area. Street fixtures are decorative.
- M06 replaces the active scene on this branch. The M05b comparison world uses its own [installer](../m05/FRONTAGE_FIT.md) and the game argument `--world=res://world/lower_east_side/broome_orchard.tscn`.

## Rebuild from the repository root

Use Blender 4.3.2 for the first command. Skip it for layout-only edits. The second uses Python with numpy, shapely, mapbox-earcut, pygltflib and Pillow 10.1 or newer.

```sh
blender -b --python-exit-code 1 --python tools/art/m06/export_shops.py
python3 tools/art/m06/build.py
godot --headless --editor --import
godot --headless --fixed-fps 60 -s tests/world/validate_m06.gd -- --new-game --save-path=user://m06_smoke.json
```

Godot keeps embedded textures inside the imported models by default for new scenes. Existing explicit import settings take precedence. Historical PNGs may be referenced by other worlds. Do not delete those in bulk.

The smoke test crosses Broome using player movement, then places the player near each door to check floor, wall, focus and interaction. The screenshots are Blender lighting studies. Check camera clipping, performance, sidewalk clearance and the full Coffee Run on a desktop before merging.
