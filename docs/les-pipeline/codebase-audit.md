# LES pipeline: codebase audit

Audited 2026-12-21. Base `3bbf6e9` (`main`, M03), which is also where `feature/les-asset-pipeline` started. M04–M08 branches were read, not modified.

## The decision this audit forces

**The repository now has two worlds with incompatible coordinates.**

| | Surveyed world (M01–M05) | Game grid (M06–M08) |
| --- | --- | --- |
| Scene | `world/lower_east_side/broome_orchard.tscn` | `world/m06/broome_orchard.tscn` |
| Footprints | NYC Building Footprints, 71 buildings | Invented lots on twelve identical 30 × 96 m blocks |
| Building variety | From footprint, height and year | Seeded random widths and styles |
| Position of a building | EPSG:32118 metres from Broome × Orchard | "Uses its own coordinate system" (`docs/world/m06/README.md`) |
| Extent | About 257 × 232 m | Delancey to Canal, Allen to Essex |
| Where | `main`, integration branches | `feature/m06-*`, `m07-*`, `m08-*` only |

This pipeline's brief requires real footprints and forbids random architecture, so it targets the surveyed frame. Its output cannot be dropped into the M08 grid: a real lot will not fit an invented one. Manifests naming the grid are refused with that explanation. The owner needs to choose which world the game keeps.

## Branch status

- `main` = M03. `integration/m05-hero-block` contains M04 only; **no M05 work has been merged into it**.
- M05 is split. `m05-location-placement` → `m05b-frontage-fit` → `m06` → `m07` → `m08` is one line. `m05-authored-storefronts` → `m05-location-assets` (editable studies) and `m05-location-qa` are separate.
- No owner visual approval is recorded for M05. `docs/world/m05/HANDOFF.md` says `owner_visual_approval: false`.

## Existing systems

| Concern | Where | Notes |
| --- | --- | --- |
| World loading | `game/main.gd` | `--world=res://...` swaps the world with no edit. Needs a `PlayerSpawn` Marker3D. |
| Geography | `tools/geography/`, `world/geography/` | Fetch, normalise, register. Provenance recorded. |
| Facades | `tools/art/m02/` → `facades.glb` | One 21 MB GLB for 71 buildings, 191,085 triangles, 16 materials. |
| Facade batching | `m02_visuals.gd` | Merges by material in 36 m cells at startup. |
| Storefronts | `storefront_adapter.gd`, `STOREFRONT_SLOTS.json` | Five businesses on surveyed slots. |
| Collision | `world_collision.gd` | Trimesh of the surveyed extrusion, layer 1, mask 0. Visual meshes never collide. |
| Artist overrides | `authored_placement.gd` (M05, not on `main`) | Node transform is the override. |

## Conventions the new contract keeps

- Metres; +X east, +Y up, −Z north. Origin E 300825.093, N 61237.991 in `WORLD_ORIGIN.json`.
- Asset origin is the frontage midpoint at ground, front along local +Z.
- Ids are `bin:<BIN>`; replaceable shopfront nodes are `storefront_<business_id>`.
- Edge classes `street`, `party`, `exposed`, `courtyard`, and the five M02 archetypes.
- Collision comes from the footprint.
- 128–512 px textures; `retro_low_poly_game_asset.v1.0.0.json` (on `feature/retro-art-skill`) sets the style.

## Limitations found

1. **Buildings are not replaceable.** All facades share one GLB and are merged again at load. Changing one means rebuilding all 71.
2. **Fire escapes are assigned by rule, not reference.** `classify_frontages.py` puts one on the longest street wall that fits. 53 of 71 buildings have one that no source supports. M06 assigns them by random style.
3. **Brick and shop colours come from arithmetic on the BIN**, not from the building.
4. **Transforms are flattened to y = 0.** Recorded ground elevations span 2.4 m.
5. **One building holds three heroes.** Luke's, Bar Valentina and Dudley's are all in `bin:1005447`, so hero overrides must work per storefront as well as per building.
6. **Survey footprints cross slightly**, by up to 0.72 m² between neighbours. A naive overlap test would reject real data.
7. **One footprint has a courtyard hole** (`bin:1005471`).
8. **`tests/integration/perf_integrated.gd` overwrites a tracked file** when run. Its result was restored after the baseline.

## Hero locations

| Location | Building id on record | In the 71 surveyed buildings |
| --- | --- | --- |
| Luke's, Bar Valentina, Dudley's | `bin:1005447` | Yes |
| 88 Orchard (Sunday to Sunday) | `bin:1005274` | Yes |
| Scarr's Pizza | `bin:1003865` | No; footprint is in the raw download |
| Leisure Centre | `bin:1075619` | No; footprint is in the raw download |
| Colbo, Le Dive, Clandestino | None | No. Not geocoded in this repository |

Entrances on record are marked `estimated`; no door was surveyed.

## Baselines

Godot 4.8.stable.official.6b1d9928d, Linux, before any change:

| Check | Result |
| --- | --- |
| Clean import | No errors |
| M01 runtime suite, headless | 17 of 17 |
| M03 gameplay suite, headless | 21 of 21 |
| `validate_m03.gd` | 5 of 5 |
| `tests/world` Python suite | 25 of 25 |
| M06, M07, M08 validators, on the M08 branch | 0 failures each |
| M03 street route | 370 median draw calls, 660 at p95, 120,648 median primitives |

The M03 route was drawn by a software renderer, so its frame time is not usable. The recorded budget is 200 draw calls with review above 350, so **the shipped world is already over it before any LES buildings are added**.
