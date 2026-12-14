#!/usr/bin/env bash
# M04-QA: run the whole visual/performance/UI diagnostic toolkit once.
#   GODOT=/path/to/godot tests/visual/run_all.sh OUT_DIR [LABEL]
# macOS:  GODOT=/Applications/Godot.app/Contents/MacOS/Godot tests/visual/run_all.sh ~/m04_qa mac_m5
# Linux:  GODOT=godot tests/visual/run_all.sh /tmp/m04_qa linux   (uses xvfb-run when $DISPLAY is unset)
# Every step is bounded by `timeout`; a step that fails or times out is
# recorded, never reported as passed. Python 3 + Pillow + numpy are needed
# for compare.py. Requires being run from a git checkout of the repository.
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
GODOT=${GODOT:-godot}
OUT=${1:?usage: run_all.sh OUT_DIR [LABEL]}; LABEL=${2:-run}
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
V="$REPO/tests/visual"
WRAP=()
if [ "$(uname)" = "Linux" ] && [ -z "${DISPLAY:-}" ]; then WRAP=(xvfb-run -a -s "-screen 0 1280x720x24"); fi
SUMMARY="$OUT/summary.txt"; : > "$SUMMARY"
step() { # name, timeout, command...
  local name=$1 to=$2; shift 2
  local t0=$(date +%s)
  timeout --kill-after=10 "$to" "$@" > "$OUT/$name.log" 2>&1; local code=$?
  local status=PASS; [ $code -ne 0 ] && status="EXIT_$code"; [ $code -eq 124 ] && status=TIMEOUT
  echo "$name $status ($(( $(date +%s) - t0 ))s)" | tee -a "$SUMMARY"
}
echo "engine: $("$GODOT" --version 2>/dev/null)  commit: $(git -C "$REPO" rev-parse HEAD)  label: $LABEL" | tee -a "$SUMMARY"
timeout 600 "$GODOT" --headless --path "$REPO" --import > "$OUT/import.log" 2>&1

# Q1 capture (33 poses, repeat=2 for determinism) + headless guard.
step capture 1200 env GODOT="$GODOT" CAPTURE_TIMEOUT=1150 "$V/run_capture.sh" "$OUT/capture" "$LABEL" --repeat=2
step capture_headless_guard 120 env GODOT="$GODOT" CAPTURE_HEADLESS=1 CAPTURE_TIMEOUT=100 "$V/run_capture.sh" "$OUT/capture_headless" headless_guard
# (exit 2 = NOT_RENDERED is the expected, correct outcome for the guard.)

# Q2 diagnostics: check the new set and the M03 references; compare matched poses.
step check_capture 300 python3 "$V/compare.py" check "$OUT/capture" --out "$OUT/check_capture"
step check_ref_integrated 300 python3 "$V/compare.py" check ref:m03_integrated --out "$OUT/check_ref_integrated"
step check_ref_i0 300 python3 "$V/compare.py" check ref:m03_i0 --out "$OUT/check_ref_i0"
step compare_ref_integrated 600 python3 "$V/compare.py" compare ref:m03_integrated "$OUT/capture" --out "$OUT/compare_ref_integrated"
if [ -n "${COMPARE_WITH:-}" ]; then
  step compare_previous 600 python3 "$V/compare.py" compare "$COMPARE_WITH" "$OUT/capture" --out "$OUT/compare_previous"
fi

# Q3 performance (route and standing probe are separate, non-comparable modes).
step perf_route 240 env GODOT="$GODOT" PERF_TIMEOUT=220 "$V/perf/run_perf.sh" "$OUT/perf/route.json" route "$LABEL" ${PACK:+--pack=$PACK}
step perf_standing 240 env GODOT="$GODOT" PERF_TIMEOUT=220 "$V/perf/run_perf.sh" "$OUT/perf/standing.json" standing "$LABEL" ${PACK:+--pack=$PACK}

# Q3 UI: status-panel anomaly reproduction (windowed), mechanism probe, save isolation.
step status_panel_repro 400 "${WRAP[@]}" "$GODOT" --path "$REPO" -s res://tests/visual/ui/status_panel_repro.gd -- --out="$OUT/status_panel/repro_default.json" --shots="$OUT/status_panel/shots"
step status_panel_mechanism 120 "$GODOT" --headless --path "$REPO" -s res://tests/visual/ui/status_panel_mechanism.gd -- --out="$OUT/status_panel/mechanism.json"
step save_isolation 240 "$GODOT" --headless --path "$REPO" -s res://tests/visual/ui/save_isolation.gd -- --out="$OUT/save_isolation.json"
echo "done: $OUT" | tee -a "$SUMMARY"
# Note: status_panel_repro exits 0 even when it reproduces the anomaly; read
# anomalous_steps in repro_default.json. capture_headless_guard is expected EXIT_2.
