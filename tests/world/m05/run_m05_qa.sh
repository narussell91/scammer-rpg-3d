#!/usr/bin/env bash
# M05-QA: hero-block visual baseline, defect audit and placement validation.
#
#   GODOT=/path/to/godot tests/world/m05/run_m05_qa.sh OUT_DIR [LABEL]
#
# macOS: GODOT=/Applications/Godot.app/Contents/MacOS/Godot tests/world/m05/run_m05_qa.sh ~/m05_qa/mac mac
# Linux: GODOT=godot tests/world/m05/run_m05_qa.sh /tmp/m05_qa/linux linux   (xvfb-run when $DISPLAY is unset)
#
# Optional environment:
#   COMPARE_WITH=<previous OUT_DIR/capture>  diff the M05 poses against an earlier run (same machine!)
#   MANIFEST=res://...json                   M05 placement manifest (schema m05_location_placement/1)
#   FAIL_ON=S1,S2                            audit severities that fail the run (default: none = inventory only)
#   ACCEPTED=res://...json                   accepted-findings list (default tests/world/m05/accepted_findings.json)
#   REPEAT=2                                 capture repeats for the determinism check
#
# Reuses the M04 toolkit unchanged: tests/visual/capture.gd (via run_capture.sh),
# tests/visual/compare.py and tests/visual/lib/bounded.sh. It does NOT re-run the
# M04 suite; the acceptance checklist runs tests/visual/run_all.sh separately.
#
# Exit status: 0 every required step met its expectation; 1 a required step
# failed/timed out; 3 preflight or import aborted (nothing else ran).
# Writes OUT_DIR/results.json and OUT_DIR/summary.txt. Never writes inside the repository.
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
# shellcheck source=../../visual/lib/bounded.sh
. "$REPO/tests/visual/lib/bounded.sh"
GODOT=${GODOT:-godot}
OUT=${1:?usage: run_m05_qa.sh OUT_DIR [LABEL]}; LABEL=${2:-m05}
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
M="$REPO/tests/world/m05"
V="$REPO/tests/visual"
POSES=res://tests/visual/poses/m05_hero_block_poses.json
SUMMARY="$OUT/summary.txt"; : > "$SUMMARY"
STEPS="$OUT/.steps.tsv"; : > "$STEPS"
NEED_XVFB=0
if [ "$(uname)" = "Linux" ] && [ -z "${DISPLAY:-}" ]; then NEED_XVFB=1; fi

record() { # NAME STATUS CODE EXPECTED REQUIRED SECONDS
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$@" >> "$STEPS"
}

step() { # NAME TIMEOUT EXPECTED_CODES REQUIRED command...
  local name=$1 to=$2 expected=$3 required=$4; shift 4
  local t0 code=0 status
  t0=$(date +%s)
  run_bounded "$to" "$@" > "$OUT/$name.log" 2>&1 || code=$?
  case ",$expected," in *",$code,"*) status=PASS ;; *) status=FAIL ;; esac
  [ "$code" -eq 124 ] && status=TIMEOUT
  record "$name" "$status" "$code" "$expected" "$required" "$(( $(date +%s) - t0 ))"
  echo "$name $status (exit $code, expected $expected, $(( $(date +%s) - t0 ))s)" | tee -a "$SUMMARY"
}

wstep() { # windowed step: xvfb-run on display-less Linux
  local name=$1 to=$2 expected=$3 required=$4; shift 4
  if [ "$NEED_XVFB" = 1 ]; then
    step "$name" "$to" "$expected" "$required" xvfb-run -a -s "-screen 0 1280x720x24" "$@"
  else
    step "$name" "$to" "$expected" "$required" "$@"
  fi
}

