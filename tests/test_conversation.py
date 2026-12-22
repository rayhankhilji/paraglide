"""One conversation: a question waits for its answer, and what the user says
meanwhile reaches the task that is on (`input.text.append` with `join`)."""

import asyncio

import pytest

from paraglide.brain.loop import Brain
from paraglide.server.conversation import Conversation
from test_head_start import asked_by_now, session
from test_server import ack, client, frame, send, until

MAIL = "open gmail and reply to my emails"
WHICH = 'say "Should I answer the recruiter as well?"'


async def ended(ws):
    while (t := await until(ws, "task.updated"))["state"] in ("active", "queued"):
        pass
    return t


async def take(ws, line, error=None):
    """The next line is this one; run it."""
    cmd = (await until(ws, "computer.commands"))["cmds"][0]
    assert cmd["line"] == line
    await ack(ws, cmd) if error is None else await ack(ws, cmd, error)


def planner(*steps):
    """Replies by what the request says: the first (words, lines) whose words are all in it."""

    def reply(text):
        return next(lines for words, lines in steps if all(w in text for w in words))

    return reply


@pytest.mark.parametrize("early", [False, True])
@pytest.mark.parametrize("hidden", [False, True])
def test_an_answer_goes_on_with_the_task_that_asked(monkeypatch, hidden, early):
    """Also when the overlay, and with it the session, was put away meanwhile."""
    replies = planner((["yes, but politely"], ["press escape", 'done "answered both"']), ([], [WHICH]))
    talk = Conversation()

    async def ask():
        async with session(monkeypatch, replies) as (ws, s, asked):
            s.talk = talk
            await send(ws, "memory.set", text="I like tea")
            await send(ws, "input.text.append", text=MAIL, join=True)
            await take(ws, WHICH)
            assert (await ended(ws))["waiting"] is True
            if not hidden:
                await answer(ws, s, asked)

    async def answer(ws, s, asked):
        said = "yes, but politely"
        n = len(asked)
        if early:
            await send(ws, "input.text.append", text=said, draft=True)
            await asked_by_now(asked, n + 1)
        await send(ws, "input.text.append", text=said, join=True)
        await take(ws, "press escape")
        await take(ws, 'done "answered both"')
        t = await ended(ws)
        assert t["title"] == MAIL and t["state"] == "done" and "waiting" not in t
        text = asked[n]
        assert f"Task: {MAIL}\n" in text and "Should I answer the recruiter" in text and "Turn 1 of" in text
        assert text.index("Should I answer") < text.index(said)
        assert len([a for a in asked[n:] if "Turn 1 of" in a]) == 1  # an early request for it was used
        assert talk.waiting is None and said in talk.history[-1][2]

    async def run():
        await ask()
        if hidden:
            async with session(monkeypatch, replies) as (ws, s, asked):
                s.talk = talk
                await send(ws, "memory.set", text="I like tea")
                await answer(ws, s, asked)

    asyncio.run(run())


def test_words_during_a_task_change_it_and_never_end_it(monkeypatch):
    """Said while the planner is still thinking: that answer is dropped, the
    next one has the words. Said while a line runs: the rest never does."""
    replies = planner(
        (["only the first"], ['done "one"']),
        (["to Sam, not Ann"], ["press escape", "press tab"]),
        ([], ["press down"]),
    )

    async def run():
        async with session(monkeypatch, replies, slow=0.15) as (ws, s, asked):
            await send(ws, "input.text.append", text="write to Ann", join=True)
            await asked_by_now(asked, 1)
            await send(ws, "input.text.append", text="to Sam, not Ann", join=True)
            cmd = (await until(ws, "computer.commands"))["cmds"][0]
            assert cmd["line"] == "press escape"  # not the "press down" asked for before
            await send(ws, "input.text.append", text="only the first", join=True)
            await asyncio.sleep(0.02)
            await ack(ws, cmd)
            await take(ws, 'done "one"')
            assert (await ended(ws))["state"] == "done"
            assert len(s.tasks.list()) == 1 and "to Sam, not Ann" in asked[-1]

    asyncio.run(run())


CLICK = "click 20 20"


async def confirm(ws):
    return (await until(ws, "confirm.request"))["confirm_id"]


@pytest.fixture
def risky(monkeypatch):
    from paraglide.decide.fake import FakeDecider

    monkeypatch.setattr("paraglide.server.session.get_decider", lambda *_: FakeDecider({"risk": 5, "step_done": 1.0}))


def test_other_words_than_yes_are_heard_and_nothing_risky_runs(monkeypatch, risky):
    replies = planner((["make it shorter first"], ['done "shorter"']), ([], [CLICK]))

    async def run():
        async with session(monkeypatch, replies) as (ws, s, asked):
            await send(ws, "input.text.append", text="send the mail", join=True)
            await confirm(ws)
            await send(ws, "input.text.append", text="make it shorter first", join=True)
            await take(ws, 'done "shorter"')  # the click was never sent
            assert (await ended(ws))["state"] == "done"

    asyncio.run(run())


