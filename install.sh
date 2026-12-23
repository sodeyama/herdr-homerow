#!/bin/sh
# Install homerow:  sh install.sh
# Remove homerow:   sh install.sh --uninstall
set -eu

repo=sodeyama/herdr-homerow
id=sodeyama.homerow

fail() {
    echo "homerow: $1" >&2
    exit 1
}

command -v herdr >/dev/null || fail "herdr was not found. Install it from https://herdr.dev first."
command -v python3 >/dev/null || fail "python3 was not found."

homerow() {
    root=$(herdr plugin list --plugin "$id" --json | python3 -c '
import json, sys
print("".join(p["plugin_root"] for p in json.load(sys.stdin)["result"]["plugins"]))')
    [ -n "$root" ] || fail "the plugin is not installed."
    python3 "$root/homerow.py" "$1"
}

case ${1-} in
"")
    herdr plugin install "$repo" --yes
    homerow setup
    ;;
--uninstall)
    homerow uninstall
    herdr plugin uninstall "$id"
    ;;
*)
    fail "unknown option: $1"
    ;;
esac
