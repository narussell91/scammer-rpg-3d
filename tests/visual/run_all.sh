#!/usr/bin/env bash
# M04-QA: run the visual / performance / UI diagnostic toolkit once.
#   GODOT=/path/to/godot tests/visual/run_all.sh OUT_DIR [LABEL]
# macOS:  GODOT=/Applications/Godot.app/Contents/MacOS/Godot tests/visual/run_all.sh ~/m04_qa/mac mac_m5
# Linux:  GODOT=godot tests/visual/run_all.sh /tmp/m04_qa/linux linux   (xvfb-run when $DISPLAY is unset)
# Optional: COMPARE_WITH=<previous capture dir>  PACK=<exported .pck>
#
# Writes OUT_DIR/results.json (structured, per step) and OUT_DIR/summary.txt.
# Aggregate exit status:
#   0  every required step produced its expected outcome
#   1  at least one required step failed, timed out or produced an unexpected code
#   3  preflight or the initial Godot import failed; dependent steps were NOT run
# Expected non-zero outcomes are not failures: the headless guard must exit 2
# (NOT_RENDERED) with zero images.
# Portable: macOS bash 3.2 and Linux; bounded via tests/visual/lib/bounded.sh.
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
# shellcheck source=lib/bounded.sh
. "$REPO/tests/visual/lib/bounded.sh"
GODOT=${GODOT:-godot}
OUT=${1:?usage: run_all.sh OUT_DIR [LABEL]}; LABEL=${2:-run}
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
V="$REPO/tests/visual"
SUMMARY="$OUT/summary.txt"; : > "$SUMMARY"
STEPS="$OUT/.steps.tsv"; : > "$STEPS"
NEED_XVFB=0
if [ "$(uname)" = "Linux" ] && [ -z "${DISPLAY:-}" ]; then NEED_XVFB=1; fi

# step NAME TIMEOUT EXPECTED_CODES(comma list) REQUIRED(1|0) command...
step() {
  local name=$1 to=$2 expected=$3 required=$4; shift 4
  local t0 code=0 status
  t0=$(date +%s)
  run_bounded "$to" "$@" > "$OUT/$name.log" 2>&1 || code=$?
  case ",$expected," in *",$code,"*) status=PASS ;; *) status=FAIL ;; esac
  [ "$code" -eq 124 ] && status=TIMEOUT
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$name" "$status" "$code" "$expected" "$required" "$(( $(date +%s) - t0 ))" >> "$STEPS"
  echo "$name $status (exit $code, expected $expected, $(( $(date +%s) - t0 ))s)" | tee -a "$SUMMARY"
}

