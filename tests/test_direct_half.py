"""A sentence that broke off is waited for once, then taken as it is."""

import asyncio
import types

from paraglide.direct import meant as meant_module
from paraglide.server.session import Session


class Bare(Session):
    sheets = types.SimpleNamespace(pressed="")
    history = ()


def bare(**k):
    s = Bare.__new__(Bare)
    s.half = s.halving = None
    s.all_said = ""
    s.open_mic = True
    s.cfg = types.SimpleNamespace(direct_provider="")
    s.turn_busy = lambda: False
    s.__dict__.update(k)
    return s


def test_nothing_more_came_is_still_known_when_the_task_starts():
    async def go():
        s = bare(half=("Oh, and Ana is coming too, so...", 0.0))
        told = []

        async def join(text):
            told.append(s.joined(text))

        s.join = join
        await s.unhalve(0)
        assert told == ["Oh, and Ana is coming too, so..."]
        # The task reads it only now, after join() has returned.
        s.cfg.direct_provider = "x"
        assert s.all_said == told[0]
        assert s.judge(told[0]) is None

    asyncio.run(go())


def test_the_next_words_are_judged_again():
    s = bare(all_said="Text")
    assert s.joined("Skip this song") == "Skip this song"
    assert s.all_said == ""


class Says:
    def __init__(self, word, after=0.0):
        self.word, self.after = word, after

    async def stream(self, messages, max_tokens=0):
        await asyncio.sleep(self.after)
        if self.word is None:
            raise RuntimeError("down")
        yield self.word


def judged(text, a, b, strong="me", **k):
    from paraglide.direct.meant import meant

    asked = []

    def stronger():
        asked.append(1)
        return [Says(*strong) if isinstance(strong, tuple) else Says(strong)]

    one = lambda x: Says(*x) if isinstance(x, tuple) else Says(x)  # noqa: E731
    return asyncio.run(meant(text, [one(a), one(b)], stronger, **k)), len(asked)


def test_two_that_agree_decide_without_the_stronger_one():
    assert judged("Skip this song", "me", "me") == ("me", 0)


def test_when_the_two_differ_the_stronger_one_decides():
    assert judged("the blue one", "me", "other", "other")[0] == "other"
    assert judged("the blue one", "me", "other", "me")[0] == "me"


def test_what_sounds_like_a_request_is_not_ignored_by_the_quick_ones_alone():
    assert judged("Remind me to call Tom", "other", "other", "me")[0] == "me"
    assert judged("haha that was the brother", "other", "other", "me")[0] == "other"
    assert judged("It's at Mori", "other", "other", "me", since=4.0)[0] == "me"


def test_one_that_is_down_or_slow_does_not_make_it_answer_the_room(monkeypatch):
    monkeypatch.setattr("paraglide.direct.meant.WAIT_S", 0.2)
    monkeypatch.setattr("paraglide.direct.meant.SLOW_S", 0.05)
    assert judged("pasta or soup, love?", None, "other", ("me", 9))[0] == "other"
    assert judged("pasta or soup, love?", ("me", 9), "other", "other")[0] == "other"
    assert judged("anything", None, None, (None, 0))[0] == "me"


def test_a_stronger_one_that_hangs_is_asked_on_another_host(monkeypatch):
    monkeypatch.setattr(meant_module, "STRONG_LATE_S", 0.01)
    assert asyncio.run(meant_module._strong([Says("other", 5.0), Says("me")], [])) == "me"
    assert asyncio.run(meant_module._strong([Says(None), Says("me")], [])) == "me"
    assert asyncio.run(meant_module._strong([Says(None), Says(None)], [])) is None


def test_a_message_waits_until_they_have_finished():
    import time

    from paraglide.direct.lane import DirectLane

    lane = object.__new__(DirectLane)
    lane.b = types.SimpleNamespace(dialogue=[("user", "Now text the other one.")])
    lane.s = types.SimpleNamespace(talking=time.monotonic(), overhearing=None)
    lane.heard = 1

    async def they(more):
        waits = asyncio.create_task(lane.cut_short())
        await asyncio.sleep(0.05)
        assert not waits.done()
        if more:
            lane.b.dialogue.append(("user", "That theirs hasn't come yet."))
        lane.s.talking = 0.0
        return await waits

    assert asyncio.run(they(False)) is False  # it was somebody else, or nothing
    lane.s.talking = time.monotonic()
    assert asyncio.run(they(True)) is True


def test_what_goes_on_for_somebody_else_was_for_them_from_the_start():
    async def go(first, **k):
        said = []
        s = bare(half=(first, 0.0), room=None, planner=None, **k)

        async def other():
            return "other"

        await s.overheard(types.SimpleNamespace(), "You skipped my turn, I saw that.", other())
        s.join = lambda text: said.append(text) or asyncio.sleep(0)
        await s.unhalve(0)
        assert s.room[0] == "You skipped my turn, I saw that."
        return said

    assert asyncio.run(go("No, no, no.")) == []
    # But a request that broke off is still one when a child walks in.
    assert asyncio.run(go("Text Ana")) == ["Text Ana"]
