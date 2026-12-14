#!/usr/bin/env bash
# Bounded wrapper around tests/visual/capture.gd.
#   GODOT=/path/to/godot tests/visual/run_capture.sh OUT_DIR [LABEL] [extra capture.gd args...]
# Linux without $DISPLAY: runs under xvfb-run. macOS: runs the app binary directly
#   (GODOT=/Applications/Godot.app/Contents/MacOS/Godot).
# CAPTURE_TIMEOUT (seconds, default 900) bounds the whole run. Exit codes:
#   0 rendered, 1 errors, 2 not rendered (headless), 124 timed out.
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
GODOT=${GODOT:-godot}
OUT=${1:?usage: run_capture.sh OUT_DIR [LABEL] [args...]}
LABEL=${2:-capture}
shift $(( $# >= 2 ? 2 : 1 ))
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
COMMIT=$(git -C "$REPO" rev-parse HEAD 2>/dev/null || echo unknown)
git -C "$REPO" diff --quiet HEAD -- world assets game player systems 2>/dev/null || COMMIT="$COMMIT+dirty"
TO=${CAPTURE_TIMEOUT:-900}
CMD=("$GODOT" --path "$REPO" --fixed-fps 60 -s res://tests/visual/capture.gd -- --out="$OUT" --label="$LABEL" --commit="$COMMIT" "$@")
if [ "$(uname)" = "Linux" ] && [ -z "${DISPLAY:-}" ] && [ -z "${CAPTURE_HEADLESS:-}" ]; then
  CMD=(xvfb-run -a -s "-screen 0 1280x720x24" "${CMD[@]}")
fi
if [ -n "${CAPTURE_HEADLESS:-}" ]; then CMD=("$GODOT" --headless "${CMD[@]:1}"); fi
echo "[run_capture] $(date -u +%FT%TZ) timeout=${TO}s out=$OUT"
timeout --kill-after=10 "$TO" "${CMD[@]}" > "$OUT/capture.log" 2>&1
code=$?
echo "[run_capture] exit $code"; grep -E "^\[capture\] (RENDERED|NOT_RENDERED|ERROR)" "$OUT/capture.log" || tail -5 "$OUT/capture.log"
exit $code
