# LES building asset contract

**Version 0.1.0. Proposed, not final.** Open questions for ChatGPT are near the end, followed by the owner decisions. The loader accepts any `0.1.x`.

Machine-readable form: [`building_manifest.schema.json`](../../systems/les_pipeline/building_manifest.schema.json) and [`authored_overrides.schema.json`](../../systems/les_pipeline/authored_overrides.schema.json). Godot and Python validate against those same files. Working example: [`synthetic_block_01.json`](../../tests/les_pipeline/fixtures/synthetic_block_01.json), written by [`build_fixtures.py`](../../tools/les_pipeline/build_fixtures.py), which is also a reference Blender exporter.

## A delivery

One manifest per block, with its GLBs beside it:

```
assets/les/generated/<manifest_id>/manifest.json
assets/les/generated/<manifest_id>/models/bin_1005449.glb
assets/les/authored/overrides.json          artists only; generators never write it
```

`assets/les/` does not exist yet and is a suggestion. Model paths are relative to the manifest, so a delivery works from any folder.

## The GLB

| Rule | Value |
| --- | --- |
| Units | Metres, transforms applied |
| Origin | Midpoint of the primary frontage, at ground |
| Axes in Blender | +X along the frontage, **−Y out of the front**, +Z up |
| Axes in Godot | +X along the frontage, **+Z out of the front**, +Y up (export with +Y Up) |
| Placement | Not baked in. The manifest places the building |
| Shopfronts | One object each: `storefront_<slot_id>` |
| Fire escapes | One object each: `fire_escape_<name>` |
| Own collision (optional) | An object whose name ends in `-colonly` |
| Textures | Packed in the GLB, 128–512 px |

Shopfronts and fire escapes must stay separate objects. That is how a hero shopfront replaces a generic one, and how fire escape placement is checked.

## Coordinates

- `anchor_en_m` is metres **east, north** of the origin in `world/geography/WORLD_ORIGIN.json`, in EPSG:32118. The scene position is `(east, elevation, −north)`.
- `front_bearing_deg` is the compass bearing the front faces: 0 north, 90 east. Rotation is `180° − bearing` about Y.
- `geo.anchor_lonlat` is `[longitude, latitude]`, used only to cross-check. More than 0.5 m of disagreement is an error.
- `footprint_en_m` is the outer ring, counter-clockwise with north up, first point not repeated. Edge `i` runs from vertex `i` to `i + 1`.
- `frontage_edges` lists the consecutive edges forming the front. The anchor is the midpoint of the line from the start of the first to the end of the last.

## Architecture rules, and what enforces them

| Rule | Enforcement |
| --- | --- |
| Every footprint edge is classified | `LES-EDGE-COVERAGE` |
| Nothing crosses a party wall | `max_projection_m` must be 0, and mesh vertices are measured against it |
| Cornices, awnings and fire escapes stay within their edge's limit | `LES-PROJECTION` |
| A fire escape needs a reference that shows it | Required `reference_ids`, whose `used_for` includes `fire_escape` |
| The model's fire escape is on the referenced edge | `LES-FE-EDGE`, `LES-FE-UNDECLARED`, `LES-FE-MISSING` |
| Not knowing is allowed | `fire_escape_status: "unknown"` with an empty list |
| No Google Maps or Street View sources | `LES-REF-RESTRICTED`. It reads the declared source only, so an undeclared one is not caught |
| No invented buildings in real data | `syn:` ids need `synthetic: true`; `bin:` ids need `false` |

Every building carries `reference_ids` and a confidence (`verified`, `high`, `medium`, `low`, `unknown`) for footprint, height, facade and storefront. Every reference carries its source, licence and date.

## Tiers and overrides

| Tier | Meaning | Provisional triangle budget |
| --- | --- | --- |
| 1 | Modular | 3,000 |
| 2 | Reference-configured | 8,000 |
| 3 | Hero | 15,000 |

Going over warns. `asset.triangle_budget` overrides the default. For scale, the current facades average 2,691 triangles.

Precedence for each building:

1. An enabled authored override with `scope: "building"`.
2. The generated asset, with any `scope: "storefront"` overrides replacing individual shopfronts.
3. Nothing. The footprint is outlined in magenta and an error is logged. No substitute building is ever shown.

If an authored override cannot load, that is an error, and the same building's generated asset stands in with status `generated_override_failed`.

## Compatibility

- Patch versions may add optional fields. Until 1.0, a minor version may break; the loader refuses versions it does not know.
- Unknown fields are errors, to catch typos. Put extra upstream data in `x_upstream`, which is ignored.
- Use `collision.mode: "footprint_extrusion"` unless there is a reason not to, matching the project's rule that collision follows the survey.

## Unresolved, for ChatGPT

1. **Shared materials.** Can the generator use one atlas for a whole block? It is the largest performance lever measured: 341 → 24 median draw calls. `shared_key` records intent today and nothing acts on it.
2. **Merged or modular GLBs?** One baked GLB per building is assumed. Instancing repeated windows would need a components list.
3. **Courtyard holes.** The ring is outer only. `bin:1005471` needs a `footprint_holes_en_m` field, or an agreed split.
4. **Placeholder BINs.** Ids such as `bin:1000000` are shared by many structures and refused. What should replace them: the DOITT id?
5. **Several buildings on one lot, or one building with several fronts.** `frontage_edges` allows one primary front. Is that enough for corners?
6. **Texture variants.** Do night windows or seasonal signs belong in this contract?
7. **Blender version.** Fixtures used 5.3.1. M06 documents 4.3.2. Pick one.

## Difference to settle with the upstream pilot

`feature/les-asset-pipeline-upstream` (`1f5cef8`) was written before this contract was available. Both sides already agree on the surveyed frame, flat ground, `bin:` ids and never guessing fire escapes. They differ here:

| | Upstream pilot | This contract |
| --- | --- | --- |
| Model origin | Average of the footprint's vertices | Midpoint of the frontage |
| Model rotation | Aligned to north, placed with no rotation | Front along +Z, rotated by the manifest |
| Building record | `building_specs.json` plus `asset_index.json` | One manifest |

The pilot's GLBs will not load as they are. Either the generator exports to this contract, or an adapter converts them. This contract's origin matches the existing storefronts.

## Owner decisions

Recorded 2026-12-21:

1. **World:** the surveyed world is the foundation. The M06–M08 grid is not a target for this pipeline.
2. **Terrain:** flat for now, elevation later. `base_elevation_m` must be 0 (`LES-ELEVATION`). Record the real height in `geo.ground_elevation_navd88_ft` so it is ready when streets can slope.
3. **Triangle budgets:** the provisional tier budgets stand until real assets have been tested.
