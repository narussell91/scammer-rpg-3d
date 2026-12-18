# M05 integration acceptance checklist: Broome/Orchard hero block

This checklist applies to the merged environment on `integration/m05-hero-block`, after the placement, storefront and location-asset branches are integrated. It does not authorise a merge into `main`. **Owner visual approval is a separate decision** that this checklist does not imply.

Record every item as **PASS / FAIL / ISSUE (accepted) / N/A**, with evidence paths. Use the sign-off table at the end.

Severity scale (same as the defect inventory):
- **S1** blocks gameplay.
- **S2** is a major visible or gameplay defect.
- **S3** is minor.
- **S4** is cosmetic or informational.

Classifications:
- **Confirmed**: measured and reproducible.
- **Candidate**: measured, but a human must decide whether it is wrong.
- **Subjective**: an art-direction observation. It is never blocking unless the owner decides otherwise.

## 0. Preconditions

- [ ] **0.1** Godot `4.8.stable.official.6b1d9928d`, Compatibility renderer. Record `godot --version`.
- [ ] **0.2** Run from a clean checkout of the integration commit: `git status --porcelain` is empty, and `run_capture.sh` must not tag the commit `+dirty`.
- [ ] **0.3** The baseline for every comparison is `docs/qa/m05/evidence/` on `feature/m05-location-qa`. Use the same OS/GPU class as the baseline (Linux + llvmpipe) for pixel comparisons. A macOS run is a separate baseline: capture it once on the pre-merge tree, then once on the merged tree.
- [ ] **0.4** `python3 tests/world/m05/tools/make_m05_poses.py --check` prints `poses frozen: OK`. If it does not, the cameras moved and comparisons are invalid.

## A. Automated gates (all must pass)

| # | Command | Pass condition |
|---|---|---|
| A1 | `GODOT=… tests/world/m05/run_m05_qa.sh OUT m05_merged` with `MANIFEST=res://<placement manifest>` and `FAIL_ON=S1,S2` | **Exit 0**. `OUT/results.json` has `failed_required: []`. |
| A2 | same run: `OUT/placement.json` | `status: PASS`. R1–R3, R5 and R6 are PASS. **R4 is PASS** (NOT_APPLICABLE is not acceptable once the merged tree has manual placements). `self_test.not_caught: []`. |
| A3 | same run: `placement_rerun` assert | The signature SHA-256 is identical across two processes (deterministic placement). |
| A4 | same run: `OUT/audit.json` | `blocking: []`. No S1 findings. Every S2 is either fixed or listed in `tests/world/m05/accepted_findings.json` with an owner reason. |
| A5 | `python3 tests/world/m05/tools/compare_audit.py docs/qa/m05/evidence/audit.json OUT/audit.json` | Exit 0: no new S1 or S2 findings. Review every NEW S3 finding and record it in the defect inventory. RESOLVED entries confirm the fixes. |
| A6 | `COMPARE_WITH=docs/qa/m05/evidence/capture` (same machine class), or `python3 tests/visual/compare.py compare <baseline capture> OUT/capture --out OUT/cmp` | The report exists. Every pose whose changed fraction exceeds about 0.5 % is reviewed in section B. Expected changes are confined to the storefront, clearance, third-person-entrance and party-wall groups. Unexpected change in `m05_xing_*`, `m05_ped_*` or the roofline views must be explained. |
| A7 | `GODOT=… tests/visual/run_all.sh OUT_M04 m05_merged` (the M04 suite, unchanged) | **Exit 0**: import gate, 33 rendered and repeat-identical images, headless guard, status-panel regression and save isolation. The `compare_ref_integrated` *diff values* will rise for storefront poses. That is expected and is not a failure. |
| A8 | Gameplay runtime suites, called directly: `godot --headless --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=$PWD/rt_headless.json` and `xvfb-run -a godot --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=$PWD/rt_xvfb.json` (windowed on macOS). Then `bash tests/game/m03/run_m03.sh` (the script is not marked executable in the repo). | `run_tests.gd`: 0 FAIL. Windowed: 17/17 PASS. Headless: 16 PASS, with G14 `NOT_RUN` because it needs a display. `run_m03.sh`: every `M03-*` line PASS. **Do not gate on `tests/game/run_all.sh`.** On an integration tree its `G18` ownership check always fails, because it diffs against the M01 base and the M01 path list, and `G20` reports keyword REVIEW lines. Neither is a regression. `run_m03.sh` writes evidence under `docs/game/m03/evidence/`, so run it in a scratch clone or revert that path afterwards. |
| A9 | `xvfb-run -a godot --path . -s res://tests/integration/walk_favor.gd` (or windowed on macOS) | The Coffee Run completes on the merged world. It writes to `docs/integration/m03/screenshots`, so use a scratch clone. |
| A10 | Performance: `tests/visual/perf/run_perf.sh OUT/perf.json route LABEL` | **Report only.** Record the median and p95 frame time, draws and primitives next to the M04 numbers (`docs/qa/m04/evidence/perf`). There is no pass/fail threshold, by constraint: no hard browser performance limits. The owner reads the delta. |

