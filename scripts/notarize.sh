#!/bin/sh
# Has Apple notarize a file and waits for the answer.
#
#   scripts/notarize.sh FILE.dmg     submit it, then staple the ticket to it
#   scripts/notarize.sh Some.app     zip it, submit the zip, staple the app
#
# Credentials come from the environment, see `plan` in scripts/dmg_brain.py.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FILE="${1:?usage: scripts/notarize.sh FILE.dmg|Some.app}"
FILE="${FILE%/}"
SEND="$FILE"
case "$FILE" in
  *.app)
    WORK="$(mktemp -d)"
    trap 'rm -rf "$WORK"' EXIT
    SEND="$WORK/notarize.zip"
    ditto -c -k --keepParent "$FILE" "$SEND" ;;
esac
ARGS="$(python3 "$ROOT/scripts/dmg_brain.py" plan --field notary)"
[ -n "$ARGS" ] || { echo "error: no notary credentials in the environment" >&2; exit 1; }
(
  # One argument per line. Wildcard characters in paths stay as they are.
  IFS='
'
  set -f
  # shellcheck disable=SC2086
  xcrun notarytool submit "$SEND" $ARGS --wait --timeout 30m
)
xcrun stapler staple "$FILE"
xcrun stapler validate "$FILE"
