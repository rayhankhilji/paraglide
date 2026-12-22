#!/bin/sh
# Mounts a built EcoGPT.dmg and shows that the app in it is whole: the window's
# parts, the signature, the metadata, no paths of this computer, and that its
# own Electron, brain and client start from the mounted copy.
#   desktop/packaging/check.sh [EcoGPT.dmg]
set -eu
HERE="$(cd "$(dirname "$0")" && pwd -P)"
ROOT="$(cd "$HERE/../.." && pwd -P)"
DMG="${1:-$HERE/../dist/EcoGPT.dmg}"
fail() { printf 'FAIL: %s\n' "$1" >&2; exit 1; }
[ -f "$DMG" ] || fail "no DMG at $DMG (make ecogpt-dmg)"

WORK="$(mktemp -d)"
MNT="$WORK/mnt"
mkdir "$MNT" "$WORK/home"
trap 'hdiutil detach -quiet "$MNT" 2>/dev/null || hdiutil detach -quiet -force "$MNT" 2>/dev/null || true; rm -rf "$WORK"' EXIT
trap 'exit 1' INT TERM
hdiutil verify -quiet "$DMG" || fail "the DMG is damaged"
hdiutil attach -quiet -nobrowse -readonly -noautoopen -mountpoint "$MNT" "$DMG"

APP="$MNT/EcoGPT.app"
RES="$APP/Contents/Resources"
[ -d "$APP" ] || fail "no EcoGPT.app in the DMG"
[ "$(readlink "$MNT/Applications")" = /Applications ] || fail "no Applications link in the DMG"
for part in .DS_Store .VolumeIcon.icns; do [ -f "$MNT/$part" ] || fail "no $part in the DMG: its window would be plain"; done
echo "   window: app, Applications link, layout and icon"

codesign --verify --strict --deep "$APP" || fail "the app's signature does not verify"
echo "   signature: $(codesign -dv "$APP" 2>&1 | grep -E '^(Authority|Signature)=' | head -1)"

plist() { plutil -extract "$1" raw -o - "$APP/Contents/Info.plist"; }
want="$(plutil -extract version raw -o - "$HERE/../package.json")"
[ "$(plist CFBundleShortVersionString)" = "$want" ] || fail "the app is $(plist CFBundleShortVersionString), package.json says $want"
[ "$(plist LSMinimumSystemVersion)" = 14.0 ] || fail "the app asks for macOS $(plist LSMinimumSystemVersion)"
for bin in "$APP/Contents/MacOS/EcoGPT" "$RES/engine/paraglide-client" "$RES/engine/python/bin/python3"; do
  [ "$(lipo -archs "$bin")" = arm64 ] || fail "$bin is for $(lipo -archs "$bin")"
done
echo "   metadata: $want, arm64, macOS 14 or newer"

# This checkout's folder may be nowhere. The home folder is looked for in our
# own files: a library from PyPI can name the machine it was built on, which
# has the same home folder as ours on GitHub's runners.
found="$(grep -rlaF "$ROOT" "$APP" || true)"
[ -z "$found" ] || fail "this checkout's folder is named in: $found"
found="$(grep -rlaF "${HOME%/}/" "$RES/app.asar" "$RES/engine/paraglide-client" "$RES"/engine/python/lib/python3*/site-packages/paraglide* || true)"
[ -z "$found" ] || fail "your home folder is named in: $found"
echo "   paths: none of this computer's"

env -i HOME="$WORK/home" TMPDIR="$WORK" PATH=/usr/bin:/bin ELECTRON_RUN_AS_NODE=1 \
  "$APP/Contents/MacOS/EcoGPT" "$HERE/check.js" "$RES" || fail "the app does not start what is inside it"
if spctl --assess --type execute "$APP" 2>/dev/null; then echo "   Gatekeeper: accepts it"
else echo "   Gatekeeper: blocks it until people allow it (not notarized)"; fi
echo "PASS $DMG"
