#!/bin/sh
# Builds EcoGPT.app for this Mac, puts it in Applications and opens it.
# Signed with the same local identity on every build, so macOS keeps the
# permissions you gave it. Needs Node, uv and the Xcode Command Line Tools.
set -eu
cd "$(dirname "$0")/.."
PATH="$HOME/.local/bin:$PATH"
ID="com.ecogpt.desktop"

need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing $1. $2" >&2; exit 1; }; }
need swift "Run: xcode-select --install"
need npm "Get Node from https://nodejs.org"
need uv "Run: curl -LsSf https://astral.sh/uv/install.sh | sh"
idof() { /usr/libexec/PlistBuddy -c "Print CFBundleIdentifier" "$1/Contents/Info.plist" 2>/dev/null || true; }

echo "==> 1/4 the part that sees and clicks"
swift build --package-path ../app -c release --product paraglide-client
echo "==> 2/4 the part that thinks"
npm ci --no-audit --no-fund
npm run --silent engine
echo "==> 3/4 EcoGPT.app"
npx electron-builder --dir --mac --arm64 -c.mac.identity=null
BUILT="dist/mac-arm64/EcoGPT.app"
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
codesign --force --keychain "$KC" --sign "$SIGN" --identifier "$ID.paraglide" "$BUILT/Contents/Resources/engine/paraglide-client"
codesign --force --deep --keychain "$KC" --sign "$SIGN" "$BUILT"
codesign --verify --strict "$BUILT"

echo "==> 4/4 Applications"
APP="/Applications/EcoGPT.app"
[ -w /Applications ] || { mkdir -p "$HOME/Applications"; APP="$HOME/Applications/EcoGPT.app"; }
if [ -e "$APP" ] && [ "$(idof "$APP")" != "$ID" ]; then
  echo "$APP is a different app, so it was left alone. The new one is at $PWD/$BUILT" >&2
  exit 1
fi
osascript -e "if application id \"$ID\" is running then tell application id \"$ID\" to quit" >/dev/null 2>&1 || true
# The copy still open would answer instead of the new one.
running() { pgrep -f "$APP/Contents/MacOS/EcoGPT" >/dev/null || pgrep -f "$PWD/node_modules/electron/dist" >/dev/null; }
n=0
while running; do
  n=$((n + 1))
  [ "$n" -lt 20 ] || { echo "Quit the EcoGPT that is still open, then run this again." >&2; exit 1; }
  sleep 0.5
done
rm -rf "$APP"
ditto "$BUILT" "$APP"
open "$APP"
echo "Done: $APP is open."
