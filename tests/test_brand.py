"""The brand ships whole: its font with the licence, and no trace of the old name."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "app/Resources/Fonts"
# The licence's copyright line, the fork credit, and the gate, which still
# refuses the old agent by name.
OLD_NAME_ALLOWED = {
    "LICENSE",
    "README.md",
    "src/paraglide/safety/gate.py",
    "tests/fixtures/safety/gate_golden.json",
    "tests/test_brand.py",
}


def test_every_weight_the_app_names_is_bundled_with_its_licence():
    named = set(
        re.findall(r'"(GoogleSansFlex-\w+)"', (ROOT / "app/Sources/ParaglideClient/UI/Brand.swift").read_text())
    )
    assert named == {p.stem for p in FONTS.glob("*.ttf")}
    assert "SIL OPEN FONT LICENSE" in (FONTS / "OFL.txt").read_text().upper()
    assert "Resources/Fonts" in (ROOT / "app/scripts/bundle.sh").read_text()


def test_the_old_name_is_gone():
    tracked = subprocess.run(
        ["git", "grep", "-ilI", "freefall"], cwd=ROOT, capture_output=True, text=True, check=False
    ).stdout.splitlines()
    assert set(tracked) <= OLD_NAME_ALLOWED
