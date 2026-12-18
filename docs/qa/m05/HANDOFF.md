# M05-QA handoff: hero block visual and runtime QA

- **Branch:** `feature/m05-location-qa`, based on `34b29f7`, the head of `integration/m05-hero-block` (tree identical to `integration/godot-m04`).
- **Contract:** `M05_LOCATION_QA_CONTRACT.json`.
- **Owner visual approval: not claimed.** Nothing was merged into `main` or any other branch.

## Ownership and constraints

All changes are under `tests/world/m05/`, `tests/visual/poses/m05_hero_block_poses.json` (a new file next to the M04 pose set) and `docs/qa/m05/`.

The following are **unchanged**: production gameplay code (`game/`, `player/`, `systems/`), world geometry and data (`world/`, `assets/`), `project.godot`, `export_presets.cfg` and every M04 QA file. No Blender assets were authored. No performance threshold was added: performance is report-only (checklist A10).

All probe bodies and mutations exist only in memory during a run. Nothing is written under `res://`. `run_capture.sh` would tag the commit `+dirty` if a production path had changed, and every capture reports the clean commit.

## Q01: toolkit review (reuse first)

**Reused unchanged:**

| Existing piece | M05 use |
|---|---|
| `tests/visual/capture.gd` + `run_capture.sh` | All M05 captures, through a new pose manifest (`--poses=`) and per-defect close-up manifests (absolute path). Same determinism flags, metadata and headless guard. |
| `tests/visual/compare.py` | `check` on the M05 set. `compare` against the baseline in acceptance (A6). |
| `tests/visual/lib/bounded.sh` | Every step of `run_m05_qa.sh` (portable timeouts, macOS bash 3.2). |
| `tests/visual/run_all.sh` | Acceptance gate A7 (33 poses, headless guard, status-panel regression, save isolation). |
| `tests/visual/perf/run_perf.sh` | Acceptance A10, report only. |
| `docs/qa/m04/MANUAL_CHECKLIST.md` | Referenced, not copied. The M05 checklist adds hero-block items only. |
| `tests/game/run_tests.gd`, `tests/game/m03/run_m03.sh`, `tests/integration/walk_favor.gd` | Gameplay regression gates A8–A9. They write evidence into tracked paths, so run them in a scratch clone. `tests/game/run_all.sh` is not a usable gate on integration trees (its `G18` ownership check always fails there). |

**Gaps that M05 needed and the M04 toolkit did not cover:**
1. Every M04 check was image-based. Nothing measured geometry, so faces, gaps, collision and entrances were unmeasured. That is the job of `world_audit.gd`.
2. The M04 poses were the frozen M03 cameras. None covered the four approaches, pedestrian corners, party walls or entrance clearance. That is the job of `m05_hero_block_poses.json`.
3. Nothing validated placement data. That is the job of `placement_validation.gd`.
4. **Under `--headless` the dummy rendering server returns identity MultiMesh instance transforms**, so a headless prop audit is meaningless. A first headless run produced 199 false "duplicate instance" findings. The audit therefore runs windowed and reports `NOT_RUN` for MultiMesh items when headless.

## Q02: baseline visual evidence

There are **50 frozen poses**. They are generated from source geography by `tests/world/m05/tools/make_m05_poses.py`, never from rendered geometry, and `--check` guards that they stay frozen.

| Group | Poses | Notes |
|---|---|---|
| Intersection, four approaches | `m05_xing_from_{orchard_north,orchard_south,broome_east,broome_west}` | Centreline, 26 m out, eye height 1.62 m |
| Pedestrian eye level | `m05_ped_corner_{ne,nw,se,sw}` | On each sidewalk corner, off the signal poles, looking diagonally across |
| Third-person | `m05_tp_corner_*` (4), `m05_tp_entrance_*` (5) | Real `player.tscn` and CameraController, 180 settle frames |
| Storefront frontal / oblique | `m05_shop_*_{front,oblique}` (10) | The M03 shop cameras, frozen verbatim (`source_pose`), so M04 and M05 are directly comparable |
| Building boundary / party walls | `m05_party_*`, `m05_roofline_*` (12) | Six frontage junctions, including the three source-footprint gaps |
| Sidewalk and entrance clearance | `m05_clear_*`, `m05_plan_*` (10) | A 0.32 × 1.8 m player-size capsule on each gameplay marker, plus a 12 m top-down plan |
| Overview | `m05_pilot_plan` | 90 m orthographic |

