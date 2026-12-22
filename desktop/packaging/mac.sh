#!/bin/sh
# Builds EcoGPT.app for this Mac, puts it in Applications and opens it.
# Signed with the same local identity on every build, so macOS keeps the
# permissions you gave it. For an app other people can download: dmg.sh.
set -eu
cd "$(dirname "$0")/.."
. packaging/app.sh
ID="com.ecogpt.desktop"
idof() { /usr/libexec/PlistBuddy -c "Print CFBundleIdentifier" "$1/Contents/Info.plist" 2>/dev/null || true; }

check_mac
build_app

echo "==> Signature"
# codesign only finds identities on the keychain search list: add ours while
# this runs, and put the list back at the end.
KC="$HOME/Library/Keychains/paraglide-signing.keychain-db"
keychains() { security list-keychains -d user | sed -e 's/^[[:space:]]*"//' -e 's/"[[:space:]]*$//'; }
set_keychains() {
  set --
  while IFS= read -r kc; do [ -z "$kc" ] || set -- "$@" "$kc"; done
  security list-keychains -d user -s "$@"
}
OLD_KCS="$(keychains)"
trap 'printf "%s\n" "$OLD_KCS" | set_keychains' EXIT
SIGN="$(../app/scripts/local-identity.sh)"
printf '%s\n%s\n' "$OLD_KCS" "$KC" | set_keychains
node packaging/sign.js "$BUILT" --local "$SIGN" "$KC"
codesign --verify --strict --deep "$BUILT"

echo "==> Applications"
APP="/Applications/EcoGPT.app"
[ -w /Applications ] || { mkdir -p "$HOME/Applications"; APP="$HOME/Applications/EcoGPT.app"; }
if [ -e "$APP" ] && [ "$(idof "$APP")" != "$ID" ]; then
  fail "$APP is a different app, so it was left alone. The new one is at $PWD/$BUILT"
fi
osascript -e "if application id \"$ID\" is running then tell application id \"$ID\" to quit" >/dev/null 2>&1 || true
# The copy still open would answer instead of the new one.
running() { pgrep -f "$APP/Contents/MacOS/EcoGPT" >/dev/null || pgrep -f "$PWD/node_modules/electron/dist" >/dev/null; }
n=0
while running; do
  n=$((n + 1))
  [ "$n" -lt 20 ] || fail "Quit the EcoGPT that is still open, then run this again."
  sleep 0.5
done
rm -rf "$APP"
ditto "$BUILT" "$APP"
open "$APP"
echo "Done: $APP is open."
