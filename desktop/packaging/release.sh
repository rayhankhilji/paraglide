#!/bin/sh
# Builds EcoGPT.dmg and puts it on a GitHub release for the version in
# desktop/package.json, with its SHA-256.
#
#   make ecogpt-release             a draft, which only people who can push here see
#   make ecogpt-release PUBLISH=1   published, as the latest release
#
# The repository is the one this checkout belongs to. Needs the GitHub CLI.
set -eu
cd "$(dirname "$0")/.."
. packaging/app.sh
PUBLISH="${PUBLISH:-0}"

check_mac
need gh "It puts the release on GitHub. Get it from https://cli.github.com, then run: gh auth login"
gh auth status >/dev/null 2>&1 || fail "gh is not signed in to GitHub. Run: gh auth login"
REPO="$(gh repo view --json nameWithOwner --jq .nameWithOwner)" || fail "gh does not know which GitHub repository this checkout belongs to."
VERSION="$(node -p 'require("./package.json").version')"
TAG="v$VERSION"

# Settled before the long build. A release must be a commit people can find.
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "there are changes that are not committed. Commit them, then run this again."
COMMIT="$(git rev-parse HEAD)"
gh api "repos/$REPO/commits/$COMMIT" --silent 2>/dev/null || fail "$REPO does not have this commit yet. Push it, then run this again."
state() { gh release view "$TAG" --repo "$REPO" --json isDraft --jq .isDraft 2>/dev/null || echo none; }
published() { fail "$TAG is already published on $REPO. Raise the version (tests/test_version.py names every copy), then run this again."; }
[ "$(state)" != false ] || published

packaging/dmg.sh

echo "==> $TAG on $REPO"
case "$(state)" in
  false) published ;;
  none) gh release create "$TAG" dist/EcoGPT.dmg dist/SHA256SUMS --repo "$REPO" --target "$COMMIT" \
    --title "EcoGPT $VERSION" --notes-file dist/notes.md --draft ;;
  *)
    gh release upload "$TAG" dist/EcoGPT.dmg dist/SHA256SUMS --repo "$REPO" --clobber
    gh release edit "$TAG" --repo "$REPO" --target "$COMMIT" --notes-file dist/notes.md ;;
esac
if [ "$PUBLISH" = 1 ]; then
  gh release edit "$TAG" --repo "$REPO" --draft=false --latest
  echo "Published."
else
  echo "This is a draft. To publish it: gh release edit $TAG --draft=false --latest"
fi
gh release view "$TAG" --repo "$REPO" --json url --jq .url
