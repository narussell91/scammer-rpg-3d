# M03 world refinement handoff

Completion: technical checks below were run on this machine. Owner visual approval is **false**.

Branch: `feature/m03-world-refinement`. Base: `4c32a71fea138e40d216142317a1b7eab52aa472`. This file is part of the M03-B commit. `git rev-parse HEAD` on this branch is the head SHA. Do not merge into main.

## What changed

Unintended holes inside the surveyed slice are filled with a neutral lot mesh at sidewalk height and a small asphalt patch at road height. Courtyards keep the existing facade floor. A 1.15 m wall follows the parcel exterior so the player stops on surveyed ground. Source geojson hashes and the five entrance transforms are unchanged.

Facades are still built per BIN, then merged at runtime into 36 m cells by material. Storefront intervals stay separate so a manifest can hide one ground-floor span. Authoritative collision is the surveyed building and street shells plus the new fill. Decorative batches have no trimesh. Props stay MultiMesh with the existing pole and trunk boxes.

Ambient energy is 0.62 and the sun is 1.0 with two shadow splits. Asphalt and concrete repeat at 6 m and 4 m. Shop glass and awnings are lifted off crushed black. No lane markings were added.

The optional storefront adapter reads `res://assets/models/businesses/MANIFEST.json`. That file is absent, so play keeps the generic fronts and logs one warning. A synthetic Luke's panel in `tests/world/fixtures/businesses/` replaces only that interval.

## Measures

Same 30 s street route, 1280×720, Compatibility, Apple M5 Pro, vsync mode 1. This session's swap did not lock to 16.6 ms, before or after, so frame time is comparable to `baseline_performance.json` and not to the older 60 fps M02 file.

| | Before this session's world edits | After |
|---|---|---|
| Median draw calls | 730 | 339 |
| P95 draw calls | 1015 | 504 |
| Median triangles | 106738 | 123329 |
| Median FPS | 139.0 | 158.9 |
| P95 frame | 13.409 ms | 13.861 ms |
| Texture memory | 10.3 MiB | 10.8 MiB |

The median is under the 350 review line. The 200 stretch target is not met, and the route p95 of 504 is above 350. Corner draws with shadows went from 554 to 345. Overhead went from 1353 to 865. The extra triangles match the 9042-triangle fill.

Web, served at `http://127.0.0.1:8765/index.html` with no COOP/COEP headers: Chrome 158, WebGL 2.0, single-threaded. The surveyed world loaded, KeyW changed the frame, KeyE orbited the camera, and all five `entry_requested` signals fired. Probe median was 59.9 fps over 182 frames, p95 16.8 ms. Pack bytes: pck 13398752, wasm 32012415, js 282807, html 5523.

## Tests

- `python -m unittest discover -s tests/world`: 25 passed.
- `validate_m03.gd`: 255 batches, 5 generic storefronts, 2 ground bodies on layer 1 mask 0, 4/4 rays, fixture replaces only Luke's.
- `validate_m02.gd` and `validate_world.gd`: passed, including a walk to each entrance.
- `tests/game/run_tests.gd`: 0 FAIL. G14 mouse capture was NOT_RUN in headless mode.

## Integration

`project.godot` was not edited. The main scene still points at `res://tests/game/test_environment.tscn`, and that path is excluded from the web pack, so the browser console logs a missing resource before `--world=` loads Broome/Orchard. Set `world_scene` on `game/main.tscn` to `res://world/lower_east_side/broome_orchard.tscn` when the branches merge.

Until then, the hosted `index.html` needs:

```json
"args": ["--", "--world=res://world/lower_east_side/broome_orchard.tscn"]
```

The tested page also set `ensureCrossOriginIsolationHeaders` to false. A single-threaded export does not need cross-origin isolation headers.

Business assets, when they exist, go in `res://assets/models/businesses/MANIFEST.json` with the shared schema. Invalid rows keep the generic front.

## Known flaws

- Draw-call stretch of 200 is not met.
- Two shadow splits are a performance choice. Visual approval is still pending.
- The boundary screenshot looks out of the slice on purpose. The wall is the parcel outline, not a fabricated block.
- A back-lot seam view can show light triangulation edges. The street cameras do not show sky holes of the kind in the M02 overhead.
- `perf_m03.gd` logs one `look_at` error on the first frame. The timed sample is the frames after that.
