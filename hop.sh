#!/bin/sh
# hop.sh agent|tab POSITION: focus what the label on screen points at.
# Runs on every jump, so it only reads the map that homerow.py keeps up to date.
map="$HERDR_PLUGIN_STATE_DIR/$(printf %s "$HERDR_SOCKET_PATH" | tr -c 'A-Za-z0-9' _).jumps"
kind=$1
[ "$1" = tab ] && kind="tab-$HERDR_WORKSPACE_ID"

while read -r entry position target; do
    if [ "$entry" = "$kind" ] && [ "$position" = "$2" ]; then
        exec "$HERDR_BIN_PATH" "$1" focus "$target" >/dev/null
    fi
done 2>/dev/null <"$map"
