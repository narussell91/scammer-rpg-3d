#!/bin/bash
# M03 graphical playtest: real X11 key events (xdotool) into the running game
# on the gameplay fixture, with screenshots at each favor-loop step and a
# save -> quit -> relaunch -> autoload check. Linux + Xvfb + xdotool + ImageMagick.
#   GODOT=/path/to/godot tests/game/m03/playtest_m03.sh
# Key timings assume walk speed 3.0 m/s and the fixture layout. The game log
# (quest transitions) and the save file are the hard evidence. The screenshots
# are visual records.
set -u
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
GODOT=${GODOT:-godot}
OUT=$REPO/docs/game/m03/evidence/playtest
SAVE=user://m03_playtest/save.json
mkdir -p "$OUT"; rm -f "$OUT"/*.png "$OUT"/*.log
UD="$HOME/.local/share/godot/app_userdata/scammer-rpg-3d"
rm -rf "$UD/m03_playtest"
export DISPLAY=:98
Xvfb :98 -screen 0 1280x720x24 >/dev/null 2>&1 & XPID=$!
sleep 2

launch() { # $1 = log name, $2.. extra user args
  local log=$1; shift
  (cd "$REPO" && "$GODOT" --path . --resolution 1280x720 --position 0,0 -- --world=res://tests/game/gameplay_fixture.tscn --save-path=$SAVE "$@" > "$OUT/$log" 2>&1) &
  GPID=$!
  sleep 12
  WID=$(xdotool search --name "scammer" | head -1)
  xdotool windowfocus "$WID" 2>/dev/null; xdotool mousemove 640 360
}
shot() { import -window root "$OUT/$1.png"; echo "shot $1"; }
hold() { xdotool keydown "$1"; sleep "$2"; xdotool keyup "$1"; sleep 0.4; }
key() { xdotool key "$1"; sleep "${2:-0.8}"; }

# ---- run 1: new game, full favor loop
launch game_run1.log --new-game
shot 01_spawn_status_panel
hold w 3.25            # north along the sidewalk to Luke (z≈-3.6)
hold a 0.22            # turn/step west to face Luke
shot 02_at_luke_prompt
key f; shot 03_dialogue_offer
key 1; shot 04_accepted_feedback
key 1                  # close
hold w 2.95            # north to z≈-12.3
hold d 4.15            # cross the street east to the pickup post
shot 05_at_pickup_prompt
key f; shot 06_objective_complete
hold a 4.05            # back west across the street
hold s 2.95            # south to Luke
hold a 0.18
shot 07_back_at_luke
key f; shot 08_dialogue_return
key 1; shot 09_rewarded_feedback
key 1
shot 10_status_after_reward
key Tab; shot 11_status_collapsed
key Tab
key F5; shot 12_saved
key f; shot 13_luke_after_no_reward
key Return
kill $GPID; sleep 2

# ---- run 2: relaunch, autoload the save
launch game_run2.log
shot 14_relaunch_autoloaded_status
hold w 3.25; hold a 0.22
key f; shot 15_luke_after_reload
key Return
kill -0 $GPID && echo "game still running"
kill $GPID; sleep 1; kill $XPID
cp "$UD/m03_playtest/save.json" "$OUT/save_after_playtest.json" 2>/dev/null || echo "no save file found"
echo "--- quest transitions (run 1)"; grep -E "\[Gameplay\]" "$OUT/game_run1.log"
echo "--- run 2"; grep -E "\[Gameplay\]" "$OUT/game_run2.log"
