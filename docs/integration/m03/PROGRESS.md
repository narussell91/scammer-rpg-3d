# M03 integration progress

Branch `integration/godot-m03`. Owner visual approval is false until Nate reviews the integrated application.

## I0 — preflight and baseline

Recorded at the start of integration, before asset generation or scene edits.

- `git status` clean. `HEAD` `eea2c6eca10df9d2774b24d0a030f7d733d2306c` is the integration contract commit. Its only parent delta from `a91c077565a625f15277f8472491ed086c89e3cb` is that contract.
- Ancestors present: world `64c52571c3defa37f24bfadd95d95a30b83a290c`, gameplay `2780b8a1cae5966a7ea2e15320793fb1367aa38d`, art `ebe072e3b97fd7435c98f15ef1debf1d9035dbb8`.
- Godot `4.8.stable.official.6b1d9928d`, renderer `gl_compatibility` (`project.godot`). Blender `5.3.1` (`6dba84d904e6`). Apple M5 Pro, 48 GB, 20 GPU cores, built-in display. Chrome `158.0.8127.109`.
- Geography SHA256 is in `docs/integration/m03/baseline/geography_sha256.txt`. Buildings `8d30c021ec1b376a9fc4767d0d006d8d28d2784b197d04d08a118db6fa564557`. Entrance edges `fd8c58076c854a30d63d8db0a5e08d2f58305ba03d29a41290b812b511aa0bfc`.

### Tests before implementation edits

