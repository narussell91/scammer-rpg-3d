#!/usr/bin/env bash
# Bounded wrapper around tests/visual/capture.gd (macOS bash 3.2 and Linux).
#   GODOT=/path/to/godot tests/visual/run_capture.sh OUT_DIR [LABEL] [extra capture.gd args...]
# Linux without $DISPLAY: runs under xvfb-run. macOS: runs Godot directly
#   (GODOT=/Applications/Godot.app/Contents/MacOS/Godot).
# CAPTURE_TIMEOUT (seconds, default 900) bounds the run; see tests/visual/lib/bounded.sh.
# CAPTURE_HEADLESS=1 forces --headless (the guard path).
# Exit codes: 0 rendered, 1 errors, 2 not rendered (headless), 124 timed out.
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
# shellcheck source=lib/bounded.sh
. "$REPO/tests/visual/lib/bounded.sh"
GODOT=${GODOT:-godot}
OUT=${1:?usage: run_capture.sh OUT_DIR [LABEL] [args...]}
LABEL=${2:-capture}
if [ $# -ge 2 ]; then shift 2; else shift 1; fi
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
COMMIT=$(git -C "$REPO" rev-parse HEAD 2>/dev/null || echo unknown)
git -C "$REPO" diff --quiet HEAD -- world assets game player systems 2>/dev/null || COMMIT="$COMMIT+dirty"
TO=${CAPTURE_TIMEOUT:-900}
set -- "$GODOT" --path "$REPO" --fixed-fps 60 -s res://tests/visual/capture.gd -- --out="$OUT" --label="$LABEL" --commit="$COMMIT" "$@"
if [ -n "${CAPTURE_HEADLESS:-}" ]; then
  shift 1; set -- "$GODOT" --headless "$@"
elif [ "$(uname)" = "Linux" ] && [ -z "${DISPLAY:-}" ]; then
  command -v xvfb-run >/dev/null 2>&1 || { echo "[run_capture] Linux without DISPLAY needs xvfb-run" >&2; exit 1; }
  set -- xvfb-run -a -s "-screen 0 1280x720x24" "$@"
fi
echo "[run_capture] $(date -u +%Y-%m-%dT%H:%M:%SZ) timeout=${TO}s backend=$(bounded_backend) out=$OUT"
code=0
run_bounded "$TO" "$@" > "$OUT/capture.log" 2>&1 || code=$?
echo "[run_capture] exit $code"
grep -E "^\[capture\] (RENDERED|NOT_RENDERED|ERROR)" "$OUT/capture.log" || tail -n 5 "$OUT/capture.log"
exit $code