@pytest.mark.parametrize("joins", [True, False])
def test_a_no_is_followed_by_what_instead(monkeypatch, risky, joins):
    replies = planner((["put it in drafts"], ['done "kept"']), ([], [CLICK]))

    async def run():
        async with session(monkeypatch, replies) as (ws, s, asked):
            how = {"join": True} if joins else {}
            await send(ws, "input.text.append", text="send the mail", **how)
            await send(ws, "confirm.reply", confirm_id=await confirm(ws), approved=False)
            if not joins:  # a client that can't answer: the task ends
                assert (await ended(ws))["state"] == "stopped"
                return
            assert "instead" in (await until(ws, "say"))["text"]
            assert (await ended(ws))["waiting"] is True
            await send(ws, "input.text.append", text="put it in drafts", join=True)
            await take(ws, 'done "kept"')
            assert "May I do this" in asked[-1] and (await ended(ws))["title"] == "send the mail"

    asyncio.run(run())


@pytest.mark.parametrize("when", ["waiting", "on"])
def test_stop_still_stops(monkeypatch, when):
    async def run():
        async with session(monkeypatch, lambda _: [WHICH if when == "waiting" else "press down"]) as (ws, s, asked):
            await send(ws, "input.text.append", text=MAIL, join=True)
            await until(ws, "computer.commands") if when == "on" else await take(ws, WHICH)
            if when == "waiting":
                assert (await ended(ws))["waiting"]
            await send(ws, "input.text.append", text="Stop.", join=True)
            while s.turn_busy() or s.waiting:
                await asyncio.sleep(0.005)
            await ws.send(frame(18))  # after a stop it looks afresh
            await send(ws, "input.text.append", text="something new", join=True)
            await asked_by_now(asked, 2)
            assert "Said since" not in asked[-1] and "Task: something new\n" in asked[-1]

    asyncio.run(run())


def test_a_line_about_what_it_is_doing_does_not_end_the_task(monkeypatch):
    replies = planner((["did nothing"], ["press escape", 'done "playing"']), ([], ['say "Opening Spotify"']))

    async def run():
        async with session(monkeypatch, replies) as (ws, s, asked):
            await send(ws, "input.text.append", text="open spotify and play my work playlist", join=True)
            for line in ('say "Opening Spotify"', "press escape", 'done "playing"'):
                await take(ws, line)
            t = await ended(ws)
            assert t["state"] == "done" and "waiting" not in t

    asyncio.run(run())


@pytest.mark.parametrize("works", [True, False])
def test_a_stronger_planner_takes_over_once_when_stuck(works):
    from paraglide.providers.fake import FakeProvider
    from test_brain import make

    brain, first, *_ = make(
        ["click 10 10\n"] * 6, dry_run=False, app_response_timeout_s=0.01, early_done_threshold=None
    )

    class Refused(FakeProvider):
        async def stream(self, *a, **kw):
            raise RuntimeError("no such model")
            yield ""

    brain.rescue = lambda: FakeProvider(['done "ok"\n']) if works else Refused()
    result = asyncio.run(Brain.run(brain, "press the button"))
    assert result.status == ("done" if works else "stuck") and brain.rescue is None


def test_the_question_is_judged_with_everything_the_user_said():
    from test_brain import make

    brain, *_ = make('done "ok"\n')
    brain.task = "write to Sam"
    brain.dialogue = [("you", "Send it?"), ("user", "yes,\nsend it")]
    assert brain.asked_for == "write to Sam (then the user said: yes, send it)"


def test_join_goes_with_nothing_but_a_pointer():
    async def run():
        async with client() as (ws, s):
            await send(ws, "input.text.append", text="x", join=True, draft=False, spoken=True)
            assert (await until(ws, "error"))["code"] == "bad_event" and s.job is None

    asyncio.run(run())


def test_words_said_as_the_task_ends_go_on_with_what_it_did(monkeypatch):
    """Between the planner's last answer and the end of the job."""
    from paraglide.server.dispatch import SessionBrain

    real, late = SessionBrain.report_updates, []

    async def last_lines(self):
        await real(self)
        if self.executor.s.planner is None and not late:
            late.append(asyncio.create_task(self.executor.s.join("and Bob")))
            await asyncio.sleep(0.05)

    monkeypatch.setattr(SessionBrain, "report_updates", last_lines)

    async def run():
        async with session(monkeypatch, lambda _: ['done "ok"']) as (ws, s, asked):
            await send(ws, "memory.set", text="x")
            await send(ws, "input.text.append", text="write to Sam", join=True)
            await take(ws, 'done "ok"')
            assert (await ended(ws))["state"] == "done"  # finished, not cut off
            await take(ws, 'done "ok"')
            assert "Task: and Bob\n" in asked[-1] and "write to Sam" in asked[-1]

    asyncio.run(run())


