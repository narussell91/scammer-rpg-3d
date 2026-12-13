# Broome Street and Orchard Street — world handoff

Milestone M01 greybox for Scammer RPG II. A human-scale probe can stand on the sidewalk by Luke's NYC, cross both streets, and walk into a wall instead of through it. The buildings are extruded NYC footprints. This is not a finished Lower East Side, and it is not visually approved.

## What is in the scene

- Scene: `res://world/lower_east_side/broome_orchard.tscn`
- Root: `Node3D` (`BroomeOrchard`)
- Direct child: `PlayerSpawn` (`Marker3D`) on the sidewalk beside the estimated Luke's entrance
- Spawn: `(-18.704, 0.1524, -0.438)` meters, facing approximately east along the facade (`forward` about `(0.9997, 0, 0.0234)`, `rotation_y` `-1.594208`)
- Entrances: `Entrances/lukes`, `Entrances/bar_valentina`, `Entrances/dudleys`, `Entrances/sunday_to_sunday`, `Entrances/kallmeyer`
- Visual meshes: `world/buildings/generated/buildings.glb`, `world/streets/generated/streets.glb`
- Collision: `world/lower_east_side/world_collision.gd` builds one static trimesh body per mesh when the scene enters the tree. Layer 1, mask 0. Measured runtime: 823 nodes, 269 static bodies.

The shared `project.godot` was not edited. It still requests Forward Plus and Jolt. Screenshots were taken with `--rendering-method gl_compatibility --rendering-driver opengl3`. Physics checks used the project's Jolt setting.

## Coordinates

Working CRS is EPSG:32118 (NAD83 / New York Long Island, meters). NYC publishes the same state plane as EPSG:2263 in US survey feet. EPSG:26918 was not used.

Origin is the CSCL centerline intersection of Broome Street and Orchard Street nearest 261 Broome:

- longitude `-73.9902347`, latitude `40.7181323`
- easting `300825.093` m, northing `61237.991` m
- Godot: `x = easting - origin_easting`, `y = height above the flattened ground`, `z = -(northing - origin_northing)`
- State-plane residual at the origin was 0.0 m
- Inverse is in `world/geography/WORLD_ORIGIN.json` and `tools/geography/crs_util.py`

Streets keep the surveyed orientation. They are not snapped to the axes. The slice is about 256.5 m east-west by 231.8 m north-south because every footprint that intersects a 95 m radius is kept whole.

Building bases are flattened to y = 0. Recorded NAVD88 ground elevations in the slice span 2.44 m (median 38 ft). Sidewalks have no survey height, so the grade is not modeled. Each building's `ground_elevation_ft` stays in the building register.

## Geography

| Source | Role |
| --- | --- |
| NYC Building Footprints `5zhs-2jue` | Footprints, BIN, `height_roof` in feet above ground |
| NYC Planimetric sidewalks `52n9-sdep` | Sidewalk polygons |
| NYC Planimetric roadbed `i36f-5ih7` | Road polygons |
| NYC CSCL centerlines `inkn-q76z` | Street names and the intersection origin |
| NYC GeoSearch / PAD | Address points used to pick buildings |

OpenStreetMap was not merged into the meshes. Two OSM points are stored as supplementary address evidence and stay under the ODbL. Attribute the City of New York, Office of Technology and Innovation, for the planimetric geometry. Details, request URLs, and the retrieval time (2026-12-13) are in `world/geography/SOURCE_MANIFEST.json`.

71 buildings, all feature code 2100. Every kept height is `height_roof` feet times 0.3048. No provisional heights were needed. Road and sidewalk polygons were cut back 0.04 m from footprints. Measured overlap with buildings is 0 m². Sidewalk height is an estimated 6 inch curb (0.1524 m), with a 1 m ramp down to a road surface at y = 0. The ramp is an estimate, not a surveyed curb.

## Businesses

All in-scope doors are estimated. The address point was snapped to the street-facing footprint edge and then onto the sidewalk. Nobody surveyed the door.