assert_json() { # NAME FILE PYTHON_EXPR(doc -> bool) DESCRIPTION
  local name=$1 file=$2 expr=$3 desc=$4 ok
  ok=$(python3 -c "import json,sys
try:
    doc=json.load(open(sys.argv[1])); print('yes' if ($expr) else 'no')
except Exception:
    print('no')" "$file" 2>/dev/null)
  if [ "$ok" = "yes" ]; then record "$name:assert" PASS - "$desc" 1 0
  else record "$name:assert" FAIL - "$desc" 1 0; echo "$name:assert FAIL ($desc)" | tee -a "$SUMMARY"; fi
}

finish() { # EXIT_CODE REASON
  python3 - "$OUT" "$STEPS" "$1" "$2" "$LABEL" "$(bounded_backend)" "$("$GODOT" --version 2>/dev/null | head -n 1)" \
    "$(git -C "$REPO" rev-parse HEAD 2>/dev/null)" "$(uname -s) $(uname -r)" <<'PY'
import json, sys
out, steps_file, code, reason, label, backend, engine, commit, os_name = sys.argv[1:10]
steps = []
for line in open(steps_file):
    n, st, c, exp, req, secs = line.rstrip("\n").split("\t")
    steps.append({"name": n, "status": st, "exit_code": c, "expected": exp, "required": req == "1", "seconds": int(secs), "log": n.split(":")[0] + ".log"})
code = int(code)
doc = {"tool": "tests/world/m05/run_m05_qa.sh", "label": label, "commit": commit, "engine": engine, "os": os_name,
       "timeout_backend": backend, "aggregate_exit_code": code,
       "aggregate_status": {0: "PASS", 1: "FAIL", 3: "ABORTED"}.get(code, "FAIL"), "abort_reason": reason or None,
       "failed_required": [s["name"] for s in steps if s["required"] and s["status"] != "PASS"], "steps": steps}
json.dump(doc, open(f"{out}/results.json", "w"), indent=2)
PY
  echo "aggregate: exit $1${2:+ ($2)} -> $OUT/results.json" | tee -a "$SUMMARY"
  rm -f "$STEPS"
  exit "$1"
}

# ---- preflight
pre=""
command -v python3 >/dev/null 2>&1 || pre="python3 not found"
[ -z "$pre" ] && { python3 -c "import PIL, numpy" 2>/dev/null || pre="python3 needs Pillow and numpy"; }
[ -z "$pre" ] && { "$GODOT" --version >/dev/null 2>&1 || pre="Godot not runnable: $GODOT"; }
[ -z "$pre" ] && [ "$NEED_XVFB" = 1 ] && { command -v xvfb-run >/dev/null 2>&1 || pre="Linux without DISPLAY needs xvfb-run"; }
command -v git >/dev/null 2>&1 || pre="${pre:-git not found}"
if [ -n "$pre" ]; then record preflight FAIL - dependencies 1 0; echo "preflight FAIL: $pre" | tee -a "$SUMMARY"; finish 3 "preflight: $pre"; fi
echo "engine: $("$GODOT" --version)  commit: $(git -C "$REPO" rev-parse HEAD)  label: $LABEL  timeout: $(bounded_backend)" | tee -a "$SUMMARY"

# ---- import gate (same rule as the M04 runner)
step import 900 0 1 "$GODOT" --headless --path "$REPO" --import
if grep -E "^(SCRIPT ERROR|ERROR|USER ERROR)|Parse Error|Failed to load script|Failed loading resource|Error importing" "$OUT/import.log" > "$OUT/import_errors.txt" 2>/dev/null; then
  record import:errors_in_log FAIL - "no ERROR lines" 1 0
  finish 3 "Godot import reported errors; dependent steps not run"
fi
rm -f "$OUT/import_errors.txt"
grep -q "	PASS	" <<< "$(tail -n 1 "$STEPS")" || finish 3 "Godot import failed or timed out; dependent steps not run"

# ---- Q02 baseline capture (frozen poses) + M04 check
step poses_frozen 60 0 1 python3 "$M/tools/make_m05_poses.py" --check
step capture 2400 0 1 env GODOT="$GODOT" CAPTURE_TIMEOUT=2350 "$V/run_capture.sh" "$OUT/capture" "$LABEL" --poses="$POSES" --repeat="${REPEAT:-2}"
assert_json capture "$OUT/capture/capture.json" "doc['status']=='RENDERED' and len(doc['images'])==len(json.load(open('$REPO/tests/visual/poses/m05_hero_block_poses.json'))['poses'])" "every M05 pose rendered"
step check_capture 300 0 1 python3 "$V/compare.py" check "$OUT/capture" --out "$OUT/check_capture"
if [ -n "${COMPARE_WITH:-}" ]; then
  step compare_previous 900 0 1 python3 "$V/compare.py" compare "$COMPARE_WITH" "$OUT/capture" --out "$OUT/compare_previous"
fi

# ---- Q03 defect audit (windowed: MultiMesh transforms need a real rendering server)
AUDIT_ARGS="--out=$OUT/audit.json"
[ -n "${FAIL_ON:-}" ] && AUDIT_ARGS="$AUDIT_ARGS --fail-on=$FAIL_ON"
[ -n "${ACCEPTED:-}" ] && AUDIT_ARGS="$AUDIT_ARGS --accepted=$ACCEPTED"
# shellcheck disable=SC2086
wstep audit 1500 0 1 "$GODOT" --path "$REPO" -s res://tests/world/m05/world_audit.gd -- $AUDIT_ARGS
assert_json audit "$OUT/audit.json" "doc['display_server']!='headless' and 'faces' in doc['stats']" "audit ran windowed and completed"
step defect_poses 60 0 0 python3 "$M/tools/defect_poses.py" "$OUT/audit.json" "$OUT/defect_poses.json" --max-per-check 3
if [ -s "$OUT/defect_poses.json" ]; then
  step defect_closeups 1200 0 0 env GODOT="$GODOT" CAPTURE_TIMEOUT=1150 "$V/run_capture.sh" "$OUT/defects" "${LABEL}_defects" --poses="$OUT/defect_poses.json"
fi

# ---- Q04 placement validation (+ negative controls), twice for cross-process determinism
PV_ARGS=""
[ -n "${MANIFEST:-}" ] && PV_ARGS="--manifest=$MANIFEST"
# shellcheck disable=SC2086
step placement 600 0 1 "$GODOT" --headless --path "$REPO" -s res://tests/world/m05/placement_validation.gd -- --out="$OUT/placement.json" --self-test $PV_ARGS
assert_json placement "$OUT/placement.json" "doc['self_test']['ran'] and not doc['self_test']['not_caught'] and len(doc['self_test']['controls'])>=20" "every negative control caught"
# shellcheck disable=SC2086
step placement_rerun 600 0 1 "$GODOT" --headless --path "$REPO" -s res://tests/world/m05/placement_validation.gd -- --out="$OUT/placement_rerun.json" $PV_ARGS
assert_json placement_rerun "$OUT/placement_rerun.json" "doc['signature_sha256']==json.load(open('$OUT/placement.json'))['signature_sha256']" "placement signature identical across processes"

failed=$(awk -F'\t' '$5==1 && $2!="PASS"' "$STEPS" | wc -l | tr -d ' ')
if [ "$failed" -gt 0 ]; then finish 1 "$failed required step(s) failed"; else finish 0 ""; fi