def test_words_the_planner_broke_down_on_are_not_lost(monkeypatch):
    calls = []

    def replies(text):
        calls.append(text)
        if len(calls) == 2:
            raise RuntimeError("boom")
        return ["press escape"] if len(calls) == 1 else ['done "ok"']

    async def run():
        async with session(monkeypatch, replies, slow=0.1) as (ws, s, asked):
            await send(ws, "input.text.append", text="write to Sam", join=True)
            cmd = (await until(ws, "computer.commands"))["cmds"][0]
            await send(ws, "input.text.append", text="and Bob", join=True)
            await asyncio.sleep(0.05)
            await ack(ws, cmd)
            assert (await until(ws, "error"))["code"] == "error"
            await ended(ws)
            await send(ws, "input.text.append", text="try again", join=True)
            await take(ws, 'done "ok"')
            assert all(w in asked[-1] for w in ("Task: write to Sam\n", "and Bob", "try again"))

    asyncio.run(run())


def test_a_new_task_does_not_report_the_one_before_again(monkeypatch):
    """The bar would take that for the end of the new one."""

    async def run():
        async with session(monkeypatch, lambda t: [WHICH] if MAIL in t else ['done "ok"']) as (ws, s, asked):
            await send(ws, "input.text.append", text=MAIL, join=True)
            await take(ws, WHICH)
            await ended(ws)
            s.talk.waiting.since -= 10_000  # never answered
            await send(ws, "input.text.append", text="write a poem", join=True)
            assert (await until(ws, "task.updated"))["title"] == "write a poem"

    asyncio.run(run())


def lazy(*lines, better, works=True, decider=None):
    """A planner that only ever writes `lines`, with a stronger one behind it."""
    from paraglide.decide.fake import FakeDecider
    from paraglide.providers.fake import FakeProvider
    from test_brain import make

    brain, weak, *_ = make(
        ["\n".join(lines) + "\n"] * 9,
        decider=decider or FakeDecider({"risk": 0, "step_done": 0.9}),
        dry_run=False,
        app_response_timeout_s=0.01,
        max_turns=6,
    )

    class Refused(FakeProvider):
        async def stream(self, *a, **kw):
            raise RuntimeError("no such model")
            yield ""

    strong = FakeProvider([better]) if works else Refused()
    brain.rescue = lambda: strong
    return brain, weak, strong


@pytest.mark.parametrize("lines, turns", [(['say "Reading"', "inspect 0 0 50 50"], 3), (['say "Opening Gmail"'], 1)])
def test_a_planner_that_only_talks_and_looks_is_replaced(lines, turns):
    brain, weak, strong = lazy(*lines, better='done "ok"\n')
    assert asyncio.run(Brain.run(brain, "reply to my emails")).status == "done"
    assert len(weak.calls) == turns and len(strong.calls) == 1


def test_when_the_stronger_one_is_not_there_the_first_goes_on():
    brain, weak, _ = lazy('say "Reading"', "inspect 0 0 50 50", better="", works=False)
    result = asyncio.run(Brain.run(brain, "reply to my emails"))
    assert result.status == "max_turns" and brain.provider is weak and len(weak.calls) == 3 + 6


def test_done_is_judged_on_what_was_done_not_on_the_claim():
    from paraglide.decide.fake import FakeDecider

    decider = FakeDecider({"risk": 0, "step_done": 0.1})
    brain, weak, strong = lazy(
        'say "All answered"', 'done "Replied to all emails"', better='done "ok"\n', decider=decider
    )
    asyncio.run(Brain.run(brain, "reply to my emails"))
    asked = next(c["text"] for c in decider.calls if c["questions"] == ["step_done"])
    assert "everything the task asks for" in asked and "What it did: nothing on the computer" in asked
    assert len(weak.calls) == 1 and strong.calls


def test_only_what_the_user_needs_to_hear_is_said(monkeypatch):
    """`say` before a step only announces it: the bar would open and close a card for each."""
    replies = planner(
        (["press escape (ok)"], ['say "Answered both"', 'done "ok"']), ([], ['say "Let me see"', "press escape"])
    )

    async def run():
        async with session(monkeypatch, replies) as (ws, s, asked):
            await send(ws, "input.text.append", text=MAIL, join=True)
            for line in ('say "Let me see"', "press escape", 'say "Answered both"'):
                await take(ws, line)
            assert (await until(ws, "say"))["text"] == "Answered both"

    asyncio.run(run())


def test_a_planner_that_waits_for_what_never_comes_is_replaced():
    brain, weak, strong = lazy("press escape", 'press "Rename"', better='done "ok"\n')
    assert asyncio.run(Brain.run(brain, "rename it")).status == "done"
    assert len(weak.calls) == 3 and len(strong.calls) == 1
