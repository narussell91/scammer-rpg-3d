# M05 editor workflow — authored locations

Place a hero asset by adding a node. Do not edit `STOREFRONT_SLOTS.json` or the generated facade GLB to keep a transform. Those files are rewritten by `tools/art/m02/classify_frontages.py` and `tools/art/m02/build_facades.py`.

## Scene

Open `world/lower_east_side/broome_orchard.tscn`. Under `AuthoredPlacements`, add a `Node3D` and attach `world/lower_east_side/authored_placement.gd`.

The node transform is the override: position, rotation, and scale. Move it in the editor. Save the scene. Regeneration of facades, slots, and urban dressing does not overwrite this file.

Set:

| Export | Use |
| --- | --- |
| `location_id` | Stable place name, such as `lukes`. Not a gameplay id rename. |
| `building_id` | `bin:<map-pluto id>`, such as `bin:1005447`. |
| `asset_group` | `ground`, `upper`, or `props`. |
| `asset_scene` | An imported GLB, or an editable scene that instances a GLB. |
| `replaces` | Generated ids to hide. Empty means additive: the generated mesh stays. |
| `enabled` | Off keeps the node but hides nothing and instances nothing. |
| `ground_height_m` | Ground-floor band. Default 3.7. Used when an upper replacement names a `bin_`. |

`authored_placement.gd` is a tool script. In the editor it instances the asset as a child named `Asset` and assigns owners so the preview can be saved. Do not author transforms on `Asset`. The placement node owns the transform.

## Asset contract

Incoming models are GLB, meters, Godot +Y up. The front of a storefront is local +Z. The origin is the center of the storefront at ground level. Yaw that sends local +Z along a world direction `(x, 0, z)` is `atan2(x, z)`.

Collision stays on the surveyed building extrusion. Do not put a `StaticBody3D` on the authored visual. If a prop needs its own collision later, that is a separate body, not a replacement of the footprint.

Groups:

- `ground` replaces one storefront interval. `replaces` accepts `storefront_lukes` or `lukes`. The adapter skips that business. The other businesses still come from `StorefrontAdapter`.
- `upper` with `bin_1005447` or `bin:1005447` clips that building's facade triangles above `ground_height_m` and keeps the ground band. Any other id in an upper placement, such as `urban_seed:28`, suppresses that prop or urban instance and leaves the facade up.
- `props` hides a `PLACEMENT.json` `instance_id` or an `urban_seed:<integer>` and does not touch facades.

Only the ids listed in `replaces` are hidden. A ground placement does not remove the upper floors. An upper roof prop does not remove the storefront.

## Demo already in the scene

These use assets that were already in the project.

| Node | Group | Asset | Replaces | Transform |
| --- | --- | --- | --- | --- |
| `lukes_storefront` | ground | `assets/models/businesses/lukes.glb` | `storefront_lukes` | Surveyed slot (-18.0865, 0, 1.2515), yaw 2.769955, scale 1 |
| `orchard_planter` | props | `assets/models/street/planter.glb` | `planter_152` | Generated planter (-9.004, 0.02, 11.363) |
| `corner_roof_tower` | upper | `authored/corner_roof_tower.tscn` instancing `water_tower.glb` | `urban_seed:28` | Footprint centroid (-21.421, 23.421, 12.97), yaw 0.85 |

The roof tower replaces the generated urban water tower. It does not hide the hero facade. It is not a surveyed tank.

Frontage widths, door offsets, corner angles, and sidewalk gaps for the five shops are in `LOCATION_PLACEMENT.json`. Measure again with:

```
/Users/admin/Dev/scammer-world/tools/geography/.venv/bin/python tools/art/m05/measure_frontages.py
```

That script reads the registers and GeoJSON and writes the placement manifest and `PILOT_CLOSURES.json`. It does not edit surveyed geometry.

## Checks after a placement

1. Save `authored_placements.tscn`.
2. Run the world. The generated twin of each `replaces` id should be gone, and the new asset should be parented under the placement node.
3. Walk to the matching entrance marker. The marker transform in `broome_orchard.tscn` should be untouched.
4. Headless: `Godot --headless --path . --rendering-method gl_compatibility -s res://tests/world/validate_m05.gd`