Expected headless noise: one ALSA error per launch (no audio device), plus one `Condition "!v.is_finite()"` from the placement self-test's NaN control. Any other `ERROR` line must be explained.

## B. Manual visual acceptance (1280×720, 100 % zoom, merged capture beside the baseline)

The general M04 categories still apply: boundary voids, floating windows, grounded props, signage, seams, glass and style. See `docs/qa/m04/MANUAL_CHECKLIST.md`. Below are the **hero-block items**, by pose group. Quote the pose ID in every note.

### B1. Intersection, four approaches (`m05_xing_from_*`)
- [ ] All four corners read as complete buildings. No missing walls, no sky visible through a facade, and no grey "hollow shell" visible at any seam.
- [ ] Storefront signs facing the intersection are readable at the approach distance (26 m). Signs are not mirrored, clipped or z-fighting.
- [ ] No unexpected change from the baseline in the far street (the backdrop and fog are unchanged unless an art change was planned).

### B2. Pedestrian eye level (`m05_ped_corner_*`)
- [ ] The curb, sidewalk and building base meet without gaps or floating edges at each corner.
- [ ] Corner furniture (signal poles, signs, hydrants) stands on the sidewalk and does not intersect the building or the curb ramp.
- [ ] **Subjective, not blocking:** haze level and sky colour. The baseline fog is exponential, density 0.0045: 20 % at 50 m and 36 % at 100 m, with the sky fully fogged (see M05-D09). Record an opinion and route it to art direction.

### B3. Third-person (`m05_tp_corner_*`, `m05_tp_entrance_*`)
- [ ] The player character is fully visible and not hidden by awnings, signs or poles. **The baseline fails this at all four corners** (M05-D01: the camera sits behind awnings or canopies, which are decorative geometry without collision). It must be fixed or explicitly accepted by the owner.
- [ ] At each entrance approach, the storefront and door are framed behind the player, and the player stands on sidewalk rather than roadbed where the survey allows (M05-D04).
- [ ] Note: `m05_tp_corner_*` captures can differ between repeats (spring-arm contact). Judge them visually, not by pixel diff.

### B4. Storefronts (`m05_shop_*_front`, `m05_shop_*_oblique`)
- [ ] Each authored storefront fills its surveyed interval and does not extend past the party wall into the neighbour. Check the west end of Luke's (M05-D08) and the Bar Valentina / Dudley's junction.
- [ ] Exactly one storefront per business: no ghost generic interval behind or beside it (automated R3, confirmed visually).
- [ ] Door openings are where `LOCATION_REGISTER` puts the entrance marker. No tenant or residential door is covered (M05 art README integration gate).
- [ ] Glazing: interior displays read through the glass. No sorting errors, no opaque panes unless intended.
- [ ] Signage lettering is the authorised artwork, not placeholder font text (art README).
- [ ] **Subjective, not blocking:** proportions, palette and weathering against the owner-supplied concepts. Record these as observations.

