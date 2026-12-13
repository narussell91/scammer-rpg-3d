# M02 environment handoff

Completion: **PASS_TECHNICAL_PENDING_OWNER_VISUAL**

Owner visual approval: **false**. The notes below are the implementing agent's reading of Godot frames, not Nate's approval.

Branch: `feature/m02-environment`. Base: `5be28e4cd0f7ea74df3277f50af073e207ebabe9`. This file is part of the commit that contains the work. `git rev-parse HEAD` on this branch is the head SHA. Do not merge into main.

## What shipped

The 71 surveyed footprints are still the collision shells (`BuildingVisual` is hidden and stays in `authoritative_collision`). Visible architecture is `world/buildings/generated/m02/facades.glb`: one mesh node per BIN, built on the real footprint edges, 191085 triangles, 21136748 bytes, 16 materials. Streets keep the surveyed mesh, with repeatable asphalt and concrete textures whose normals are forced up so the triangulation does not shade. 207 props sit on the sidewalk. Poles and tree trunks are boxes. Everything else is decorative.

Geographic east/north becomes Godot once: `(x, y, z) = (east, up, -north)`. Props face +Z (`atan2(dx, dz)`). The player and camera still face -Z (`atan2(-dx, -dz)`). Those helpers are pinned by tests.

## Coverage

71/71 buildings, each with a style-register row and a facade node. Archetypes after the party-wall fix: corner_mixed_use 22, midblock_mixed_use 33, exception 8, narrow_tenement 6, residential_tenement 2. No building remained `commercial_loft`; the one previous loft lost that label when a long edge stopped being classified as a single street frontage.

Source SHA256 values were re-read and match the contract inputs (buildings, entrance edges, both registers, world origin, mesh metrics). Entrance marker transforms were not edited.

## How to run

From the repo root, Godot 4.8.stable.official.6b1d9928d:

```sh
# Fixture world, unchanged default
/Applications/Godot.app/Contents/MacOS/Godot --path .

# Surveyed block
/Applications/Godot.app/Contents/MacOS/Godot --path . -- --world=res://world/lower_east_side/broome_orchard.tscn
```

Rebuild, if the geography inputs are unchanged:

```sh
tools/geography/.venv/bin/python tools/art/m02/classify_frontages.py
tools/geography/.venv/bin/python tools/art/m02/build_facades.py
tools/geography/.venv/bin/python tools/art/m02/place_props.py
```

Blender 5.3.1 produced the 27 kit GLBs earlier in this task (`--background --factory-startup --python-exit-code 1` on `generate_street_props.py` and `generate_environment.py`). Those rectangular modules are a library. They are not placed as boxes on the lots. This later pass parsed the GLBs and did not re-export them.

## Tests that ran

| Check | Result |
|---|---|
| `tests.world.test_m02_geometry` | 13 passed |
| `tests.world.test_geography` | 7 passed |
| `validate_world.gd` | scene, rays, spawn, four arms, building stop: pass |
| `validate_m02.gd` | fixture, world launch, 87 proxies and 0 facade trimeshes, five business ids once each, camera frame, sprint on four arms, building stop, five `entry_requested` emissions, 400° yaw, zoom: pass |
| `tests/game/run_tests.gd` headless | 17 results, 0 FAIL. G14 mouse-capture is NOT_RUN on headless and is not counted as a pass |
| Godot import | exit 0 |
| Street captures | 14 PNGs, 1280×720, Compatibility, Apple M5 Pro |
| Performance route | 1803 frames, 30.0 s, median 60.1 fps, p95 17.2 ms |

The west street camera was first placed inside a building at `(-30, 1.65, -2)`. It was moved onto the road at `(-22, 1.65, -8)` and the set was recaptured. Use the PNGs from that recapture.

## Visual gates (agent, not owner)