| ID | Status | Building | Note |
| --- | --- | --- | --- |
| `lukes` | estimated, medium | `bin:1005447` | 261 Broome. PAD BIN matches the corner footprint. Broome-facing wall uses material `lukes_storefront_placeholder`. No texture. |
| `bar_valentina` | estimated, medium | `bin:1005447` | 85 Orchard. Same PAD point and BIN as 261 Broome. Orchard face of the same corner building. |
| `dudleys` | estimated, medium | `bin:1005447` | Published at 85 Orchard. Same footprint, a different point on the Orchard face. Not a second surveyed entrance. |
| `sunday_to_sunday` | estimated, medium | `bin:1005274` | 88 Orchard, east side of the street. |
| `kallmeyer` | estimated, medium | `bin:1005448` | 83 Orchard, from the business address plus PAD. |
| `scarrs` | out of scope | `bin:1003865` | 35 Orchard. Outside the slice. |
| `leisure_centre` | out of scope | `bin:1075619` | 48 Hester. Outside the slice. |

The legacy sheet `priority-facades.png` is a multi-shop illustration. It was not applied.

## Collision

Authored `ConcavePolygonShape3D` arrays in the scene file did not collide under Jolt, including a single upward triangle copied out of the road mesh. The same faces created with `Mesh.create_trimesh_shape()` did collide. The scene therefore instances the GLBs and builds static bodies from those meshes at ready. The visual mesh and the collider are the same faces.

Player integration: put the body on layer 2 and mask 1. World static bodies are layer 1 and mask 0. Do not change the project physics settings from this branch.

Headless probe (capsule radius 0.3 m, height 1.8 m, feet at the origin of the body):

- Rested at the spawn, y = 0.1524, ground ray hit
- Reached a point on each of the four street arms and stayed near y = 0.04
- Walking from the Luke's marker into that footprint stopped 12.15 m short of the interior point, and a chest-height ray hit a wall

This was not an interactive playtest with the game character.

## Reproduce

From the repository root, with Blender at `/Applications/Blender.app` and Godot at `/Applications/Godot.app`:

```bash
python3 -m venv tools/geography/.venv
tools/geography/.venv/bin/pip install -r tools/geography/requirements.txt
tools/geography/.venv/bin/python tools/geography/fetch_geography.py
tools/geography/.venv/bin/python tools/geography/normalize_geography.py
tools/geography/.venv/bin/python tools/art/build_environment.py
tools/geography/.venv/bin/python tools/art/export_environment.py
tools/geography/.venv/bin/python -m unittest tests.world.test_geography -v
/Applications/Godot.app/Contents/MacOS/Godot --headless --path . -s res://tests/world/validate_world.gd
/Applications/Godot.app/Contents/MacOS/Godot --path . --rendering-method gl_compatibility --rendering-driver opengl3 --display-driver macos --audio-driver Dummy -s res://tests/world/capture_views.gd
```

`fetch_geography.py` reuses `world/geography/raw` unless `--fetch` is passed. Cached GeoSearch already includes `kallmeyer_address` (`83 Orchard Street`). A later fetch fills any missing geocode key without deleting the others.

Godot used here: `4.8.stable.official.6b1d9928d`. Blender: `5.3.1`.

## Evidence

`docs/world/screenshots/v01_overhead_geographic_reference.png` is a Python plot of the source polygons, north up. It is not a Godot view.

`v02` through `v09` are Godot Compatibility screenshots, 1280×720. `v08` draws a test-only 1.8 m capsule at the Luke's marker. `v09` draws a test-only sphere at the spawn. Neither marker is in the world scene.

## Known flaws

- Greybox colors only. Luke's facade is a replaceable material, not a storefront.
- Door positions are estimates. 261 Broome and 85 Orchard share one PAD coordinate and one footprint.
- Ground is flat. The 1 m curb ramp is an estimate and also slopes the building side of each sidewalk.
- Gaps between the sidewalk and the building face were not filled. Two courtyard holes were filled as provisional ground.
- Adjoining buildings do not get a wall on the shared edge. Street-facing walls stay.
- Street-level frames show dark triangular shading and thin lines where the ramp meets the road. Overhead topology is connected, and the probe did not fall through.
- The corner screenshot crops the roof of the 23.4 m building at BIN 1005447.
- Centerlines are CSCL, not the bulk LION file.
- Visual approval is false.

## Integration

Instance `res://world/lower_east_side/broome_orchard.tscn`. Read `PlayerSpawn` for position and heading. Read `Entrances/<business_id>` for markers. Leave interaction, the player, and `project.godot` to the game foundation. Do not treat this greybox as approved art.

Base commit: `1404a6a58c947b5b00986d4996e3475de024a2d5`. The delivery commit is the commit that adds this file. Its hash is not stored here, because the hash includes this file.
