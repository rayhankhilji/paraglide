#!/bin/sh
# Builds desktop/dist/EcoGPT.dmg, the download: EcoGPT.app for any Apple
# silicon Mac on macOS 14 or newer, with everything it runs on inside.
#
#   make ecogpt-dmg
#
# With no credentials in the environment the app is signed ad hoc, and the
# end of the output says what people who download it will see. With them it is
# signed with your Developer ID, notarized and stapled:
#
#   PARAGLIDE_SIGN_ID          "Developer ID Application: Name (TEAMID)", in a keychain
#   PARAGLIDE_NOTARY_PROFILE   notarytool keychain profile (xcrun notarytool store-credentials NAME)
#     or PARAGLIDE_NOTARY_KEY + PARAGLIDE_NOTARY_KEY_ID + PARAGLIDE_NOTARY_ISSUER (App Store Connect API key)
#
# Next to it: SHA256SUMS, and notes.md, the text for the release page.
set -eu
cd "$(dirname "$0")/.."
. packaging/app.sh
DMG="dist/EcoGPT.dmg"
plan() { python3 ../scripts/dmg_brain.py plan --field "$1"; }

check_mac
MODE="$(plan mode)"
WHY="$(plan why)"
IDENTITY="$(plan identity)"
[ "$MODE" != error ] || fail "$WHY"
echo "==> $WHY"
rm -f "$DMG" dist/SHA256SUMS dist/notes.md
build_app

echo "==> Signature"
# Debug symbols name this computer's folders.
strip -S "$BUILT/Contents/Resources/engine/paraglide-client"
if [ -n "$IDENTITY" ]; then node packaging/sign.js "$BUILT" --identity "$IDENTITY"
else node packaging/sign.js "$BUILT"; fi
codesign --verify --strict --deep "$BUILT"
[ "$MODE" != notarize ] || ../scripts/notarize.sh "$BUILT"

echo "==> EcoGPT.dmg"
npx electron-builder --mac dmg --arm64 --prepackaged "$BUILT"
[ -f "$DMG" ] || fail "electron-builder made no $DMG"
[ -z "$IDENTITY" ] || codesign --force --timestamp --sign "$IDENTITY" "$DMG"
[ "$MODE" != notarize ] || ../scripts/notarize.sh "$DMG"

echo "==> Check"
packaging/check.sh "$DMG"
( cd dist && shasum -a 256 EcoGPT.dmg > SHA256SUMS )

{
  echo "EcoGPT for Mac: Apple silicon, macOS 14 or newer."
  echo
  echo "1. Download \`EcoGPT.dmg\`, open it and drag EcoGPT into Applications."
  if [ "$MODE" = notarize ]; then
    echo "2. Open EcoGPT from Applications."
  else
    cat <<'EOF'
2. Open EcoGPT from Applications. macOS says "EcoGPT" was not opened, because Apple has not checked this build. Click Done, not Move to Trash.
3. Open System Settings > Privacy & Security, scroll down to Security, click Open Anyway next to EcoGPT and confirm. This is needed once per download.

On macOS 14 you can Control-click EcoGPT and choose Open instead of step 3.
EOF
  fi
  if [ "$MODE" = adhoc ]; then
    echo
    echo "After an update, macOS asks for the Screen Recording and Accessibility permissions again."
  fi
} > dist/notes.md

echo
echo "Done: $PWD/$DMG ($(du -h "$DMG" | cut -f1 | tr -d ' '))"
cat dist/SHA256SUMS
case "$MODE" in
  notarize) echo "Signed with your Developer ID, notarized and stapled. It opens like any other app." ;;
  signed) echo "Signed with your Developer ID but NOT notarized: macOS blocks it on other Macs until people allow it." ;;
  *) echo "Signed ad hoc and NOT notarized: macOS blocks it on other Macs until people allow it." ;;
esac
[ "$MODE" = notarize ] || { echo "What to tell them:"; echo; sed 's/^/  /' dist/notes.md; }
