#!/usr/bin/env bash
# All LES pipeline checks. Run from the repository root:
#   GODOT=/path/to/godot tests/les_pipeline/run_all.sh [output_dir]
# Writes only to output_dir (default: a new temporary directory).
set -uo pipefail
GODOT="${GODOT:-godot}"
PYTHON="${PYTHON:-python3}"
OUT="${1:-$(mktemp -d)}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
FIX=res://tests/les_pipeline/fixtures
fail=0

step() { # name, command...
  local name="$1"; shift
  if "$@" > "$OUT/$name.log" 2>&1; then echo "PASS $name"; else echo "FAIL $name (see $OUT/$name.log)"; fail=1; fi
  if grep -qE "SCRIPT ERROR|Parse Error" "$OUT/$name.log"; then echo "FAIL $name: script errors"; fail=1; fi
}

echo "engine: $("$GODOT" --version)"
step import "$GODOT" --headless --path . --import
step contract "$PYTHON" -m unittest discover -s tests/les_pipeline -p 'test_*.py'
step engine "$GODOT" --headless --path . --fixed-fps 60 -s res://tests/les_pipeline/run_tests.gd -- --report="$OUT/engine.json"
step validate "$GODOT" --headless --path . -s res://systems/les_pipeline/validate_block.gd -- \
  --manifest=$FIX/synthetic_block_01.json --json="$OUT/validate.json"
step walk "$GODOT" --headless --path . --fixed-fps 60 -s res://tests/les_pipeline/walk_in_game.gd -- \
  --world=res://tests/les_pipeline/scene/les_test_block.tscn --new-game --save-path=user://les_walk.json

# Rendering needs a display: xvfb on Linux servers, the desktop elsewhere.
RUN=("$GODOT")
if command -v xvfb-run >/dev/null; then RUN=(xvfb-run -a -s "-screen 0 1280x720x24" "$GODOT")
elif [ "$(uname)" = Linux ] && [ -z "${DISPLAY:-}" ]; then echo "NOT_RUN capture, compare, benchmark: no display"; exit $fail; fi
step capture "${RUN[@]}" --path . --rendering-method gl_compatibility --audio-driver Dummy -s res://tests/les_pipeline/capture.gd -- --out="$OUT/capture"
if [ "$(uname)" = Linux ]; then step compare "$PYTHON" tests/les_pipeline/compare_captures.py "$OUT/capture"
else echo "NOT_RUN compare: the baseline was rendered on Linux; look at $OUT/capture instead"; fi
step benchmark "${RUN[@]}" --path . --rendering-method gl_compatibility --audio-driver Dummy -s res://tests/les_pipeline/benchmark.gd -- --out="$OUT/benchmark.json"
echo "output: $OUT"
exit $fail