### B5. Building boundaries and party walls (`m05_party_*`, `m05_roofline_*`)
- [ ] Party walls are continuous where the footprints are contiguous. There is no slit through to the hollow building interior.
- [ ] The three source-footprint gaps (M05-D02) are either verified as real alleys (owner note, then add them to `accepted_findings.json`) or closed by the world agent. Either way, they render as deliberate: a back wall, no void, no see-through.
- [ ] Rooflines step plausibly between neighbours. Exposed party walls above a lower neighbour are textured, not blank or missing.
- [ ] Authored storefront modules do not stretch across the facade above them (art README: "Never stretch the module across the whole frontage").

### B6. Sidewalk and entrance clearance (`m05_clear_*`, `m05_plan_*`)
- [ ] The magenta 0.32 × 1.8 m capsule on each entrance marker stands clear of geometry. Nothing passes through it (automated R5 / `entrance_blocked`, confirmed visually).
- [ ] The door is directly behind the capsule. No awning post, planter, bin or bollard sits in the approach (automated `entrance_approach_obstructed`).
- [ ] The plan view shows a continuous walkable sidewalk from the door to the corner. The curb line is unbroken.

### B7. Overview (`m05_pilot_plan`)
- [ ] The footprints in the plan match the surveyed footprints: no building shifted, rotated or rescaled, and no new gap. The plan is washed out by fog at this camera height (capture artefact, M05-D09). Judge the shapes, not the contrast.

## C. Runtime / playtest (windowed; owner does the macOS pass locally)

- [ ] **C1** Walk the full perimeter of the four corner blocks at walking speed. There are no invisible walls in front of storefronts and no gaps that let the player into a building (automated collision probes found no mismatch at 1.2 m. Spot-check the recessed doors).
- [ ] **C2** At each of the 5 entrances, approach and press **F**. The entrance prompt appears only in proximity, `BusinessEntrance` emits the entry request with the right `business_id`, and no prompt fires from inside a wall.
- [ ] **C3** Orbit the camera 360° at every corner and in front of every storefront. The camera does not clip into awnings or signs, and the player is not hidden for more than a moment (M05-D01).
- [ ] **C4** Run the Coffee Run favor loop end to end. Rewards are not duplicated (A9, plus the M04 save isolation in A7).
- [ ] **C5** Web export: build and load once, and record load time and frame time as information only (no threshold).

## D. Placement-specific acceptance

- [ ] **P-1** The placement manifest validates with S1–S3 PASS (A2).
- [ ] **P-2** Every manual placement is honoured exactly (R4 PASS).
- [ ] **P-3** For every placed location, the procedural interval is hidden and no hole remains (R3 PASS), and every `replaces` target is hidden.
- [ ] **P-4** The 5 gameplay entrance markers are unchanged from `tests/world/m05/baseline/entrance_markers.json` (R5 PASS). Any intended change needs an owner-approved update to that baseline, in its own commit.
- [ ] **P-5** No runtime asset path points into `art_source/`, and every GLB is imported (S2 PASS).
- [ ] **P-6** Placement is deterministic within and across processes (R6, A3).
- [ ] **P-7** If a placement *generator* exists, run it twice. Every `placement_source: "manual"` row must be byte-identical before and after (overrides survive regeneration). N/A only if there is no generator.

## Sign-off

| Section | Result | Evidence | Reviewer | Date |
|---|---|---|---|---|
| 0 Preconditions | | | | |
| A Automated gates | | `OUT/results.json`, `OUT_M04/results.json` | | |
| B Manual visual | | review notes with pose IDs | | |
| C Runtime / playtest | | playtest notes, macOS | | |
| D Placement | | `OUT/placement.json` | | |
| Owner visual approval | **separate decision** | | Nate | |
