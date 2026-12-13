#!/bin/bash
# OS-level playtest: real X11 input events into the running game.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
OUT=$REPO/tests/game/evidence/playtest
mkdir -p $OUT; rm -f $OUT/*.png
export DISPLAY=:99
Xvfb :99 -screen 0 1280x720x24 >/dev/null 2>&1 & XPID=$!
sleep 2
cd $REPO && godot --path . --resolution 1280x720 --position 0,0 > $OUT/game.log 2>&1 & GPID=$!
sleep 10
WID=$(xdotool search --name "scammer" | head -1)
echo "window=$WID"
xdotool windowfocus $WID 2>/dev/null; xdotool mousemove 640 360
shot(){ import -window root $OUT/$1.png; echo "shot $1"; }
hold(){ xdotool keydown $1; sleep $2; xdotool keyup $1; }
shot 01_spawn
hold w 3.0; sleep 0.5; shot 02_walked_north
hold d 1.0; sleep 0.8; shot 03_at_lukes_door_prompt
xdotool key f; sleep 0.5; shot 04_after_F_entry_requested
xdotool key f; sleep 0.3
hold a 1.2; hold e 1.5; sleep 0.3; shot 05_keyboard_orbit_E
xdotool mousedown 3; sleep 0.2
for i in $(seq 1 12); do xdotool mousemove_relative -- 40 0; sleep 0.05; done
sleep 0.3; shot 06_rmb_drag_captured
xdotool key Escape; sleep 0.4; xdotool mouseup 3; sleep 0.3; shot 07_after_escape
for i in $(seq 1 8); do xdotool click 5; sleep 0.05; done; sleep 1.5; shot 08_zoomed_out
for i in $(seq 1 12); do xdotool click 4; sleep 0.05; done; sleep 1.5; shot 09_zoomed_in
for i in $(seq 1 5); do xdotool click 5; sleep 0.05; done
hold s 1.5; xdotool keydown shift; hold w 1.5; xdotool keyup shift; sleep 0.5; shot 10_after_run
kill -0 $GPID && echo "game still running"
kill $GPID; sleep 1; kill $XPID