| Suite | Result | Evidence |
|---|---|---|
| `python3 -m unittest discover -s tests/world` | FAIL to import | System Python 3.9 has no `numpy` or `pyproj`. This worktree has no `tools/geography/.venv`. Not a code regression. |
| Sibling venv `/Users/admin/Dev/scammer-world/tools/geography/.venv/bin/python -m unittest discover -s tests/world` | 25 passed | `docs/integration/m03/baseline/logs/unittest_venv.txt` |
| `validate_m03.gd` headless | PASS (255 batches, 5 generic storefronts, fixture replaces only Luke's) | `baseline/logs/validate_m03.log` |
| `validate_m02.gd` headless | PASS, five entrance signals | `baseline/logs/validate_m02.log` |
| `validate_world.gd` headless | PASS | `baseline/logs/validate_world.log` |
| `tests/game/run_tests.gd` headless | 17 results, 0 FAIL. G14 NOT_RUN (headless pointer). Same as M01. | `baseline/logs/m01_headless.log` |
| `tests/game/m03/run_m03_tests.gd` headless | 21/21 PASS, including W01 on Broome/Orchard | `baseline/m03_headless.json` |

`tests/game/m03/run_m03.sh` was not used as a regression gate. Its ownership check diffs against M02 base `4c32a71` and treats any `world/` change as forbidden. Those paths are already on this integration branch from the three merges. Gameplay behavior was checked with the suite scripts directly.

Graphical G14, window resize, baseline screenshots and the 30 s route are the remaining I0 captures. They run before `MANIFEST.json` exists so the generic storefronts stay in the baseline.

### Known pre-existing limits

- Median draws were reported at 339, p95 504. Stretch target 200 was already missed.
- Web export logs a missing `res://tests/game/test_environment.tscn` because `game/main.tscn` still points at the fixture and `tests/` is excluded from the pack.
- `perf_m03.gd` logs one `look_at` error on the first frame. The timed sample is the frames after that.
- Graphical reload of a save was not validated on the gameplay branch.

### Graphical baseline

Captured before any business manifest existed. Generic storefronts stayed up (`business manifest missing` warning, expected).

- Screenshots: `docs/integration/m03/baseline/screenshots/` (same pose ids as M03-B). `capture.log` exit 0.
- 30 s route, 1280×720, Compatibility, vsync mode 1, two shadow splits, Apple M5 Pro: median draws **339**, p95 draws **504**, median triangles **123329**, p95 triangles **196841**, texture **11,361,263 bytes (10.8 MiB)**. Same counts as the reported M03-B desktop route.
- This session's vsync locked the route to median **60.1 fps**, p95 **17.3 ms**. The M03-B report of 159 fps / 13.9 ms was the same vsync mode on this hardware when the swap did not lock. Draw and triangle counts are the comparable figures.

I0 acceptance: three feature heads are ancestors, baseline commands and the pre-existing G14 headless skip are recorded, and the headless suites passed before implementation edits.

## I1 — asset generation

Complete as generated candidates, then checked in Godot. 81 GLBs, 81 Blender sources, 36 decal textures. Root nodes are identity after `transform_apply`. Triangle budgets held. Storefront widths match the measured intervals (Luke 12.774 m, Bar Valentina 17.515 m, Dudley's 6.737 m, Sunday to Sunday 5.487 m, Kallmeyer 13.245 m). Contact sheets are in `docs/integration/m03/contact_sheets/`. `owner_visual_approval` stays false. `verification_status` on the five storefronts is `runtime_validated` after the in-engine door check. The unused kit stays `generated`.

## I2 — storefronts

Luke was inspected first (front, oblique, player spawn). The sign reads, the door is left of center, and the module fills the interval without a gap at the sidewalk. The other four were then enabled from the same manifest.

Headless probe: every door's lateral error is ≤ 0.001 m against `door_center_x_m`. Anchors sit at y = 0. `validate_m02` emitted all five entrance signals and walked the four street arms. `validate_m03` keeps 255 facade batches, replaces all five generic intervals, and the fixture test still replaces only Luke after the production assets are cleared.

## I3 — dressing

`tools/integration/place_urban.py` writes `world/buildings/generated/m03/URBAN_PLACEMENT.json`. 30 instances, 8 decals, 12 deliberate rejections (shed, scaffold, bistro, blinds, one-way, crosswalk, parking sign, and sites that failed clearance). Two surveyed trees are replaced rather than doubled. Cars sit on the road. The Broome sidewalk in front of Luke's is only about 1.2 m wide before the curb, so the six staff stand inside that band, split around the player spawn. `validate_m02` collision split still matches: 85 pole/trunk proxies after the two replacements, nothing leaked onto the facade nodes.

## I4 — gameplay

`game/main.tscn` opens Broome and Orchard. `tests/game/run_tests.gd` still loads the flat fixture for G02–G16. The first Coffee Run walk finished the loop and then the report writer crashed on a string/bool compare (`walk` log, process stopped). The repeat passed: accept, sidewalk walk to Sunday to Sunday, pickup, return, +30 Luke reputation, +$5 once (cash 25), save, new Main reload, after-node, no second reward. Evidence: `docs/integration/m03/walk_favor.json`. Headless M01: 17 results, 0 FAIL, G14 NOT_RUN. Headless M03: 21/21 PASS. Geography unittest: 25 OK (`logs/unittest_after.txt`).

## I5 — rendering and web

36 m facade batches stay at 255. Desktop 30 s route: median draws 396 (review line 350), p95 draws 680, median triangles 126381, p95 triangles 202785, texture 14.1 MiB, median 85 fps, p95 13.9 ms. The draw overrun is the five shop material sets, eight decal planes, and 36 m MultiMesh splits. Shops were not removed.

The first web pack skipped the storefronts because `FileAccess.file_exists` is false for a packed GLB. The adapter now uses `ResourceLoader.exists`. The next pack instantiated the shops and then failed to load the extracted sign PNGs, which the exclude filter had dropped. Those PNGs are packed now. Final Chrome 158 session: 5 storefronts, no missing loader, W moved 3.41 m, five entrance signals, IndexedDB save restored (stage 3, cash 25, Luke 30). The full browser walk is `logs/chrome_quest_run.txt` from the pack just before the PNG fix. Probe fps is a 3 s sample (119 fps, p95 9.3 ms), not the 30 s route. Pack 14474732 bytes, wasm 32012415 bytes. `scaffold_bay.glb` is not in the pack. `test_environment.tscn` is not in the pack.

## I6 — delivery

Handoff is `HANDOFF.md` and `HANDOFF.json`. `owner_visual_approval` is false. Technical status is PASS_TECHNICAL_PENDING_OWNER_VISUAL, with the draw-call exception and the limits in the handoff.
