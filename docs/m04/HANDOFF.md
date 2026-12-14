# M04 hero intersection handoff

`owner_visual_approval`: **false**. Stop here. Do not merge to main. Do not spread cornices, window cards, air conditioners, or the new storefront treatment to the other buildings until Nate says so.

The delivering commit is `git rev-parse HEAD` on `feature/m04-environment-art`. Base is `c1808768d217e49e45010dbda098a550d9c72baa`. The contract commit is `1a68926e4a639bcef56d2644f12243a3e6f156f6`.

## What changed

The shared material library, the street shader, and single-sided glass are neighborhood-wide, because those surfaces already shared one set of textures. The new architecture is not. Window cards, air conditioners, cornice lips, and the backdrop live in `world/buildings/generated/m04/hero_dressing.glb` and cover bins 1005447, 1005274, and 1005448 only. The five hero storefronts, four parked vehicles, and two street trees were replaced in place. Surveyed footprints, entrance markers, spawn, and door centers are unchanged.

Matched frames: `docs/m04/evidence/before/` is the M03 look. `light_neutral`, `light_warm`, and `light_hazy` are the three trials. `after/` is the locked scene environment. Direction is in `ART_DIRECTION.md`.

## Locked decision

Muted daylight with a higher sun and light fog. Warm afternoon was rejected as an orange grade. Density 0.012 haze was rejected because it buried the storefronts. Neutral overcast remains the flat control.

## Tests

| Check | Result |
| --- | --- |
| `python -m unittest discover -s tests/world` | 25 passed |
| `validate_m03.gd` | facade batches 255, 5 storefronts, ground rays 4/4, boundary collision pass |
| `tests/game/run_tests.gd` | 17 results, 0 FAIL. G14 mouse-capture is NOT_RUN headless |
| `tests/game/m03/run_m03_tests.gd` | 21 results, 0 FAIL, including Coffee Run W01 on Broome/Orchard and save/load |
| `perf_m03.gd` 30 s, 1280×720, Compatibility | median 119.7 fps, 8.35 ms, p95 13.28 ms, draws 396 / p95 647, tris 126937 / p95 202488, textures 34.0 MiB |
| Chrome ANGLE probe | fog on, sky mode 2, five `entry_requested` signals, Coffee Run reward once, save written, 5 storefronts. Standing sample after the walk: 59.9 fps, p95 16.8 ms, textures 32.0 MiB |
| `tests/game/m03/run_m03.sh` | not used as a product result. That shell treats any `world/` edit as an ownership failure against another branch |

Historical `docs/world/m03/performance.json` and `validation_runtime.json` were restored after the runs. The new numbers are `docs/m04/performance.json` and `docs/m04/evidence/`.

Draw-call median 396 is above the 350 review line and equal to the shipped M03 median. Triangle p95 202488 sits next to the M03 p95 of 202785. The hero mesh is 734 triangles. Those figures are not a reason to strip the intersection.

## Known flaws

- The outward boundary camera still sees the end of the skirt. It looks away from the block. Sidewalk views of Orchard and Broome close in haze and the backdrop.
- The street tree is a young cutout canopy, not a full crown.
- Some upper windows are intentionally plain.
- Fictional tags are faint marks on the brick band above Luke's tenant door. Intercom 6 and intercom 12 sit on the tenant jamb. Both moves are artistic placement, not surveyed graffiti.
- Storefront manifest `verification_status` was rewritten to `generated` by the Blender export. Door centers are the same: Luke's −1.311, Bar Valentina 3.489, Dudley's 2.151, Sunday to Sunday −0.025, Kallmeyer 0.764.
- Headless Chrome received no external key or mouse event (`moved 0.0`). The probe scripted the walk and the five interactions.
- The browser fps number is a 3 s standing sample after that walk, not the 30 s desktop polyline. A SwiftShader control measured 6.1 fps and is not the reported figure.

## Next

Wait for Nate. If the hero intersection is approved, the following pass can carry the cornice, window treatment, and storefront logic outward. Until then, leave the other footprints alone.
