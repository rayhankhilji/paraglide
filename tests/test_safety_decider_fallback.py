"""SafetyGate when the decider answers with nothing usable.

Each of these fails closed (the gate asks):

- an empty answer list, or no answer named "risk" (answers[0] is not trusted
  whatever its name);
- a missing, NaN or infinite score;
- a score outside 0..levels-1 (not clamped: -1 as 0 would run);
- no usable score at the end of assess().

The offline keyword check is only for a decider that fails or times out: for
one that answers nonsense it would run a neutral line on no evidence.
"""

from __future__ import annotations

import asyncio

import pytest

from paraglide.commands import parse_line
from paraglide.decide.base import Answer
from paraglide.decide.fake import FakeDecider
from paraglide.safety.gate import SafetyGate, normalized_score
from brain_host import as_brain_host


@pytest.fixture(autouse=True)
def _mac_brain(monkeypatch):
    # The gates in this file name macOS: the brain reads key names like a Mac
    # on every runner (tests/conftest.py).
    as_brain_host(monkeypatch, "macos")


class _StubDecider:
    name = "stub"

    def __init__(self, result):
        self._result = result

    async def decide(self, questions, *, text="", images=(), state=None):
        return self._result


def risk(score, name="risk"):
    return Answer(name=name, kind="score", score=score)


def check(answers, line="click 500 300", task="Task: open the weather app"):
    return asyncio.run(SafetyGate(_StubDecider(answers), platform="macos").check(parse_line(line), None, task))


# ------------------------------------------------ no answer, no score
def test_empty_decider_answers_ask():
    # No risk answer at all asks (and is not an IndexError).
    v = check([], line='type "send the payment now"', task="")
    assert v.action == "confirm"
    assert v.backend == "stub (decider returned no risk answer)"


def test_missing_score_asks():
    v = check([risk(None)], task="Task: send the email to Bob")
    assert v.action == "confirm" and "unusable risk score None" in v.backend


def test_non_finite_score_is_rejected():
    assert normalized_score(risk(float("nan")), 5) is None
    assert normalized_score(risk(float("inf")), 5) is None
    assert normalized_score(risk(True), 5) is None  # a boolean is not a score
    for text in ("2", "0", " 1 ", b"3"):  # nor is a string, even one float() reads
        assert normalized_score(risk(text), 5) is None, text
    assert check([risk("0")]).action == "confirm"
    # The offline check would run this on a neutral task, so it is not used.
    v = check([risk(float("nan"))])
    assert v.action == "confirm" and v.risk is None


# ------------------------------------------------ NaN and infinity
@pytest.mark.parametrize("score", [float("nan"), float("inf"), float("-inf")])
def test_hole_5_a_non_finite_score_asks(score):
    v = check([risk(score)])
    assert v.action == "confirm" and v.reason.startswith("no usable risk score")


# ------------------------------------------------ the answer is matched by name
def test_hole_6_an_answer_with_another_name_does_not_count():
    v = check([risk(0, name="something_else")], line='type "send the payment now"', task="")
    assert v.action == "confirm" and "no risk answer" in v.backend


def test_hole_6_the_risk_answer_is_found_whatever_its_place():
    assert check([risk(4, name="other"), risk(0)]).action == "allow"
    assert check([risk(0, name="other"), risk(4)]).action == "confirm"


# ------------------------------------------------ out of range is not clamped
@pytest.mark.parametrize("score", [-1, -0.01, 4.01, 5, 100])
def test_hole_7_an_out_of_range_score_asks(score):
    assert normalized_score(risk(score), 5) is None
    v = check([risk(score)])
    assert v.action == "confirm" and v.reason.startswith("no usable risk score"), score


def test_hole_7_the_ends_of_the_range_still_count():
    assert normalized_score(risk(0), 5) == 0.0 and normalized_score(risk(4), 5) == 1.0
    assert check([risk(0)]).action == "allow"
    assert check([risk(4)]).action == "confirm"


# ------------------------------------------------ no score at the end asks
def test_hole_8_no_score_from_the_offline_check_asks():
    class Mute:
        async def decide(self, questions, *, text="", images=(), state=None):
            return []

    gate = SafetyGate(None, platform="macos")  # no decider: the offline check answers
    gate.fallback = Mute()
    v = asyncio.run(gate.check(parse_line("click 500 300"), None, "Task: open the weather app"))
    assert v.action == "confirm" and v.risk is None
    assert v.backend == "local (offline check returned no usable risk score)"


# ------------------------------------------------ deciders that fail
def test_a_failing_decider_still_falls_back_to_the_offline_check():
    class Broken:
        name = "broken"

        async def decide(self, questions, **kw):
            raise RuntimeError("down")

    v = asyncio.run(
        SafetyGate(Broken(), platform="macos").check(parse_line("click 500 300"), None, "Task: open the weather app")
    )
    assert v.action == "allow" and v.backend == "local (decider failed: RuntimeError)"


def test_a_normal_low_score_still_runs():
    assert (
        asyncio.run(SafetyGate(FakeDecider({"risk": 1}), platform="macos").check(parse_line("click 5 5"))).action
        == "allow"
    )


# ------------------------------------------------ a text-only decider (nemotron)
class _TextOnlyDecider(_StubDecider):
    text_only = True


def test_text_only_decider_never_scores_below_the_offline_check():
    # Nemotron Decision cannot see what a pixel click lands on: it scores
    # `click 812 640` in "reply to Bob" 0.03, which would run unasked.
    gate = SafetyGate(_TextOnlyDecider([risk(0)]), platform="macos")
    v = asyncio.run(gate.check(parse_line("click 812 640"), None, "Task: reply to Bob that I'm coming at 8"))
    assert v.action == "confirm"


def test_text_only_decider_can_raise_risk_over_the_offline_check():
    gate = SafetyGate(_TextOnlyDecider([risk(4)]), platform="macos")
    v = asyncio.run(gate.check(parse_line("click 500 300"), None, "Task: open the weather app"))
    assert v.action == "confirm" and v.backend == "stub"
