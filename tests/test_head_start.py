"""The planner asked early (brain/head_start.py): its answer is used only when
the turn would have asked the same, and nothing runs before that."""

import asyncio
from contextlib import asynccontextmanager

import pytest

from paraglide.brain.head_start import same_question
from paraglide.providers.base import Message
from paraglide.providers.fake import FakeProvider
from brain_host import as_brain_host
from test_server import ack, client, frame, send, until

TEXT = "write hello in the note"


@asynccontextmanager
async def session(monkeypatch, replies, create=None, slow=0.0, ended=None, **cfg):
    """A Drive session and every request its planner got. `ended`: how each
    one ended, "read" or "dropped", when it takes `slow` seconds to answer."""
    as_brain_host(monkeypatch, "macos")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    asked = []
    ended = [] if ended is None else ended

    class Planner(FakeProvider):
        async def stream(self, messages, *a, **kw):
            text = messages[-1].content
            asked.append(text)
            try:
                await asyncio.sleep(slow)
                for line in replies(text):
                    yield line + "\n"
                    await asyncio.sleep(0)
                ended.append("read")
            except (asyncio.CancelledError, GeneratorExit):
                ended.append("dropped")
                raise

    monkeypatch.setattr("paraglide.server.session.get_provider", lambda *_: Planner())
    async with client("drive", drive_consent=True, **(create or {})) as (ws, s):
        s.cfg.provider = "openrouter:test/planner"
        s.cfg.head_start = True
        for k, v in cfg.items():
            setattr(s.cfg, k, v)
        yield ws, s, asked


async def asked_by_now(asked, n):
    async with asyncio.timeout(2):
        while len(asked) < n:
            await asyncio.sleep(0.005)


def test_words_still_being_said_are_planned_but_not_run(monkeypatch):
    async def run():
        async with session(monkeypatch, lambda _: ["press escape", 'done "ok"']) as (ws, s, asked):
            await send(ws, "input.text.append", text=TEXT, draft=True)
            await asked_by_now(asked, 1)
            await asyncio.sleep(0.05)
            assert s.job is None and not s.tasks.list() and s.serial == 0
            await send(ws, "input.text.append", text=TEXT)
            c = (await until(ws, "computer.commands"))["cmds"][0]
            assert c["line"] == "press escape" and len(asked) == 1  # the early answer, not a second one

    asyncio.run(run())


@pytest.mark.parametrize("why", ["other words", "another screen", "off"])
def test_an_early_answer_to_something_else_is_never_used(monkeypatch, why):
    async def run():
        async with session(monkeypatch, lambda _: ["press escape"], head_start=why != "off") as (ws, s, asked):
            await send(ws, "input.text.append", text=TEXT, draft=True)
            if why != "off":
                await asked_by_now(asked, 1)
            if why == "another screen":
                await ws.send(frame(18, "black"))
                await send(ws, "media.frame.meta", seq=18, display=7, changed_rect=[0, 0, 900, 900])
                await s.ring.wait_for(lambda f: f.seq == 18 and f.meta.get("meta_received"), 2)
            said = TEXT + " and send it" if why == "other words" else TEXT
            await send(ws, "input.text.append", text=said)
            await until(ws, "computer.commands")
            assert len(asked) == (1 if why == "off" else 2)
            assert f"Task: {said}\n" in asked[-1]

    asyncio.run(run())


def test_a_screen_that_stays_still_does_not_keep_the_next_turn_waiting(monkeypatch):
    async def run():
        replies = lambda text: ["click 5 5"] if "Turn 1 of" in text else ['done "ok"']  # noqa: E731
        async with session(monkeypatch, replies, app_response_timeout_s=1.0) as (ws, s, asked):
            await send(ws, "input.text.append", text=TEXT)
            await ack(ws, (await until(ws, "computer.commands"))["cmds"][0])
            acked = asyncio.get_running_loop().time()
            await asked_by_now(asked, 2)
            assert asyncio.get_running_loop().time() - acked < 0.8  # asked before the wait was over
            c = (await until(ws, "computer.commands"))["cmds"][0]
            assert asyncio.get_running_loop().time() - acked > 0.9  # and run only after it
            assert c["line"] == 'done "ok"' and len(asked) == 2
            assert "No visible screen change after click 5 5" in asked[1]

    asyncio.run(run())


