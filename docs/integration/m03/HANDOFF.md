# M03 integration handoff

Status: **PASS_TECHNICAL_PENDING_OWNER_VISUAL**. `owner_visual_approval` is **false** until Nate reviews the integrated application. Do not merge into main.

Branch: `integration/godot-m03`. The commit that contains this file cannot name its own SHA. After the push, `git rev-parse HEAD` is the head. Baseline before this work was `a91c077565a625f15277f8472491ed086c89e3cb` plus the contract commit `eea2c6eca10df9d2774b24d0a030f7d733d2306c`.

## What plays

The default scene opens on Broome and Orchard. Luke's, Bar Valentina, Dudley's, Sunday to Sunday, and Kallmeyer replace the generic ground-floor intervals on the surveyed frontages. The Coffee Run is the only active favor: talk to Luke, walk to Sunday to Sunday, bring the token back, receive +30 Luke reputation and +$5 once. Cash goes from 20 to 25. A second conversation does not pay again. F5 / F9 and a relaunch keep that result in an isolated save when tests set the path.

The flat M01 fixture is still the world for `tests/game/run_tests.gd`. Launch it from the game with `--world=res://tests/game/test_environment.tscn`.

## Assets

81 GLBs and 81 Blender sources. 36 decal definitions (6 tags, 6 stickers, 24 weathering textures). Five storefronts are `runtime_validated` against the door intervals. The unused kit stays `generated`. Nothing here is a surveyed photograph, and no logo was invented beyond the provisional names already in the art brief. Blank or generic fascia was kept where a brand was not established.

Placed on the corner: 30 model instances and 8 decals. 12 candidates were rejected (sidewalk shed, scaffold, bistro set, blinds, one-way sign, crosswalk, parking sign, and sites that failed clearance). Two surveyed trees were replaced rather than doubled. Cars sit on the road. Register: `world/buildings/generated/m03/URBAN_PLACEMENT.json`.

Door lateral error against `door_center_x_m` is ≤ 0.001 m for all five. Modules sit on the building base (y = 0), not lifted onto the sidewalk.

## Measures

Apple M5 Pro, 48 GB, macOS 26.6.2, Godot 4.8.stable, Compatibility, Jolt, vsync mode 1, two shadow splits, 1280×720.

Desktop 30 s street route, same polyline as M03-B (`docs/integration/m03/performance.json`):

| | M03-B / this baseline | Integrated |
|---|---|---|
| Median draws | 339 | 396 |
| P95 draws | 504 | 680 |
| Median triangles | 123329 | 126381 |
| P95 triangles | 196841 | 202785 |
| Median frame | 13.9 ms reported / 17.3 ms this baseline at 60 fps | 11.755 ms |
| P95 frame | 13.9 ms reported | 13.868 ms |
| Median fps | 159 reported; this baseline locked at 60.1 | 85.07 |
| Texture memory | 10.8 MiB | 14.1 MiB (14791037 bytes) |

Median draws are over the 350 review line. The 200 stretch target was already missed at 339 before these assets. The extra draws are the five shops' own materials, eight unique decal planes, and MultiMeshes split on the existing 36 m grid. Median triangles stay under 200000. P95 triangles on the corner view are 202785. Texture memory stays under 64 MiB. Desktop frame time stays inside 60 fps and 25 ms p95. Storefronts were not removed to buy the draw-call number. Facade batches remain 255.

Web, Chrome 158.0.8127.109, WebGL 2.0, single-threaded, no COOP/COEP, `http://127.0.0.1:8765/index.html`. This is a 3 s standing sample after the entrance sweep, the same probe shape as M03-B, not the 30 s route. Final pack: median 119 fps, p95 9.3 ms, 362 frames. Holding W moved the player 3.41 m. All five `entry_requested` signals fired. `OS.is_userfs_persistent()` was true. Pack 14474732 bytes, wasm 32012415 bytes (wasm unchanged from M03-B's 32012415; pack was 13398752). `scaffold_bay.glb` is not stored. `test_environment.tscn` is not stored. One empty `Uncaught (in promise)` is logged with no resource path.

The browser Coffee Run walk (accept, sidewalk to Sunday to Sunday, pickup, return, +30 / +$5, save, same-origin reload, no second reward) is the console in `logs/chrome_quest_run.txt`. That page instantiated five storefronts and then reported missing extracted PNGs. The export filter was corrected. `web_probe.json` is the later page: five storefronts, no missing loader, the saved game restored (stage 3, cash 25, Luke 30), five signals, keyboard movement.

## Tests

See `tests.json`. Geography unittest 25 OK after the integration edits. `validate_m03` after the export-safe path check: 255 batches, 0 generic intervals, 5 business assets. M01 headless: 0 FAIL, G14 NOT_RUN (no mouse capture in headless). M03 headless: 21/21 PASS. Desktop Coffee Run walk: `walk_favor.json`, failed list empty.

`tests/game/m03/run_m03.sh` was not used. It treats any `world/` change as a failure against an older base.

## How to run

```
/Applications/Godot.app/Contents/MacOS/Godot --path /Users/admin/Dev/scammer-integration-m03
```

Fixture:

```
/Applications/Godot.app/Contents/MacOS/Godot --path /Users/admin/Dev/scammer-integration-m03 -- --world=res://tests/game/test_environment.tscn
```

Web export is single-threaded Compatibility. Serve `export/web` over HTTP. The committed preset does not pass `--m03-probe`; that argument is only for the browser check. Dynamic GLB paths must be tested with `ResourceLoader.exists`, not `FileAccess.file_exists`.

## Known limits

- Owner visual approval is false. Contact sheets and screenshots are evidence, not approval.
- Median draws 396 and corner p95 draws 680. P95 triangles 202785.
- One graffiti mark crosses the tenant door edge beside Luke's. The intercom is a small plate on that jamb.
- The Broome sidewalk in front of Luke's is about 1.2 m before the curb, so the six staff stand in that band.
- A post-load resize to 1280×720 made `status_panel` report a height of 4367 px. The reward screenshot at 1280 shows a normal panel (Cash $25, Luke 30). The 640×360 measurement passed. See `ui_1280_720_godot.png` and `ui_640_360_godot.png`.
- G14 mouse capture was not run headless. Windowed shots show a captured mouse, which is not the G14 assertion.
- `perf_m03` still logs one `look_at` error on the first frame. The timed sample is later frames.
- Placeholder figures only. No clothing, combat, interiors, or new streets.
- Web fps above is the 3 s probe, not a 30 s Chrome route.

## Review

Walk from the spawn to Luke, accept the Coffee Run, go around the corner to Sunday to Sunday, return, and confirm the status panel shows $25 and Luke 30. Look at each shop front, the Orchard street sign, a parked car, and the brick pier beside Luke's door. Say whether the block reads as a place.
