# shellcheck shell=bash
# Portable bounded execution for M04-QA wrappers (macOS bash 3.2 and Linux bash 4/5).
#
#   source tests/visual/lib/bounded.sh
#   run_bounded SECONDS command [args...]   # exit status of command, or 124 on timeout
#   bounded_backend                         # prints which mechanism is used
#
# Order of preference:
#   1. `timeout` (GNU coreutils on Linux; also BSD/macOS timeout where present)
#   2. `gtimeout` (Homebrew coreutils on macOS: `brew install coreutils`)
#   3. pure-bash fallback: background process + watchdog that sends TERM,
#      then KILL after a 10 s grace period, to the process and its direct
#      children (pkill -P), and returns 124.
# Set BOUNDED_FORCE_FALLBACK=1 to test the fallback on a machine with timeout.

BOUNDED_GRACE_S=${BOUNDED_GRACE_S:-10}

bounded_backend() {
  if [ -z "${BOUNDED_FORCE_FALLBACK:-}" ]; then
    if command -v timeout >/dev/null 2>&1; then echo "timeout"; return; fi
    if command -v gtimeout >/dev/null 2>&1; then echo "gtimeout"; return; fi
  fi
  echo "bash-watchdog"
}

_bounded_kill_tree() { # pid signal
  local pid=$1 sig=$2 child
  for child in $(pgrep -P "$pid" 2>/dev/null); do
    _bounded_kill_tree "$child" "$sig"
  done
  kill "-$sig" "$pid" 2>/dev/null || true
}

run_bounded() {
  local secs=$1; shift
  local backend code=0
  backend=$(bounded_backend)
  if [ "$backend" != "bash-watchdog" ]; then
    "$backend" -k "$BOUNDED_GRACE_S" "$secs" "$@" || code=$?
    # timeout returns 124 on TERM; 137 (128+KILL) when the grace period
    # expired and the command had to be KILLed. Report both as a timeout.
    [ "$code" -eq 137 ] && code=124
    return "$code"
  fi
  local flag
  flag=$(mktemp "${TMPDIR:-/tmp}/bounded.XXXXXX") || return 125
  rm -f "$flag"
  "$@" &
  local pid=$!
  (
    sleep "$secs"
    if kill -0 "$pid" 2>/dev/null; then
      : > "$flag"
      _bounded_kill_tree "$pid" TERM
      sleep "$BOUNDED_GRACE_S"
      _bounded_kill_tree "$pid" KILL
    fi
  ) &
  local wd=$!
  wait "$pid" 2>/dev/null || code=$?
  # Stop the watchdog (and its sleep) if the command finished in time.
  _bounded_kill_tree "$wd" TERM
  wait "$wd" 2>/dev/null || true
  if [ -e "$flag" ]; then rm -f "$flag"; return 124; fi
  return "$code"
}
