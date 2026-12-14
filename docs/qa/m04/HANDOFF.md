# M04-QA handoff: visual regression and performance diagnostics

Branch `feature/m04-visual-qa`. Baseline `c1808768d217e49e45010dbda098a550d9c72baa`. Tag `v0.3.0` exists and points to `3bbf6e9`, whose tree is identical to `c180876` (empty diff). The contract commit `45be7de` sits on top.
**owner_visual_approval: false.** Nothing was merged into `main` or any other branch.

## Ownership

Changed paths are under `tests/visual/` and `docs/qa/m04/`, plus **one production file, `systems/ui/status_panel.gd`**, which the owner explicitly authorised in the follow-up (item 4) to fix the diagnosed layout-timing defect. No other file under `world/`, `assets/`, `tools/art/`, `game/`, `player/`, `systems/`, or `project.godot` / `export_presets.cfg` was modified. No art, geometry, lighting, character or gameplay-mechanic change was made.

## Follow-up changes (M04-QA follow-up, items 1–8)

1. **Portable bounded execution.** `tests/visual/lib/bounded.sh` provides `run_bounded SECONDS cmd…`. It uses `timeout` (GNU on Linux, or BSD where present), then `gtimeout` (Homebrew coreutils on macOS), then a pure-bash watchdog (TERM to the process tree, KILL after a 10 s grace period). It always returns 124 on timeout and preserves the command's own exit code otherwise. All wrappers use it, and none needs GNU `timeout`. The wrappers avoid bash-4-only syntax (no empty array expansion under `set -u`, no associative arrays) so they run under macOS's bash 3.2. `shellcheck -x -P SCRIPTDIR` is clean. **Executed only on Linux** (GNU `timeout` and the forced bash fallback). Not executed on macOS.
2. **Aggregate exit status.** `run_all.sh` records every step with its expected exit code(s) and whether it is required. It exits **0** when every required step produced its expected outcome, **1** when any required step failed, timed out or returned an unexpected code, and **3** on preflight or import abort. The headless guard is *expected* to exit 2 and is additionally asserted to report `NOT_RENDERED` with 0 images. The capture step is asserted to have 33 rendered, repeat-identical images. Results go to `OUT/results.json`.
3. **Import gate.** A non-zero import exit, a timeout, or any `ERROR` / `SCRIPT ERROR` / `Parse Error` / `Failed to load script` / `Error importing` line aborts the run with exit 3 before any dependent step. The reason goes into `results.json`, with the offending lines in `import_errors.txt`. A preflight also aborts with exit 3 when Godot, python3, Pillow/numpy, git, or (on display-less Linux) `xvfb-run` is missing.
4. **Status-panel fix** in `systems/ui/status_panel.gd`. See `STATUS_PANEL_ANOMALY.md`.
5. **Regression assertions.** `status_panel_repro.gd` now fails (exit 1) on any layout anomaly, including any of 45 rendered frames per boot, measured before any Tab, refresh or resize. `status_panel_mechanism.gd` asserts the post-bind height. Both failed on the unfixed code (negative control).
6–7. See "Follow-up results" below.

## What is here

| Path | Purpose |
|---|---|
| `tests/visual/poses/m03_poses.json` | **33 frozen poses**: 30 art views, 2 third-person, 1 UI. Explicit positions, look targets, FOV/ortho and frozen player transforms. Linked to the M03 reference images. Generated once by `tests/visual/tools/freeze_poses.gd` from the two M03 capture scripts at the baseline. Never re-derived from world data, so later world revisions are shot from identical cameras. |
| `tests/visual/capture.gd`, `run_capture.sh` | Deterministic capture: fixed 1280×720 window, `--fixed-fps 60`, warm-up and settle frames, `frame_post_draw`. Art views contain no game UI (world plus runner camera only). Third-person uses `player.tscn`. The UI view uses `game/main.tscn` with an isolated save. Writes `capture.json` with the commit (`+dirty` if production paths are modified), engine, OS, renderer, adapter, resolution, vsync, render settings, lighting state, per-image camera transform, timing, SHA-256, and a repeat-determinism flag. **Headless exits 2 with `NOT_RENDERED` and writes no images.** |
| `tests/visual/compare.py` | `check` for one set, and `compare A B` matched by pose ID: side-by-side sheets (A, B, diff heatmap), an overview contact sheet, changed-pixel fractions, and missing, dimension, black, flat, duplicate-hash, non-determinism and sky-floor warnings. See `DIAGNOSTICS.md`. |
| `tests/visual/perf/perf_route.gd`, `run_perf.sh` | Matched 30 s M03 route, or a separate `standing` probe. Reports median, p95 and max frame time, draws, primitives, texture/buffer/video memory, nodes, console errors (environment noise separated), and pack size when `--pack=` is given. Headless gives NOT_RUN. |
| `tests/visual/ui/status_panel_repro.gd` | Status-panel layout **regression test**: 16 steps (boot, resize 1280↔640, dialogue, F5/F9, relaunch) plus per-frame boot sampling. Exit 1 on any anomaly. |
| `tests/visual/lib/bounded.sh` | Portable `run_bounded` (timeout, gtimeout or bash watchdog). |
| `tests/visual/ui/status_panel_mechanism.gd` | Layout probe that confirms the cause. |
| `tests/visual/ui/save_isolation.gd` | Save isolation and non-duplicate reward on the real world. |
| `tests/visual/run_all.sh` | Runs everything once, each step bounded by `timeout`. |
| `docs/qa/m04/STATUS_PANEL_ANOMALY.md` | Reproduction, mechanism, suggested fix (not applied). |
| `docs/qa/m04/DIAGNOSTICS.md` | What each metric means, results on the M03 baseline, false positives, limits. |
| `docs/qa/m04/MANUAL_CHECKLIST.md` | Boundary voids, floating windows, grounded props, signage, seams, glass, style, UI. |
| `docs/qa/m04/evidence/` | Machine-readable results from the runs listed below. |
| `docs/qa/m04/results.json` | Summary of every acceptance item with PASS / FINDING / NOT_RUN. |

