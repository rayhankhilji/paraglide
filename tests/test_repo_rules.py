"""Rules of this repo that used to be sentences in CONTRIBUTING.md.

No vendor or telemetry SDKs: ruff's banned-api list (pyproject.toml).
Exact pins, workflow policy, docs: scripts/ci/gate.py. Offline tests: conftest.py.
"""

import re
import socket
from pathlib import Path

import pytest

from freefall.config import Config
from freefall.decide import DECIDERS
from freefall.live import LIVE_VENDORS
from freefall.providers import VENDORS

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "freefall"
POSTS_INPUT = re.compile(r"\b(CGEventPost\w*|SendInput|mouse_event|keybd_event|CGWarpMouseCursorPosition)\s*\(")
# Nothing leaves the computer, or the wrapped provider is the one to name.
NOT_A_COMPANY = {"fake", "local", "structured"}


def without(text: str, start: str, end: str) -> str:
    return text[: text.index(start)] + text[text.index(end) :]


def test_only_act_posts_input():
    """Every click and key goes through act/ (executor, safety gate, kill switch)."""
    found = [
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if POSTS_INPUT.search(p.read_text("utf-8")) and p.relative_to(SRC).parts[0] != "act"
    ]
    assert found == []


def test_dry_run_is_the_default():
    assert Config().dry_run is True and Config().confirmations is True and Config().drive_allowed is False


@pytest.mark.parametrize("vendor", sorted((set(VENDORS) | set(DECIDERS) | set(LIVE_VENDORS)) - NOT_A_COMPANY))
def test_every_vendor_is_named_before_the_screen_is_sent(vendor):
    """The apps ask for consent by company name. A vendor they do not know reads
    as "nothing leaves this Mac" (Disclosure.swift) or "an unknown service"
    (disclosure.rs), so a new one is added to both."""
    # The routed-model tables (google/gemini... on OpenRouter) name companies
    # too, but not for a vendor: they are cut out before looking.
    rust = without((ROOT / "clients/core/src/disclosure.rs").read_text("utf-8"), "fn model_company", "fn self_hosted")
    swift = (ROOT / "app/Sources/FreefallCore/Disclosure.swift").read_text("utf-8")
    swift = without(swift, "func modelCompany", "func plannerName")
    assert f'"{vendor}"' in rust, "add it to clients/core/src/disclosure.rs"
    local = f'"{vendor}" => "' in rust.split("fn self_hosted", 1)[1]
    assert local or f'"{vendor}"' in swift, "add it to app/Sources/FreefallCore/Disclosure.swift"


def test_tests_cannot_reach_the_network():
    with socket.socket() as s, pytest.raises(AssertionError, match="offline"):
        s.connect(("192.0.2.1", 443))
