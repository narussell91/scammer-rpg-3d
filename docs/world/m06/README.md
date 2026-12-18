# M07 street layout

Twelve playable 30 × 96 m blocks surround a 14 m intersection measured between building faces. Each sidewalk takes 3 m, leaving an 8 m roadway. The dimensions are design choices. This scene uses its own coordinate system. Never apply this layout to the surveyed meshes or reuse a saved position from an earlier world.

## Game grid

The game compresses cross streets to a regular grid. Addresses determine placement by block and side. Distances along a facade are art estimates. Broome and Orchard is the origin, +X is east and +Z is south.

| West to east | Allen | Orchard | Ludlow | Essex |
| --- | --- | --- | --- | --- |
| X in metres | −44 | 0 | 44 | 88 |

| North to south | Z in metres | Nearby storefronts |
| --- | ---: | --- |
| Delancey | −110 | Northern edge |
| Broome | 0 | Luke’s at 261 Broome, west of Orchard. South of Broome on Orchard, look for Dudley’s and Bar Valentina at 85, Kallmeyer at 83 and Sunday to Sunday opposite at 88. |
| Grand | 110 | Colbo at 51 Orchard, south toward Hester |
| Hester | 220 | Leisure Centre at 48 Hester east of Ludlow. Scarr’s at 35 Orchard south toward Canal. |
| Canal | 330 | Le Dive at 37 and Clandestino at 35 on the north side east of Ludlow |

Red Table, Corner Cafe and Low Key are the existing in-game signs for Dudley’s, Le Dive and Clandestino. Stable interaction IDs are dudleys, corner_cafe and narrow_bar. The placement tables in tools/art/m06/build.py control the corners, storefront order and entrance addresses.

## Model ownership

- Edit the authored storefronts in tools/art/m05/. These are the source studies from feature/m05-location-assets, adapted for Blender 4.3. The batch exporter evaluates the frame, sign, display, door, fixtures and masonry collections at native scale. It omits optional glass, outdoor furniture and preview geometry. A new batch overwrites generated GLBs. Keep hand-edited work in art_source/ and export it separately.
- tools/art/m06/build.py owns each lot, its yaw, opening height and local entrance offset. Fronts use +Z out toward the sidewalk. The shell leaves a ground-floor opening for each authored insert. The lot width includes the entire shop. Update SHOPS when the source changes. Corner models include a left return.
- The M02 mesh and texture utilities supply the upper floors, fire escapes and generic infill. Shells in kit/ and inserts in shops/ can have matching filenames. The tenth shop reuses assets/models/businesses/fit_kallmeyer.glb.
- Red Table occupies the dudleys gameplay slot. Corner Cafe and Low Key are provisional names. Businesses respond to interaction. Interiors are visual only. World collision uses rectangular building, pavement and road shapes. Backdrop buildings are outside the playable area. Street fixtures are decorative.
- M07 reuses the M06 file paths and replaces the active scene on this branch. The M05b comparison world uses its own [installer](../m05/FRONTAGE_FIT.md) and the game argument `--world=res://world/lower_east_side/broome_orchard.tscn`.

## Rebuild from the repository root

Use Blender 4.3.2 for the first command. Skip it for layout-only edits. The second uses Python with numpy, shapely, mapbox-earcut, pygltflib and Pillow 10.1 or newer.

```sh
blender -b --python-exit-code 1 --python tools/art/m06/export_shops.py
python3 tools/art/m06/build.py
godot --headless --editor --import
godot --headless --fixed-fps 60 -s tests/world/validate_m06.gd -- --new-game --save-path=user://m07_smoke.json
godot --headless --fixed-fps 60 -s tests/world/validate_m07.gd -- --new-game --save-path=user://m07_smoke.json
```

Godot keeps embedded textures inside the imported models by default for new scenes. Existing explicit import settings take precedence. Historical PNGs may be referenced by other worlds. Do not delete those in bulk.

The smoke test crosses Broome using player movement, then places the player near each door to check floor, wall, focus and interaction. The M07 test checks the address positions and runs from spawn down Orchard to Canal, then east to the narrow bar. The README screenshots are Blender studies of the earlier M06 layout. Check camera clipping, performance, sidewalk clearance and the full Coffee Run on a desktop before merging.