## Commands

Dependencies:
- Godot **4.8.stable** (the official build used for M03).
- Python 3.9+ with `pip install pillow numpy`.
- git.
- bash 3.2 or newer (macOS `/bin/bash` is fine), plus `pgrep`/`pkill` (present on macOS and Linux).
- Optional on macOS: `brew install coreutils`, which provides `gtimeout`. Without it, the built-in bash watchdog is used.
- Linux only: `xvfb-run` (package `xvfb`) when no `$DISPLAY` is set. ImageMagick and xdotool are not needed.
- Optional for maintainers: `shellcheck` to lint the wrappers.

Exit codes of `run_all.sh`:
- `0`: all required steps PASS.
- `1`: a required step failed or timed out.
- `3`: preflight or import aborted, and dependent steps were not run.

Per-step detail is in `OUT/results.json`. Exit codes of the individual wrappers:
- `run_capture.sh`: `0` rendered, `1` errors, `2` not rendered (headless), `124` timeout.
- `run_perf.sh`: `0` measured, `2` not run, `124` timeout.

macOS (the window opens briefly. Do not resize it during a run):
```
export GODOT=/Applications/Godot.app/Contents/MacOS/Godot
cd /path/to/scammer-rpg-3d
tests/visual/run_all.sh ~/m04_qa/mac_baseline mac_m5
# after Grok's revision, on the same Mac:
COMPARE_WITH=~/m04_qa/mac_baseline/capture tests/visual/run_all.sh ~/m04_qa/mac_rev1 mac_m5_rev1
```

Linux (uses `xvfb-run` automatically when `$DISPLAY` is unset):
```
GODOT=godot tests/visual/run_all.sh /tmp/m04_qa/linux_baseline linux
COMPARE_WITH=/tmp/m04_qa/linux_baseline/capture GODOT=godot tests/visual/run_all.sh /tmp/m04_qa/linux_rev1 linux_rev1
```

Individual tools:
```
tests/visual/run_capture.sh OUT LABEL [--only=06_corner,boundary] [--kinds=art] [--repeat=2]
python3 tests/visual/compare.py compare OLD_CAPTURE NEW_CAPTURE --out OUT [--threshold 24]
python3 tests/visual/compare.py check ref:m03_integrated --out OUT
tests/visual/perf/run_perf.sh OUT.json route LABEL [--pack=export/web/index.pck]
godot --path . -s res://tests/visual/ui/status_panel_repro.gd -- --out=$PWD/repro.json --shots=$PWD/shots
```

Outputs per run directory:
- `summary.txt`
- `capture/*.png`, `capture/capture.json`
- `check_*/check.json`
- `compare_*/{compare.json,REPORT.md,contact_sheet.png,sheets/}`
- `perf/{route,standing}.json`
- `status_panel/`
- `save_isolation.json`

The run takes about 10 minutes on a 2-core software-rendered Linux container, and should be much faster on a Mac.

## Environment of the evidence on this branch

Linux container, 2 CPU cores, no GPU. Xvfb 1280×720×24, Mesa **llvmpipe** (LLVM 20.1.2), OpenGL Compatibility renderer, Godot 4.8.stable.official.6b1d9928d, Jolt. vsync reported 0 (Xvfb). There is no audio device: Godot logs one ALSA error per launch, which is counted as environment noise. The final run was made with the toolkit as an uncommitted working tree over production tree `45be7de`, identical to the baseline for all production paths (`run_capture.sh` would have marked it `+dirty` otherwise).

