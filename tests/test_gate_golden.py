"""The safety gate's verdicts, frozen. A change here is a change in what Paraglide refuses or asks.

fixtures/safety/gate_golden.json: `texts` are [text, flags] (1 deny, 2 Windows
deny, 4 Windows ask); `cases` hold platform p, held keys g/h, command c, and the
expected verdict v, risk question r, and risk question with checks off o.
Loosening a verdict needs a reviewed edit of the fixture in the same change.
"""

import json
from pathlib import Path

from brain_host import as_brain_host

from paraglide.commands import Command
from paraglide.safety import gate as g

GOLDEN = json.loads((Path(__file__).parent / "fixtures/safety/gate_golden.json").read_text(encoding="utf-8"))


def test_text_verdicts():
    wrong = []
    for text, want in GOLDEN["texts"]:
        got = int(bool(g.DENY_TEXT.search(g.normalize_for_deny(text))))
        got |= int(g.windows_deny(text)) << 1 | int(g.windows_asks(text)) << 2
        if got != want:
            wrong.append((text, want, got))
    assert not wrong, wrong[:5]


def _gate(platform, held, mode):
    gate = g.SafetyGate(platform=platform, mode=mode)
    gate.held = set(held)
    return gate


def test_command_verdicts(monkeypatch):
    wrong = []
    for case in GOLDEN["cases"]:
        as_brain_host(monkeypatch, case["p"])
        cmd = Command(case["c"]["verb"], {k: v for k, v in case["c"].items() if k != "verb"}, raw="")
        held, gate_held = case.get("h", []), case.get("g", [])
        verdict = _gate(case["p"], gate_held, "mutating").rule_check(cmd, held)
        got = [
            verdict and [verdict.action, verdict.reason],
            *(int(_gate(case["p"], gate_held, mode).needs_risk_check(cmd, held)) for mode in ("mutating", "off")),
        ]
        if got != [case["v"], case["r"], case["o"]]:
            wrong.append((case, got))
    assert not wrong, wrong[:5]
