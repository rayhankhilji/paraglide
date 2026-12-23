"""What they say while it is still open who the words before were for."""

import asyncio
import contextlib
import types

from paraglide.direct.lane import DirectLane


def lane(rounds, dialogue=()):
    """A lane whose rounds are played by hand: each gets the lane, and says what was written."""
    x = DirectLane.__new__(DirectLane)
    b = types.SimpleNamespace(
        dialogue=list(dialogue), _heard=0, unheard=False, confirmed=[], _stopping=lambda: False, _log=None, half=None,
        aside=False, interrupted=asyncio.Event(), killswitch=types.SimpleNamespace(stopped=False), task="",
        acting=contextlib.nullcontext,
    )  # fmt: skip
    x.b, x.s = b, types.SimpleNamespace(room=None, overhearing=None, judge=lambda *a, **k: None)
    x.k = types.SimpleNamespace(undo=None)
    x.did, x.said, x.ran, x.over, x.held, x.provider, x.stronger = [], [], set(), False, "", None, None
    x.showed = x.aside = x.half = x.all_said = False
    x.asked_with = []

    async def prepare(text, said=()):
        x.asked_with.append((text, list(said)))
        return []

    async def nothing():
        return None

    async def one(*_):
        x.aside = x.half = False
        return rounds.pop(0)(x)

    x.prepare, x.round, x.found, x.gap = prepare, one, nothing, lambda: None
    x.end = lambda status, said, n: types.SimpleNamespace(status=status)
    return x


def not_for_it(later=None):
    def play(x):
        x.aside = True
        if later:
            x.b.dialogue.append(("user", later))
        return ""

    return play


def test_a_request_is_not_thrown_out_with_the_talk_before_it():
    async def go():
        x = lane([not_for_it("Swap the lamb for risotto."), lambda x: "done"])
        assert (await x._run("Zara doesn't eat meat.")).status == "done"
        assert x.asked_with[-1] == ("Swap the lamb for risotto.", [])
        assert x.s.room[0] == "Zara doesn't eat meat." and not x.b.aside
        assert x.b._heard == len(x.b.dialogue)

    asyncio.run(go())


def test_it_waits_to_hear_whether_that_was_for_it():
    async def go():
        x = lane([not_for_it(), lambda x: "done"])

        async def found_out():
            await asyncio.sleep(0.02)
            x.b.dialogue.append(("user", "And a mug."))

        x.s.overhearing = asyncio.create_task(found_out())
        await x._run("Smell this.")
        assert x.asked_with[-1][0] == "And a mug."

    asyncio.run(go())


def test_in_a_conversation_only_the_talk_is_left_out():
    async def go():
        said = [("user", "Walk me through it"), ("you", "Open the menu."), ("user", "No, get out, Leo.")]
        x = lane([not_for_it("Done, what next?"), lambda x: "done"], said)
        await x._run("Walk me through it")
        assert x.asked_with[-1] == ("Walk me through it", ["Walk me through it", "Open the menu.", "Done, what next?"])

    asyncio.run(go())


def test_talk_alone_is_still_nothing():
    async def go():
        x = lane([not_for_it()])
        await x._run("Smell this.")
        assert x.b.aside

    asyncio.run(go())


def test_words_it_would_rather_wait_on_are_not_lost():
    async def go():
        x = lane([lambda x: "more", lambda x: "part {}"])
        x.showed = True
        x.next = lambda more, text: x.asked_with.append(list(x.failed)) or ""
        assert (await x._run("Start a mail to Oscar.")).status == "done"
        assert "all they said" in x.asked_with[-1][0]

    asyncio.run(go())


def test_the_planner_can_keep_quiet_too():
    async def go(**k):
        x = lane([])
        x.stale = ""
        x.s.open_mic, x.s.all_said = True, ""
        x.__dict__.update(k)
        await x.line("aside")
        return x.aside

    assert asyncio.run(go())
    assert not asyncio.run(go(said=["Done."]))  # it has answered already
