#!/bin/bash
# Launch the frozen macOS/Linux app and fail unless its main window appears.
#
# A running process isn't enough: a "still running after 5s" check passes an
# app that's running with no window. This waits for the app's own
# "main window on screen" line in app.log, which Qt only reaches once the
# window system has actually put the window on screen.
#
# Usage: tools/launch_check.sh <app executable> [timeout seconds]
set -u
bin="$1"
timeout="${2:-30}"

case "$(uname -s)" in
    Darwin) log="$HOME/Library/Logs/xkoranate/logs/app.log" ;;
    *)      log="${XDG_STATE_HOME:-$HOME/.local/state}/xkoranate/logs/app.log" ;;
esac
before=$( [ -f "$log" ] && wc -l < "$log" || echo 0 )
newLines() { [ -f "$log" ] && tail -n +"$((before + 1))" "$log"; }
fail() {
    echo "::error::$1"
    echo "--- app.log (this launch) ---"
    newLines
    kill "$pid" 2>/dev/null
    exit 1
}

"$bin" &
pid=$!
start=$SECONDS
while :; do
    kill -0 "$pid" 2>/dev/null || fail "xkoranate exited before its window appeared"
    line="$(newLines | grep "startup: main window on screen")" && break
    [ $((SECONDS - start)) -ge "$timeout" ] && fail "no xkoranate window after ${timeout}s - running with no window"
    sleep 1
done
elapsed=$((SECONDS - start))
case "$line" in *onScreen=False*) fail "main window opened off-screen: $line" ;; esac

sleep 2
kill -0 "$pid" 2>/dev/null || fail "xkoranate exited right after its window appeared"

echo "--- app.log (this launch) ---"
newLines
pkill -P "$pid" 2>/dev/null  # the launcher wrapper's child, xkoranate-bin
kill "$pid"
wait "$pid" 2>/dev/null || true
echo "xkoranate's window appeared after ~${elapsed}s and stayed up"