| Gate | Result | Evidence |
|---|---|---|
| V01 overhead matches the irregular plan | PASS | `screenshots/01_overhead_godot.png` |
| V02 four arms have walls on both sides | PASS | `02`–`05` |
| V03 Luke / Bar Valentina / Dudley's are one corner volume | PASS | `06_corner_godot.png`, `07_lukes_godot.png`, `08_orchard_shops_godot.png` |
| V04 paired windows, separate tenant door, believable scale | PASS, with the shop-glass flaw below | `07`, `11` |
| V05 fire escapes read as landings and stairs | PASS as an agent read of the frames, not a triangle match to the study | `06`, `11`, `12` |
| V06 brick courses in Godot, no missing materials | PASS | `11_windows_godot.png` |
| V07 corners, sides and roofs are 3D | PASS | `12_oblique_godot.png`, `01` |
| V08 road and sidewalk are continuous and unpainted | PASS. No crosswalks were invented | `02`, `04`, `05` |
| V09 props are grounded and doors still work | PASS. See placement limits | `13_furniture_godot.png` and the entrance test |
| V10 light is readable | PASS as an agent read. Shade on some storefronts is heavy | `07`, `02` |
| V11 no billboards or missing shells in the stills | PASS for those stills. Popping was not filmed as its own orbit | `12`, the street set |
| V12 fascia is neutral | PASS. No shop names were painted | `07`, `08` |

Study renders in `docs/world/m02/study_previews/` are Blender inspection, not runtime evidence.

## Performance

Desktop, 1280×720, Compatibility, Jolt, Apple M5 Pro, OpenGL 4.1 Metal. Street-level route, eye height 1.65 m, FOV 65, 3 s warmup then 30 s. Numbers are in `performance.json`.

Met: median 60.1 fps, p95 frame 17.2 ms (targets 60 fps and 25 ms), visible primitives median 106738 (target 200000), texture memory 10.3 MiB (target 64).

Not met: draw calls median 730, p95 1015 (target 200, review 350). Each building is its own mesh with one primitive per material, and Compatibility did not batch those across meshes. Frame time still hit the desktop budget, so the meshes were not fused. Fusing to one mesh per material would cut draws and drop per-building culling.

There is no M01 frame-time route on this machine. The greybox counts in `docs/world/HANDOFF.json` are the previous mesh baseline only.

Web: `Godot --headless --export-release Web` failed because the project has no `export_presets.cfg`. No web frame time was measured. Desktop numbers are not a web result.

## Exceptions and flaws

- Party-wall classification used to let a corner sample paint a whole edge as party, which hid facades nobody else drew. Segments now take their class from the interior samples, and a party hit must lie on the neighbor boundary. Undrawn party edges have a drawn counterpart on the neighbor.
- Outdoor dining was not placed. No sidewalk interval cleared 4.5 m, stayed 6 m from a door, and stayed out of the road.
- The dumpster GLB is in the kit and is not instanced. There is no surveyed pad. Its glTF node carries the Y-up rotation; the geometry test applies that node before checking the ground.
- Rooftop tanks are a generic box on some roofs (`BIN % 5 == 0`, tall enough, large enough). They are not a survey of water towers.
- Shop glass is one dark pane. The Luke's awning reads nearly black in the sun angle of view 07 even though the texture is the green swatch.
- Tree canopies are low poly and can read close to a facade even when the trunk clears the 2.8 m test.
- Two traffic signals at Broome/Orchard are `generic_estimate`, on the sidewalk, not a surveyed pole. Sign blades are unlettered. Street names are in `PLACEMENT.json` only.
- No crosswalks, bike lanes, or traffic-direction markings.
- The first performance frame logged a `look_at` before the camera was in the tree. The recorded 1803 frames followed that.

## Interfaces left alone

`game/main.tscn` still loads the fixture. `--world=` loads Broome/Orchard. If the fixture marker path is missing, `main.gd` also tries `Entrances` and `EntranceMarkers`. Player, camera, and interaction scripts were not redesigned. Spawn and the five entrance transforms are unchanged.