- **Result:** 50/50 rendered at 1280×720 with 0 errors (`evidence/capture/`, `capture.json`, `check_capture/check.json`).
- **Determinism:** 49/50 poses are repeat-identical within the run. `m05_tp_corner_ne` is not (spring-arm contact, see M05-D01). All 50 first-capture hashes were byte-identical across two separate full runs.
- **Contact sheets:** `evidence/contact_sheets/*.jpg`.
- **Close-ups:** 13 defect close-ups are in `evidence/defects/`.

## Q03: defect inventory

Full table: `DEFECT_INVENTORY.md` / `defects.json`. Raw probe output: `evidence/audit.json`, with 55 findings (27 S3, 28 S4, **0 S1, 0 S2 from the probes**).

| ID | Sev | Class | Summary |
|---|---|---|---|
| M05-D01 | **S2** | confirmed | Third-person camera behind awnings or canopies at all four corners; the player is hidden. Found visually; decorative meshes have no collision. |
| M05-D02 | S3 | candidate | Full-depth alleys visible where the source footprints have gaps, including **1.36 m inside the hero block** (Bar Valentina's building / Kallmeyer). Verify against reality. |
| M05-D03 | S3 | confirmed | Rear and court facades missing or set back 5–8 m (8/423 probes, none street-facing). |
| M05-D04 | S3 | confirmed | Runtime curb 0.6–0.9 m closer to every door than the surveyed sidewalk. Luke's has 0.6 m of sidewalk in front of the door. |
| M05-D10 | S3 | confirmed | Entrance marker yaw has its sign flipped relative to `LOCATION_REGISTER.entrance_facing` (latent). |
| D05–D09, D11 | S4 | candidate / subjective | +2.35 m facade tops (likely bulkheads), ray-level seam slits not visible in close-ups, three possibly floating litter props, the Luke's drainpipe/neighbour junction, fog (**subjective**: 20 % at 50 m, 36 % at 100 m), and offset rear window surrounds. |

No defect was found for:
- street-facing missing faces
- inverted faces
- collision vs visual mismatch (1.2 m probes, and the curb at all entrances)
- duplicate meshes, double storefronts or duplicate prop instances
- blocked entrances

## Q04: automated placement validation

`tests/world/m05/placement_validation.gd`, described in `PLACEMENT_VALIDATION.md`:
- Static checks S1–S3: unique IDs, valid paths, finite transforms.
- Runtime checks R1–R6: unique nodes, finite and non-mirrored transforms, procedural replacement, manual overrides, entrance markers against a frozen baseline, determinism.

**`--self-test` runs 22 negative controls** (11 fixtures, 8 world mutations, a signature perturbation and 2 override rows), and every one must be caught.

- **Result on the integration target:** PASS. R4 is NOT_APPLICABLE because the placement branch has no manifest yet. 22/22 controls are caught, and the signature is identical across processes.
- **Interface proposal:** `PLACEMENT_VALIDATION.md` proposes the `m05_location_placement/1` manifest schema and the `Location_<id>` / `m05_location_id` runtime convention for the placement agent. It is not implemented by QA and needs owner and placement-agent agreement. The runtime checks do not depend on the manifest format.

## Q05: acceptance checklist

`ACCEPTANCE_CHECKLIST.md` covers:
- Preconditions.
- 10 automated gates: the M05 runner with `FAIL_ON=S1,S2` and the real manifest, placement R4 required, cross-process determinism, an audit diff against this baseline (`compare_audit.py`), an image diff, the M04 suite, gameplay suites, the walk test, and report-only performance.
- Manual visual items per pose group, each tied to defect IDs.
- Runtime playtest steps, including the macOS pass.
- Placement items P-1…P-7.
- A sign-off table.

## Commands

```sh
# Everything M05 (bounded; Linux uses xvfb-run automatically when $DISPLAY is unset):
GODOT=/Applications/Godot.app/Contents/MacOS/Godot tests/world/m05/run_m05_qa.sh ~/m05_qa/mac_baseline mac
GODOT=godot tests/world/m05/run_m05_qa.sh /tmp/m05_qa/linux linux
# Acceptance on the merged tree:
MANIFEST=res://<placement manifest>.json FAIL_ON=S1,S2 COMPARE_WITH=docs/qa/m05/evidence/capture \
  GODOT=godot tests/world/m05/run_m05_qa.sh /tmp/m05_qa/merged merged
python3 tests/world/m05/tools/compare_audit.py docs/qa/m05/evidence/audit.json /tmp/m05_qa/merged/audit.json
GODOT=godot tests/visual/run_all.sh /tmp/m05_qa/m04_merged merged          # M04 regression gate
```

The individual tools are listed in `tests/world/m05/README.md`. Runner exit codes: **0** all required steps pass; **1** a required step failed or timed out; **3** preflight or import aborted.

## Test evidence (this branch)

Environment:
- Linux container, 2 CPU cores, no GPU.
- Xvfb 1280×720×24 with Mesa **llvmpipe** (LLVM 20.1.2), OpenGL Compatibility.
- Godot **4.8.stable.official.6b1d9928d** (official Linux build, the same build string as M03/M04), Jolt.
- No audio device: one ALSA error per launch, which is environment noise.

| Run | Result |
|---|---|
| `run_m05_qa.sh` final (`evidence/results.json`, `summary.txt`) | **aggregate exit 0**: 13 recorded steps, no required step failed. Capture took 865 s; audit 2 s; placement 5 s plus 2 s for the rerun. |
| Reproducibility | A second full run (`run1`) gave identical capture hashes (50/50), an identical audit (`compare_audit.py`: 0 new, 0 resolved) and an identical placement signature `1e86e5267440…`. |
| M04 suite on this branch (`tests/visual/run_all.sh`) | **aggregate exit 0**: all 15 steps PASS, including the 33-pose capture, the headless guard, the status-panel regression (default and fixture) and save isolation (`evidence/regression/m04_results.json`) |
| Gameplay M01 (`tests/game/run_all.sh`, scratch worktree at `34b29f7`) | `run_tests.gd`: **17/17 PASS** windowed; 16 PASS + G14 NOT_RUN headless. The wrapper `run_all.sh` exits 1 only because of `G18` (an M01-branch ownership diff, which always fails on an integration tree) and `G20` REVIEW. Neither is a regression; see checklist A8 (`evidence/regression/m01_runtime_xvfb.json`). |
| Gameplay M03 (`tests/game/m03/run_m03.sh`, scratch worktree) | **Not run.** It was stopped partway through; the long run was interrupted. It remains acceptance gate A8. The script is not executable in the repo, so invoke it with `bash`. |
| `shellcheck -x -P SCRIPTDIR tests/world/m05/run_m05_qa.sh` | clean |

## Known limitations and assumptions

- **Not executed on macOS.** The Mac baseline must be captured locally. Pixel comparisons are valid only like-for-like, so a Mac baseline is not comparable to the Linux/llvmpipe evidence here. The wrappers use the M04 bash-3.2-safe patterns, but the M05 runner has only been run on Linux.
- **Not playtested interactively.** The runtime claims come from scripted probes and real `player.tscn` captures. Checklist section C is the owner's interactive pass.
- **Pre-M05 baseline.** The placement, storefront and location-asset branches are not integrated (placement has no commits; the asset branches are Blender sources without runtime GLBs). Everything here describes the M04 world that M05 changes.
- **Heuristic thresholds.** A slit under 0.25 m counts as ray-level, a floating gap under 0.15 m is a candidate, a height delta over max(1.5 m, 8 %) is flagged, and a curb more than 0.3 m from the survey is flagged. Each is stated in the finding text, and a reviewer may tune them.
- **D01 was found by visual review**, not by an automated check. The audit has no camera-occlusion probe. Checklist B3/C3 cover it manually.
- **D02 / D04 need the real world.** Source-footprint gaps and the sidewalk offset are measured against NYC data, but whether the alleys exist on Orchard and Broome, and whether the curb inset is intended, is a decision for the world agent and the owner.
- **The R5 baseline freezes markers as authored.** D10 shows the authored yaw disagrees with the register. If the owner fixes the marker yaw, update `baseline/entrance_markers.json` in the same owner-approved change.
- **Evidence size.** About 40 MB of PNG evidence, the same order as M04 (33 MB). The PNGs are kept lossless so `compare.py` can diff them.