def test_a_pointer_at_rest_asks_the_same_and_one_that_moved_does_not():
    def ask(x, more=1):
        return [
            Message("user", f'Client state (untrusted): {{"held": [], "pointer": {{"x": {x}, "y": 2}}, "a": {more}}}')
        ]

    assert same_question(ask(10), ask(12))
    assert not same_question(ask(10), ask(400))  # "click this one"
    assert not same_question(ask(10), ask(10, more=2))


def button(title):
    return dict(n=1, role="AXButton", title=title, x=10, y=10, w=30, h=20)


@pytest.mark.parametrize("early", [True, False])
@pytest.mark.parametrize("pixels", [False, True])
def test_the_gate_judges_a_click_by_the_elements_there_are_now(monkeypatch, early, pixels):
    """The button under the click became another one after the early request:
    the user is asked, exactly as without an early request."""
    caps = {"capabilities": ["ax.elements", "ax.elements.front"]}

    async def run():
        async with session(monkeypatch, lambda _: ["click 20 20"], caps) as (ws, s, asked):
            table = dict(frame_seq=17, frame=[128, 96])
            await send(ws, "ax.elements", table="t1", elements=[button("Next")], **table)
            if early:
                await send(ws, "input.text.append", text="go on with it", draft=True)
                await asked_by_now(asked, 1)
            if pixels:
                table["frame_seq"] = 18
                await ws.send(frame(18, "#fefefe"))
                await send(ws, "media.frame.meta", seq=18, display=7, changed_rect=[10, 10, 10, 10])
            await send(ws, "ax.elements", table="t2", elements=[button("Delete account")], **table)
            await send(ws, "input.text.append", text="go on with it")
            assert "Delete account" in (await until(ws, "confirm.request"))["summary"]

    asyncio.run(run())


@pytest.mark.parametrize("end", ["stop", "instant", "other words"])
def test_an_early_request_nobody_takes_is_dropped(monkeypatch, end):
    ended = []

    async def run():
        async with session(monkeypatch, lambda _: ["press escape"], slow=0.4, ended=ended) as (ws, s, asked):
            await send(ws, "input.text.append", text=TEXT, draft=True)
            await asked_by_now(asked, 1)
            if end == "stop":
                await s.start(TEXT, user=True)
                await s.stop()
            else:
                await send(ws, "input.text.append", text="scroll down" if end == "instant" else "write bye")
                await until(ws, "computer.commands")
            await asyncio.sleep(0.05)
            assert ended[0] == "dropped" and s.draft is None

    asyncio.run(run())


def test_a_request_from_before_a_screen_hold_is_not_used(monkeypatch):
    async def run():
        replies = lambda text: ["click 20 20"] if "Turn 1 of" in text else ["click 60 60"]  # noqa: E731
        async with session(monkeypatch, replies) as (ws, s, asked):
            await send(ws, "input.text.append", text=TEXT)
            await ack(ws, (await until(ws, "computer.commands"))["cmds"][0])
            await asked_by_now(asked, 2)
            here = dict(held=[], pointer={"x": 1, "y": 1})
            await send(ws, "client.state", frames_held="password", **here)
            await send(ws, "client.state", **here)
            await ws.send(frame(18))
            await send(ws, "media.frame.meta", seq=18, display=7, changed_rect=[])
            assert (await until(ws, "computer.commands"))["cmds"][0]["line"] == "click 60 60" and len(asked) == 3

    asyncio.run(run())


def test_a_draft_goes_with_no_other_flag(monkeypatch):
    async def run():
        async with session(monkeypatch, lambda _: []) as (ws, _s, asked):
            await send(ws, "input.text.append", text=TEXT, draft=True, replay=True)
            await until(ws, "error")
            assert not asked

    asyncio.run(run())
