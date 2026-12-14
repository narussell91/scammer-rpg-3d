# M04 visual diagnostics: what the numbers mean and where they fail

Every automated signal here is a **diagnostic that points a human at a frame**. None of it is an artistic quality score, and none of it proves a defect.

## Comparison (`compare.py compare A B`)

- Images are matched **by pose ID only**. Poses present in only one set are listed, never compared.
- `changed_fraction`: the share of pixels whose largest RGB channel difference exceeds `--threshold` (default 24 of 255). A higher number means "something visibly changed here", not "worse".
- `mean_abs_diff`: the mean absolute difference per channel. It is useful for spotting global lighting or tonemap shifts, which show a small but uniform change.
- `environment_match` is false whenever renderer, adapter, OS or engine differ, or are unknown (as with reference sets). Differences may then include GPU/driver rasterisation and are not attributable to content alone.

### Measured on the M03 baseline (this branch)

| Comparison | Result |
|---|---|
| Linux run A vs Linux run B (separate processes, same machine) | **33/33 byte-identical** (same SHA-256). `repeat_identical` true for all 33. |
| M03 integrated references (macOS/Metal, captured by the integration agent) vs Linux/llvmpipe run, 23 art poses | changed fraction **0.000 %–0.027 %** per pose (most < 0.01 %) at threshold 24. The frozen poses reproduce the reference cameras. |
| Same, `10_spawn_player`, converged default timing | 37.8 % changed: the references were shot after 20 physics frames with the player camera still easing. |
| Same, `10_spawn_player`, `--player-settle=20 --player-post=0 --settle=6` (reference timing) | 6.5 % changed. The residual is camera easing, so a mid-ease frame is not reproducible. Use the converged default for regressions. |
| M03 I0 references vs Linux run | Not a regression baseline: I0 predates the storefront integration, so differences are content. The I0 set is kept only for the poses that exist only there (07, 08, 09, 11, 12, 13, 15_seam, 14_wide_player). |

For future art revisions, compare **capture vs capture made in the same environment** (same machine, renderer and driver), for example `COMPARE_WITH=<previous capture dir> tests/visual/run_all.sh`. Cross-environment comparisons are informative only.

## Single-set checks (`compare.py check SET`)

| Check | Rule | Errors or warning |
|---|---|---|
| Missing image | Pose listed but file absent or unreadable | **Error** (exit 1) |
| Invalid dimensions | Not 1280×720 | **Error** |
| All-black frame | Mean luminance < 8 | Warning |
| Flat frame | Max per-channel standard deviation < 4 | Warning |
| Repeated frame hash | Two different pose IDs with identical SHA-256 (stale frame, camera not applied) | Warning |
| Non-deterministic pose | `repeat_identical` false in `capture.json` (same pose captured twice in one run differs) | Warning |
| Sky-coloured floor | Sky colour sampled from the top 12 % of rows (blue-dominant, bright pixels, ≥ 25 % coverage). Warn if > 3 % of the bottom 30 % of rows lie within RGB distance 18 of it. | Warning |

### Results on the M03 references, and false positives

Run on `ref:m03_integrated` (24 images) and `ref:m03_i0` (16 images): **0 errors**. No missing, wrongly sized, black, flat or duplicate frames.

Sky-coloured floor warnings, reviewed by eye:

| Pose | Fraction | Verdict |
|---|---|---|
| `boundary` | 89.0 % | **True positive.** The ground ends and sky shows below the horizon. The same frame also shows dark window panels floating in the air, which the heuristic does not detect (manual checklist). |
| `01_overhead` | 39.5 % | **Expected trigger.** An orthographic top-down view of a finite block shows background around it. "Top rows" here are not sky. |
| `prop_orchard_broome_sign` (integrated only) | 3.0 % | **False positive.** The pale grey sidewalk at the bottom of the frame matches the grey-blue sky colour. It is right at the threshold. |

Known limits of the sky heuristic:
- Views without visible sky are skipped (`checked: false`), so voids seen from above or below the horizon line can be missed.
- Pale grey and blue ground materials, blue cars, glass reflecting the sky, and blue signage cause false positives. A change in sky colour between revisions changes what counts as "sky".
- It cannot see floating geometry, seams, z-fighting or ungrounded props. Those are on `MANUAL_CHECKLIST.md`.

## Determinism notes

- Captures run with `--fixed-fps 60`, a fixed 1280×720 window, 40 warm-up frames, and 6 settle frames plus `frame_post_draw` per pose.
- The third-person player camera needs time to converge. The default is 180 physics frames before the camera switch and 90 after. With less (as in M03), consecutive frames differ.
- `capture.json` records the lighting state (directional lights: rotation, energy, shadow mode; environment: background, ambient, tonemap, fog, glow, SSAO). When two runs differ, check whether the lighting changed before reading pixel diffs.

## Performance (`perf/perf_route.gd`)

- `route` replays the M03 polyline exactly (`tests/integration/perf_integrated.gd`). `standing` is the browser-probe shape (fixed camera). The two are separate modes and must never be compared with each other.
- Draw calls, primitives and texture memory depend mostly on content and camera. Frame times depend on the machine. On this branch, Linux/llvmpipe route draws (median 393, p95 679) and texture memory (14,791,037 B) match the M03 macOS integrated run (396 / 680 / 14,791,037 B). This is a consistency check of route fidelity, **not** a hardware comparison. The llvmpipe frame times (≈179 ms median) describe a software rasteriser and say nothing about real hardware.
- On llvmpipe, about 170 frames over 30 s means the route is sampled coarsely. Medians of draws and primitives are less stable than on a GPU.
