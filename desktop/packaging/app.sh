# shellcheck shell=sh
# What mac.sh and dmg.sh share: build_app makes dist/mac-arm64/EcoGPT.app,
# not signed yet. Sourced from desktop/. Needs Node, uv and the Xcode Command
# Line Tools.
PATH="$HOME/.local/bin:$PATH"
BUILT="dist/mac-arm64/EcoGPT.app"

fail() { printf 'error: %s\n' "$1" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "$1 is missing. $2"; }

check_mac() {
  [ "$(uname -s)" = Darwin ] || fail "EcoGPT.app is built on macOS."
  [ "$(uname -m)" = arm64 ] || fail "EcoGPT for the Mac is Apple silicon only: build it on an Apple silicon Mac."
  need swift "Run: xcode-select --install"
  need npm "Get Node from https://nodejs.org"
  need uv "Run: curl -LsSf https://astral.sh/uv/install.sh | sh"
}

build_app() {
  echo "==> The part that sees and clicks"
  swift build --package-path ../app -c release --product paraglide-client
  echo "==> The part that thinks"
  npm ci --no-audit --no-fund
  npm run --silent engine
  echo "==> EcoGPT.app"
  rm -rf "$BUILT"
  npx electron-builder --dir --mac --arm64
}
