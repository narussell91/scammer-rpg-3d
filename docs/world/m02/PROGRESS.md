# M02 progress

Branch `feature/m02-environment`. Do not merge to main. Owner visual approval is false.

## Gates

- P0: Source hashes checked in `tests/world/test_m02_geometry.py`. No pre-change FPS route exists; `docs/world/HANDOFF.json` is the greybox baseline.
- P1: 27 kit GLBs. The block is `facades.glb`, not those boxes on the lots.
- P2: Style register covers 71 buildings. Party edges require a real shared boundary, and a corner sample no longer paints the rest of the edge.
- P3: Pilot views were shot before the bulk file. The screenshots in `docs/world/m02/screenshots/` are the full-city recapture.
- P4: 71/71 facades, 191085 triangles. Greybox hidden, still the collision shell.
- P5: 207 sidewalk props. 87 pole/trunk boxes. 0 decorative trimeshes. Outdoor dining not placed.
- P6: Desktop tests, captures, and the 30 s route are recorded. Web export is blocked (no preset). Handoff is `docs/world/m02/HANDOFF.md`. Draw calls are over the review threshold and documented there.

## Axis contract

`(x, y, z) = (east, up, -north)`. Props face +Z via `yaw_for_plus_z`. Player and camera face -Z via `yaw_for_forward`.
