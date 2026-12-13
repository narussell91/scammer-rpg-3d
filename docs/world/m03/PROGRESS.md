# M03 world refinement progress

Branch `feature/m03-world-refinement`. Do not merge to main. Owner visual approval is false.

Base SHA: `4c32a71fea138e40d216142317a1b7eab52aa472`. Head SHA is `git rev-parse HEAD` after the M03-B commit.

## Packages

- W0 baseline: recorded in `baseline_performance.json` and `draw_profile_before.json`. Same route as M02, 730 median draws, 106738 triangles, 139 fps on this machine with vsync mode 1 not locking the swap. M02's historical 60 fps file was left in `docs/world/m02/performance.json`.
- W1 ground: `tools/art/m02/ground_continuity.py` fills 4905 m² of unintended holes and adds a 1.15 m boundary wall. Courtyards and surveyed road, sidewalk, and building interiors stay uncovered by the fill. Rays 4/4.
- W2 materials: quieter asphalt and concrete, new lot texture, ambient 0.62, sun 1.0. No invented lane markings.
- W3 batches: 36 m cells, 255 batches at runtime. Median draws 339. Stretch target 200 not met. Route p95 draws 504. Two shadow splits.
- W4 adapter: missing production manifest keeps generic fronts. Synthetic fixture replaces only Luke's.
- W5 web: single-threaded export, local HTTP, Chrome 158. Median 59.9 fps. Five entrance signals. See `web_browser.json`.
- W6: geography, M02, M03, world, and game suites run. G14 mouse capture NOT_RUN in headless. Handoff is `HANDOFF.md`.

## Exceptions

`project.godot` was not edited. The web console reports a missing fixture scene because `game/main.tscn` still references it and `tests/` is excluded from the pack. `--world=` loads the surveyed block after that error.