## Results on the M03 baseline (final run, `evidence/summary.txt`)

| Item | Result |
|---|---|
| Capture | 33/33 rendered at 1280×720, 0 errors, all repeat captures byte-identical (181 s) |
| Reproducibility | 33/33 byte-identical against an earlier separate-process run |
| Headless guard | `NOT_RENDERED`, exit 2, no images |
| vs M03 integrated references | 23 art poses: changed fraction ≤ 0.027 % (median 0.007 %), a diagnostic across different environments. `10_spawn_player` 37.8 % (reference camera mid-ease, see DIAGNOSTICS.md) |
| Checks | 0 errors on all three sets. Sky-floor warnings reviewed: 1 true positive (`boundary`), 1 expected (`01_overhead`), 1 false positive (`prop_orchard_broome_sign`) |
| Route, Linux/llvmpipe | median 177.98 ms, p95 229.012 ms, 167 frames / 30.028 s. Draws median 384 / p95 674 (earlier run 393 / 679: about ±2 % from coarse sampling). Primitives 122212 / 200474. Texture memory 14791037 B |
| Standing probe, Linux/llvmpipe | median 183.935 ms, draws 378, primitives 115856 (not comparable with the route) |
| Console | 1 ALSA error per launch (no audio device, environment noise), 0 project errors |
| Status panel | **Anomaly reproduced and explained:** blank tall panel on every fresh boot or relaunch, and a stale height after shrink-then-grow. See `STATUS_PANEL_ANOMALY.md` |
| Save isolation / no duplicate reward | PASS on the real world |


## Follow-up results (Linux, Xvfb, llvmpipe, Godot 4.8.stable.official.6b1d9928d)

| Item | Result |
|---|---|
| `run_all.sh` end-to-end with the fix | **aggregate exit 0**. 16 recorded steps, failed required: none, timeout backend `timeout` (`evidence/followup/results.json`) |
| Aggregate-status tests (fake Godot) | import exits 1 gives **exit 3**, aborted after 1 step. Import log has a Parse Error: **exit 3**. Godot missing: **exit 3** (preflight). Later steps fail: **exit 1**, all 15 steps still recorded, run under the forced **bash-watchdog** backend (`evidence/followup/aggregate_test_*.json`) |
| `run_bounded` | GNU `timeout` and the bash watchdog both return the command's code on a normal exit and 124 on timeout (including a TERM-ignoring command and a command with children). No processes left. |
| Status panel, real world | **PASS**: 16/16 steps, slack 0 px. Boots: fresh 1280x720 max h 242 / slack 0, autoload 1280x720 max h 267 / slack 0, fresh 640x360 max h 368 / slack 0 |
| Status panel, gameplay fixture | **PASS**: 16/16 steps, slack 0 px, identical numbers |
| Mechanism assertion | PASS on the fix; **FAIL on the unfixed code** (negative control) |
| Capture against the pre-fix capture | 32/33 byte-identical. Only `ui_hud_spawn` changed (1.03 % of pixels, the panel region). Its panel is now 330 × 242 (was 330 × 4367). Sheet: `evidence/followup/ui_hud_spawn_before_after.png` |
| M01 gameplay suite, headless | 1 NOT_RUN, 16 PASS (G14) |
| M01 gameplay suite, Xvfb | 17 PASS |
| M03 gameplay suite, headless | 21 PASS |
| M03 gameplay suite, Xvfb | 21 PASS |
| Save isolation / no duplicate reward | PASS |

G14 (mouse capture) is NOT_RUN headless by design: it needs a display, as in M01. The evidence run's capture metadata records the commit as `8149254…+dirty` because it ran on the uncommitted fix. The committed `systems/ui/status_panel.gd` is byte-identical to the tested file.
**Not executed: macOS, browser/WebGL.**


## Not run, and limits

- **Browser (WebGL) route and pack size: NOT_RUN.** No browser and no export templates in this environment, and this branch owns no export presets. `run_perf.sh --pack=` records the pack size when an export exists. The M03 browser figure is a 3 s *standing* probe and must not be compared with a 30 s route.
- **macOS: nothing executed** (wrappers, capture, perf, status-panel fix). Commands are above. No hardware comparison is claimed between the Linux numbers here and the M03 Mac numbers. Only content-driven counts (draws, primitives, texture memory) are noted as consistent.
- Frame times on llvmpipe are software-rasteriser times.
- The M03 reference images carry no capture metadata beyond the macOS/Metal info in the M03 logs, so `environment_match` is always false against `ref:` sets.
- The third-person M03 references were shot mid camera-ease and cannot be reproduced exactly (6.5 % residual with reference timing).
- Heuristic warnings have known false positives (`DIAGNOSTICS.md`).
- Automated checks do not judge art. Owner visual approval remains false.
