#!/usr/bin/env bash
# M01 game-foundation validation. Run from the repository root:
#   GODOT=/path/to/godot tests/game/run_all.sh [base_ref]
# Writes logs/JSON to tests/game/evidence/. Exit code != 0 on any FAIL.
set -uo pipefail
GODOT="${GODOT:-godot}"
BASE="${1:-1404a6a58c947b5b00986d4996e3475de024a2d5}"
EV=tests/game/evidence
mkdir -p "$EV"
fail=0
summary="$EV/repo_checks.txt"
: > "$summary"
log() { echo "$*" | tee -a "$summary"; }

log "engine: $("$GODOT" --version)"

# G01: import + parse. Any script/parse error in import or a full main-scene run fails.
"$GODOT" --headless --path . --import > "$EV/import.log" 2>&1
"$GODOT" --headless --path . --quit-after 120 > "$EV/main_run.log" 2>&1
if grep -qE "SCRIPT ERROR|Parse Error|Failed to load script" "$EV/import.log" "$EV/main_run.log"; then
  log "G01 FAIL: script errors found (see import.log / main_run.log)"; fail=1
else
  log "G01 PASS: import and 120-frame main run have no script/parse errors"
fi

# G17 (CLI path): substitute the world without editing any scene.
"$GODOT" --headless --path . --quit-after 60 -- --world=res://tests/game/alt_world_fixture.tscn > "$EV/cli_world_override.log" 2>&1
if grep -q "alt_world_fixture.tscn' loaded; player spawned at (20.0, 1.0, -20.0)" "$EV/cli_world_override.log"; then
  log "G17-cli PASS: --world= override spawned player at alt PlayerSpawn"
else
  log "G17-cli FAIL: see cli_world_override.log"; fail=1
fi

# Runtime suites.
"$GODOT" --headless --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=$EV/runtime_headless.json > "$EV/runtime_headless.log" 2>&1 || fail=1
if command -v xvfb-run >/dev/null; then
  xvfb-run -a -s "-screen 0 1280x720x24" "$GODOT" --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=$EV/runtime_xvfb.json > "$EV/runtime_xvfb.log" 2>&1 || fail=1
else
  log "Xvfb unavailable: runtime_xvfb NOT_RUN (G14 needs a display)"
fi

# G18: changed paths must be inside this branch's ownership.
allowed='^(game/|player/|systems/interaction/|tests/game/|project\.godot$)'
changed=$( { git diff --name-only "$BASE"; git ls-files --others --exclude-standard; } | sort -u)
bad=$(echo "$changed" | grep -vE "$allowed" | grep -v '^$' || true)
if [ -n "$bad" ]; then log "G18 FAIL: outside ownership:"; log "$bad"; fail=1
else log "G18 PASS: $(echo "$changed" | grep -c .) changed paths, all within allowed paths"; fi

# G20: no deferred systems. Keyword scan of game code (not docs/tests).
hits=$(grep -rniE "\b(combat|attack|damage|health|quest|reputation|inventory|wardrobe|outfit|save_game|jump)\b" game player systems --include=*.gd || true)
if [ -n "$hits" ]; then log "G20 REVIEW: keyword hits:"; log "$hits"; else log "G20 PASS (static scan): no deferred-system keywords in game/player/systems scripts"; fi

exit $fail
