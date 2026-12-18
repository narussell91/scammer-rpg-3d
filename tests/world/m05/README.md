# M05-QA: hero-block QA tools

QA-only tools for the Broome/Orchard hero block. They extend the M04 toolkit (`tests/visual/`) and do not replace it. Results, rationale and the checklist are in `docs/qa/m05/`.

| Path | Purpose |
|---|---|
| `run_m05_qa.sh` | One bounded run: import gate, frozen-pose check, M05 capture (via `tests/visual/run_capture.sh`), `compare.py check`/`compare`, windowed defect audit, defect close-ups, and placement validation twice (cross-process determinism). Writes `OUT/results.json`. Exit 0/1/3 as in M04. |
| `world_audit.gd` | Q03 automated defect audit: faces, back faces, collision vs visual, frontage gaps and slits, heights, fog, floating and intersecting props, duplicates, entrances (capsule, approach, curb vs survey), marker yaw. **Run windowed.** |
| `placement_validation.gd` | Q04 placement validation, S1–S3 and R1–R6, plus `--self-test` negative controls. Headless. |
| `baseline/entrance_markers.json` | Frozen gameplay entrance markers that the merged world must preserve. |
| `fixtures/placement/*.json` | Static negative/positive fixtures for the validator (each names the check it must trip). |
| `accepted_findings.json` | Owner-accepted audit findings, so they do not fail `--fail-on`. Empty by default. |
| `tools/make_m05_poses.py` | Generates or `--check`s the frozen pose manifest `tests/visual/poses/m05_hero_block_poses.json` from source geography. |
| `tools/defect_poses.py` | Turns audit findings into close-up camera poses for `capture.gd`. |
| `tools/compare_audit.py` | Diffs two audit reports, printing NEW and RESOLVED findings. Exits 1 on new S1/S2. |

```sh
GODOT=/Applications/Godot.app/Contents/MacOS/Godot tests/world/m05/run_m05_qa.sh ~/m05_qa/mac mac       # macOS
GODOT=godot tests/world/m05/run_m05_qa.sh /tmp/m05_qa/linux linux                                       # Linux (xvfb-run if no DISPLAY)
MANIFEST=res://<placement manifest>.json FAIL_ON=S1,S2 COMPARE_WITH=<baseline>/capture GODOT=… tests/world/m05/run_m05_qa.sh OUT merged
```

Individual tools:
```sh
xvfb-run -a godot --path . -s res://tests/world/m05/world_audit.gd -- --out=$PWD/audit.json [--fail-on=S1,S2]
godot --headless --path . -s res://tests/world/m05/placement_validation.gd -- --out=$PWD/placement.json --self-test [--manifest=res://…]
tests/visual/run_capture.sh OUT LABEL --poses=res://tests/visual/poses/m05_hero_block_poses.json [--only=m05_tp_corner_sw] [--repeat=2]
python3 tests/world/m05/tools/compare_audit.py docs/qa/m05/evidence/audit.json OUT/audit.json
```

On Linux the run takes about 16 minutes with 2 cores and llvmpipe, mostly the 50-pose capture with repeat=2. It should be much faster on a Mac.
