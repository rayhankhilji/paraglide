#!/usr/bin/env python3
"""Fill a Homebrew cask's `version`, `sha256` and repository for a release. Stdlib only.

    python3 scripts/ci/fill_cask.py <cask.rb> <version> <sha256> <out.rb> [owner/repo]

Fails when the cask does not have exactly one `version "..."` and one
`sha256 "..."` line, or the values do not look like a version and a SHA-256,
so a cask is never published half filled.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


def fill(text: str, version: str, sha256: str, repo: str | None = None) -> str:
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:[-.][0-9A-Za-z.]+)?", version):
        raise SystemExit(f"not a release version: {version!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise SystemExit(f"not a SHA-256: {sha256!r}")
    for key, value in (("version", version), ("sha256", sha256)):
        text, n = re.subn(rf'^(\s*){key} "[^"]*"', rf'\g<1>{key} "{value}"', text, flags=re.M)
        if n != 1:
            raise SystemExit(f"expected one {key} line in the cask, found {n}")
    if repo:
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise SystemExit(f"not a GitHub repository: {repo!r}")
        text, n = re.subn(r"(?<=github\.com/)[\w.-]+/[\w.-]+(?=/)", repo, text)
        if not n:
            raise SystemExit("no github.com/owner/repo/ address in the cask")
    return text


def main(argv: list[str]) -> int:
    if len(argv) not in (4, 5):
        raise SystemExit(__doc__)
    src, version, sha256, out, *repo = argv
    Path(out).write_text(fill(Path(src).read_text(), version, sha256, *repo))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
