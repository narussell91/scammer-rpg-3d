#!/usr/bin/env bash
# Bounded wrapper for tests/visual/perf/perf_route.gd (macOS bash 3.2 and Linux).
#   GODOT=... tests/visual/perf/run_perf.sh OUT_JSON [route|standing] [LABEL] [--pack=path/to/index.pck] [--duration=30]
# Adds console error/warning counts from the Godot log and, when --pack is
# given, the pack file size. Linux without $DISPLAY runs under xvfb-run.
# PERF_TIMEOUT (default 180 s) bounds the run. Exit: 0 measured, 2 not run, 124 timeout.
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
# shellcheck source=../lib/bounded.sh
. "$REPO/tests/visual/lib/bounded.sh"
GODOT=${GODOT:-godot}
OUT=${1:?usage: run_perf.sh OUT_JSON [mode] [label] [--pack=..] [--duration=..]}
MODE=${2:-route}; LABEL=${3:-perf}
if [ $# -ge 3 ]; then shift 3; else shift $#; fi
PACK=""; EXTRA=""
for a in "$@"; do case "$a" in --pack=*) PACK=${a#--pack=};; *) EXTRA="$EXTRA $a";; esac; done
mkdir -p "$(dirname "$OUT")"; OUT=$(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT")
LOG=${OUT%.json}.log
rm -f "$OUT"
COMMIT=$(git -C "$REPO" rev-parse HEAD 2>/dev/null || echo unknown)
git -C "$REPO" diff --quiet HEAD -- world assets game player systems 2>/dev/null || COMMIT="$COMMIT+dirty"
# EXTRA holds only --key=value tokens without spaces; word splitting is intended.
# shellcheck disable=SC2086
set -- "$GODOT" --path "$REPO" -s res://tests/visual/perf/perf_route.gd -- --out="$OUT" --mode="$MODE" --label="$LABEL" --commit="$COMMIT" $EXTRA
if [ "$(uname)" = "Linux" ] && [ -z "${DISPLAY:-}" ]; then
  command -v xvfb-run >/dev/null 2>&1 || { echo "[run_perf] Linux without DISPLAY needs xvfb-run" >&2; exit 1; }
  set -- xvfb-run -a -s "-screen 0 1280x720x24" "$@"
fi
code=0
run_bounded "${PERF_TIMEOUT:-180}" "$@" > "$LOG" 2>&1 || code=$?
python3 - "$OUT" "$LOG" "$PACK" "$code" <<'PY'
import json, os, re, sys
out, log, pack, code = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
doc = json.load(open(out)) if os.path.exists(out) else {"status": "NOT_RUN", "reason": f"runner exited {code} without a result"}
text = open(log, errors="replace").read() if os.path.exists(log) else ""
errs = [l for l in text.splitlines() if re.match(r"^(ERROR|SCRIPT ERROR|USER ERROR)", l)]
warns = [l for l in text.splitlines() if re.match(r"^(WARNING|USER WARNING)", l)]
# Audio/driver noise on display-less CI machines is environmental, not project errors.
env_noise = [l for l in errs if "audio_driver" in l or 'Condition "status < 0"' in l]
doc["console"] = {"errors": len(errs), "warnings": len(warns), "environment_noise_errors": len(env_noise),
                  "project_error_lines": [l for l in errs if l not in env_noise][:20], "log": os.path.basename(log)}
doc["exit_code"] = code
if code == 124: doc["status"] = "TIMEOUT"
doc["pack"] = ({"path": pack, "bytes": os.path.getsize(pack)} if pack and os.path.exists(pack)
               else {"status": "NOT_RUN", "reason": "no exported pack supplied (--pack=); this branch owns no export presets"})
json.dump(doc, open(out, "w"), indent=2)
print(f"[run_perf] {doc.get('status')} mode={doc.get('mode')} median={doc.get('frame_ms_median')}ms p95={doc.get('frame_ms_p95')}ms draws={doc.get('draw_calls_median')} console_errors={doc['console']['errors']}")
PY
exit $code