# Post-check a step's own result file: downgrade PASS to FAIL when the file
# contradicts the exit code (e.g. guard must report NOT_RENDERED with 0 images).
assert_json() { # NAME FILE PYTHON_EXPR(doc -> bool) DESCRIPTION
  local name=$1 file=$2 expr=$3 desc=$4 ok
  ok=$(python3 -c "import json,sys
try:
    doc=json.load(open(sys.argv[1])); print('yes' if ($expr) else 'no')
except Exception as e:
    print('no')" "$file" 2>/dev/null)
  if [ "$ok" != "yes" ]; then
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$name:assert" "FAIL" "-" "$desc" "1" "0" >> "$STEPS"
    echo "$name:assert FAIL ($desc)" | tee -a "$SUMMARY"
  else
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$name:assert" "PASS" "-" "$desc" "1" "0" >> "$STEPS"
  fi
}

finish() { # EXIT_CODE REASON
  local code=$1 reason=$2
  python3 - "$OUT" "$STEPS" "$code" "$reason" "$LABEL" "$(bounded_backend)" "$("$GODOT" --version 2>/dev/null | head -n 1)" "$(git -C "$REPO" rev-parse HEAD 2>/dev/null)" "$(uname -s) $(uname -r)" <<'PY'
import json, sys
out, steps_file, code, reason, label, backend, engine, commit, os_name = sys.argv[1:10]
steps = []
for line in open(steps_file):
    n, st, c, exp, req, secs = line.rstrip("\n").split("\t")
    steps.append({"name": n, "status": st, "exit_code": c, "expected": exp, "required": req == "1", "seconds": int(secs), "log": n.split(":")[0] + ".log"})
code = int(code)
doc = {"tool": "tests/visual/run_all.sh", "label": label, "commit": commit, "engine": engine, "os": os_name,
       "timeout_backend": backend, "aggregate_exit_code": code,
       "aggregate_status": {0: "PASS", 1: "FAIL", 3: "ABORTED"}.get(code, "FAIL"),
       "abort_reason": reason or None,
       "failed_required": [s["name"] for s in steps if s["required"] and s["status"] != "PASS"],
       "steps": steps}
json.dump(doc, open(f"{out}/results.json", "w"), indent=2)
PY
  echo "aggregate: exit $code${reason:+ ($reason)} -> $OUT/results.json" | tee -a "$SUMMARY"
  rm -f "$STEPS"
  exit "$code"
}

# ---- Preflight (dependencies). Missing dependencies abort before any Godot work.
pre_fail=""
command -v python3 >/dev/null 2>&1 || pre_fail="python3 not found"
[ -z "$pre_fail" ] && { python3 -c "import PIL, numpy" 2>/dev/null || pre_fail="python3 needs Pillow and numpy (pip install pillow numpy)"; }
[ -z "$pre_fail" ] && { "$GODOT" --version >/dev/null 2>&1 || pre_fail="Godot not runnable: $GODOT"; }
[ -z "$pre_fail" ] && [ "$NEED_XVFB" = 1 ] && { command -v xvfb-run >/dev/null 2>&1 || pre_fail="Linux without DISPLAY needs xvfb-run"; }
command -v git >/dev/null 2>&1 || pre_fail="${pre_fail:-git not found}"
if [ -n "$pre_fail" ]; then
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "preflight" "FAIL" "-" "dependencies" "1" "0" >> "$STEPS"
  echo "preflight FAIL: $pre_fail" | tee -a "$SUMMARY"
  finish 3 "preflight: $pre_fail"
fi
echo "engine: $("$GODOT" --version 2>/dev/null)  commit: $(git -C "$REPO" rev-parse HEAD)  label: $LABEL  timeout: $(bounded_backend)" | tee -a "$SUMMARY"

# ---- Import gate: everything below depends on a clean import.
step import 900 0 1 "$GODOT" --headless --path "$REPO" --import
if grep -E "^(SCRIPT ERROR|ERROR|USER ERROR)|Parse Error|Failed to load script|Failed loading resource|Error importing" "$OUT/import.log" > "$OUT/import_errors.txt" 2>/dev/null; then
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "import:errors_in_log" "FAIL" "-" "no ERROR lines" "1" "0" >> "$STEPS"
  echo "import:errors_in_log FAIL ($(wc -l < "$OUT/import_errors.txt" | tr -d ' ') lines, see import_errors.txt)" | tee -a "$SUMMARY"
  finish 3 "Godot import reported errors; dependent steps not run"
fi
rm -f "$OUT/import_errors.txt"
if ! tail -n 1 "$STEPS" | grep -q "	PASS	"; then finish 3 "Godot import failed or timed out; dependent steps not run"; fi

# Windowed step: prefixes xvfb-run on display-less Linux. (A shell function
# cannot be passed through run_bounded: timeout/gtimeout exec a binary.)
wstep() { # NAME TIMEOUT EXPECTED REQUIRED command...
  local name=$1 to=$2 expected=$3 required=$4; shift 4
  if [ "$NEED_XVFB" = 1 ]; then
    step "$name" "$to" "$expected" "$required" xvfb-run -a -s "-screen 0 1280x720x24" "$@"
  else
    step "$name" "$to" "$expected" "$required" "$@"
  fi
}

# ---- Q1 capture (33 poses, repeat=2 for determinism) + headless guard (expected exit 2).
step capture 1200 0 1 env GODOT="$GODOT" CAPTURE_TIMEOUT=1150 "$V/run_capture.sh" "$OUT/capture" "$LABEL" --repeat=2
assert_json capture "$OUT/capture/capture.json" "doc['status']=='RENDERED' and len(doc['images'])==33 and all(i['repeat_identical'] for i in doc['images'])" "33 rendered images, all repeat-identical"
step capture_headless_guard 120 2 1 env GODOT="$GODOT" CAPTURE_HEADLESS=1 CAPTURE_TIMEOUT=100 "$V/run_capture.sh" "$OUT/capture_headless" headless_guard
assert_json capture_headless_guard "$OUT/capture_headless/capture.json" "doc['status']=='NOT_RENDERED' and len(doc['images'])==0" "headless reports NOT_RENDERED with 0 images"

# ---- Q2 diagnostics. Exit 1 from compare.py means missing/invalid images.
step check_capture 300 0 1 python3 "$V/compare.py" check "$OUT/capture" --out "$OUT/check_capture"
step check_ref_integrated 300 0 1 python3 "$V/compare.py" check ref:m03_integrated --out "$OUT/check_ref_integrated"
step check_ref_i0 300 0 1 python3 "$V/compare.py" check ref:m03_i0 --out "$OUT/check_ref_i0"
step compare_ref_integrated 600 0 1 python3 "$V/compare.py" compare ref:m03_integrated "$OUT/capture" --out "$OUT/compare_ref_integrated"
if [ -n "${COMPARE_WITH:-}" ]; then
  step compare_previous 600 0 1 python3 "$V/compare.py" compare "$COMPARE_WITH" "$OUT/capture" --out "$OUT/compare_previous"
fi

# ---- Q3 performance (route and standing probe are separate, non-comparable modes).
if [ -n "${PACK:-}" ]; then PACK_ARG="--pack=$PACK"; else PACK_ARG="--duration=30"; fi
step perf_route 260 0 1 env GODOT="$GODOT" PERF_TIMEOUT=240 "$V/perf/run_perf.sh" "$OUT/perf/route.json" route "$LABEL" "$PACK_ARG"
step perf_standing 260 0 1 env GODOT="$GODOT" PERF_TIMEOUT=240 "$V/perf/run_perf.sh" "$OUT/perf/standing.json" standing "$LABEL" "$PACK_ARG"

# ---- Q3 UI: status-panel layout regression (windowed), mechanism probe, save isolation.
wstep status_panel_regression 400 0 1 "$GODOT" --path "$REPO" -s res://tests/visual/ui/status_panel_repro.gd -- --out="$OUT/status_panel/regression_default.json" --shots="$OUT/status_panel/shots_default"
wstep status_panel_regression_fixture 400 0 1 "$GODOT" --path "$REPO" -s res://tests/visual/ui/status_panel_repro.gd -- --out="$OUT/status_panel/regression_fixture.json" --world=res://tests/game/gameplay_fixture.tscn
step status_panel_mechanism 120 0 1 "$GODOT" --headless --path "$REPO" -s res://tests/visual/ui/status_panel_mechanism.gd -- --out="$OUT/status_panel/mechanism.json"
step save_isolation 240 0 1 "$GODOT" --headless --path "$REPO" -s res://tests/visual/ui/save_isolation.gd -- --out="$OUT/save_isolation.json"

failed=$(awk -F'\t' '$5==1 && $2!="PASS"' "$STEPS" | wc -l | tr -d ' ')
if [ "$failed" -gt 0 ]; then finish 1 "$failed required step(s) failed"; else finish 0 ""; fi
