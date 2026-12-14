#!/usr/bin/env bash
# M03-C gameplay validation. Run from the repository root:
#   GODOT=/path/to/godot tests/game/m03/run_m03.sh
# Writes evidence to docs/game/m03/evidence/. Exit code != 0 on any FAIL.
# M01 suites are run unchanged (tests/game/run_tests.gd) as the regression gate.
set -uo pipefail
GODOT="${GODOT:-godot}"
BASE=4c32a71fea138e40d216142317a1b7eab52aa472
EV=docs/game/m03/evidence
mkdir -p "$EV/m01_regression"
fail=0
summary="$EV/m03_checks.txt"
: > "$summary"
log() { echo "$*" | tee -a "$summary"; }

log "engine: $("$GODOT" --version)"
log "head: $(git rev-parse HEAD)  base: $BASE"

# M03-01 import / parse, including a main run on the gameplay fixture and on the M01 fixture.
"$GODOT" --headless --path . --import > "$EV/import.log" 2>&1
"$GODOT" --headless --path . --quit-after 120 > "$EV/main_m01_fixture.log" 2>&1
"$GODOT" --headless --path . --quit-after 120 -- --world=res://tests/game/gameplay_fixture.tscn --new-game --save-path=user://m03_test_saves/smoke.json > "$EV/main_gameplay_fixture.log" 2>&1
if grep -qE "SCRIPT ERROR|Parse Error|Failed to load script" "$EV/import.log" "$EV/main_m01_fixture.log" "$EV/main_gameplay_fixture.log"; then
  log "M03-01 FAIL: script errors (see import.log / main_*.log)"; fail=1
else
  log "M03-01 PASS: import + main runs (M01 fixture, gameplay fixture) have no script/parse errors"
fi
grep -q "\[Gameplay\] inactive: world has no entrance for sunday_to_sunday" "$EV/main_m01_fixture.log" \
  && log "M03-02 PASS: gameplay layer stays inert on the M01 fixture" || { log "M03-02 FAIL"; fail=1; }
grep -q "\[Gameplay\] active: 6 NPCs" "$EV/main_gameplay_fixture.log" \
  && log "M03-03 PASS: --world= fixture launch activates the favor loop" || { log "M03-03 FAIL"; fail=1; }

# M03 runtime suites.
"$GODOT" --headless --path . --fixed-fps 60 -s res://tests/game/m03/run_m03_tests.gd -- --report=$EV/m03_headless.json > "$EV/m03_headless.log" 2>&1 || fail=1
log "M03 headless: $(tail -n 5 "$EV/m03_headless.log" | grep 'm03\] done' || echo 'NO RESULT')"
if command -v xvfb-run >/dev/null; then
  xvfb-run -a -s "-screen 0 1280x720x24" "$GODOT" --path . --fixed-fps 60 -s res://tests/game/m03/run_m03_tests.gd -- --report=$EV/m03_xvfb.json > "$EV/m03_xvfb.log" 2>&1 || fail=1
  log "M03 xvfb: $(tail -n 5 "$EV/m03_xvfb.log" | grep 'm03\] done' || echo 'NO RESULT')"
else
  log "Xvfb unavailable: m03_xvfb NOT_RUN (I05 window-resize checks need a display)"
fi

# M01 regression: the unchanged M01 runtime suite and --world= override.
M1=$EV/m01_regression
"$GODOT" --headless --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=$M1/runtime_headless.json > "$M1/runtime_headless.log" 2>&1 || fail=1
log "M01 regression headless: $(grep '\[tests\] done' "$M1/runtime_headless.log" || echo 'NO RESULT')"
if command -v xvfb-run >/dev/null; then
  xvfb-run -a -s "-screen 0 1280x720x24" "$GODOT" --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=$M1/runtime_xvfb.json > "$M1/runtime_xvfb.log" 2>&1 || fail=1
  log "M01 regression xvfb: $(grep '\[tests\] done' "$M1/runtime_xvfb.log" || echo 'NO RESULT')"
fi
"$GODOT" --headless --path . --quit-after 60 -- --world=res://tests/game/alt_world_fixture.tscn > "$M1/cli_world_override.log" 2>&1
grep -q "alt_world_fixture.tscn' loaded; player spawned at (20.0, 1.0, -20.0)" "$M1/cli_world_override.log" \
  && log "M01 G17-cli PASS: --world= override unchanged" || { log "M01 G17-cli FAIL"; fail=1; }
git diff --quiet "$BASE" -- tests/game/run_tests.gd tests/game/test_environment.tscn tests/game/test_environment.gd \
  && log "M01 test script and fixture unchanged since base" || { log "FAIL: M01 tests or fixture modified"; fail=1; }

# Ownership: every changed path must be inside the M03 Claude allow-list
# (docs/m03/* are the owner-authored task documents on this branch).
allowed='^(game/|player/|systems/|tests/game/|docs/game/m03/|docs/m03/)'
changed=$( { git diff --name-only "$BASE"; git ls-files --others --exclude-standard; } | sort -u)
bad=$(echo "$changed" | grep -vE "$allowed" | grep -v '^$' || true)
if [ -n "$bad" ]; then log "OWNERSHIP FAIL:"; log "$bad"; fail=1
else log "OWNERSHIP PASS: $(echo "$changed" | grep -c .) changed paths, all within game/ player/ systems/ tests/game/ docs/game/m03/"; fi
for p in world/ tools/ assets/ project.godot export_presets.cfg; do
  git diff --quiet "$BASE" -- "$p" 2>/dev/null || { log "FORBIDDEN PATH MODIFIED: $p"; fail=1; }
done

# Scope scan: no combat, no network/remote services, no generated runtime dialogue.
hits=$(grep -rnE "\b(HTTPRequest|HTTPClient|WebSocket|StreamPeerTCP|attack|damage|hitpoints|OS\.shell_open)\b" game player systems --include=*.gd || true)
if [ -n "$hits" ]; then log "SCOPE REVIEW:"; log "$hits"; else log "SCOPE PASS: no combat, network or remote-service code in game/ player/ systems/"; fi

exit $fail
