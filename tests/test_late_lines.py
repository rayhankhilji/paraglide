"""Lines whose target is only known when they run: `press "Name"`,
`fill "Name" "text"` and `play "..."`. And a drag the background cannot do."""

import asyncio

import httpx
import pytest

from paraglide import ground, video
from paraglide.commands import Command, Rejected, parse_line
from paraglide.elements import ElementTable
from test_conversation import ended, take
from test_head_start import asked_by_now, session
from test_server import ack, frame, send, until

CAPS = {"capabilities": ["ax.elements", "ax.elements.front"]}


def el(n, title, role="AXButton", x=10, **more):
    return dict(n=n, role=role, title=title, x=x, y=10, w=20, h=20, **more)


def table(*els):
    return ElementTable("t", 1, 128, 96, {e["n"]: {k: v for k, v in e.items() if k != "n"} for e in els})


@pytest.mark.parametrize(
    "line, args",
    [
        ('press "Rounded Rectangle"', {"name": "Rounded Rectangle", "text": None}),
        ('click "Save As…"', {"name": "Save As…", "text": None}),
        ('fill "Name" "Q4 \\"plan\\""', {"name": "Name", "text": 'Q4 "plan"'}),
    ],
)
def test_a_name_in_quotes_is_a_control(line, args):
    c = parse_line(line)
    assert isinstance(c, Command) and c.verb == "named" and c.args == args


def test_what_is_no_name_stays_what_it_was():
    for line, plain in (('press "cmd+k"', "press cmd+k"), ('press "return"', "press return"), ('press "5"', "press 5")):
        c = parse_line(line)
        assert c.verb == "press" and c.raw == plain  # the client reads no quotes there
    for name in ("Delete", "Home", "Help", "Page Up"):  # buttons say these too
        assert parse_line(f'press "{name}"').args["name"] == parse_line(f'click "{name}"').args["name"] == name
    assert parse_line("Fill in the form and send it") is None
    for bad in ('press "Save" twice', 'press ""', 'fill "Name"', "fill Name text", 'press "Save'):
        assert isinstance(parse_line(bad), Rejected), bad


def test_the_name_finds_one_control_or_none():
    t = table(el(1, "Save"), el(2, "Save As…", x=40), el(3, "Search", "AXTextField"), el(4, "Search", x=70))
    assert ground.find(t, "save") == [1] and ground.find(t, "Save as") == [2]  # with or without the dots
    assert ground.find(t, "Search", field=True) == [3] and ground.find(t, "ave") == []
    assert ground.find(table(el(1, "Play"), el(2, "Play", x=60)), "Play") == [1, 2]
    assert ground.find(table(el(1, "Play"), el(2, "Play", x=60, layer="menu")), "Play") == [2]  # on top
    assert ground.find(table(el(1, "Play", "AXLink", x=5), el(2, "Play", x=5)), "Play") == [1]  # one in the other
    assert ground.find(table(el(1, "Save", enabled=False)), "Save") == []


def test_a_name_is_never_a_longer_one():
    for there in ("Don't Save", "Don’t Save", "Save All", "Save Without Sending"):
        assert ground.find(table(el(1, there)), "Save") == []
        assert ground.find(table(el(1, there), el(2, "Save", enabled=False)), "Save") == []
    assert ground.find(table(el(1, "Inbox (3)")), "Inbox") == [1]
    assert ground.find(table(el(1, "Search mail", "AXTextField"), el(2, "Search")), "Search", field=True) == [1]


async def shows(ws, seq, *els, color="white"):
    await ws.send(frame(seq, color))
    await send(ws, "media.frame.meta", seq=seq, display=7, changed_rect=[0, 0, 100, 90])
    await send(ws, "ax.elements", table=f"t{seq}", frame_seq=seq, frame=[128, 96], elements=list(els))


def test_one_reply_goes_through_a_menu_and_a_dialog(monkeypatch):
    """Three screens, one model call: each step waits for the screen the one before it brings up."""
    plan = ["press #1", 'press "Rename"', 'fill "Name" "Budget"', 'done "renamed"']

    async def run():
        async with session(monkeypatch, lambda _: plan, CAPS) as (ws, s, asked):
            await shows(ws, 18, el(1, "File"))
            await s.ring.wait_for(lambda f: f.seq == 18, 2)
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="rename this file to Budget", join=True)
            await take(ws, "press #1")
            await asyncio.sleep(0.2)  # the menu takes its time
            assert s.serial == 1
            await shows(ws, 19, el(1, "File"), el(2, "Rename…", "AXMenuItem", layer="menu"), color="gray")
            c = (await until(ws, "computer.commands"))["cmds"][0]
            assert c["line"] == "press #2" and c["element"] == {"table": "t19", "n": 2}
            await ack(ws, c)
            await shows(ws, 20, el(7, "Name", "AXTextField"), color="black")
            c = (await until(ws, "computer.commands"))["cmds"][0]
            assert c["line"] == 'type #7 "Budget"' and c["element"] == {"table": "t20", "n": 7}
            await ack(ws, c)
            await take(ws, 'done "renamed"')
            assert (await ended(ws))["state"] == "done"
            assert len(asked) == 1

    asyncio.run(run())


def test_a_control_that_is_not_there_ends_the_reply_and_the_model_hears_why(monkeypatch):
    monkeypatch.setattr("paraglide.brain.loop.APPEARS_WITHIN_S", 0.15)

    def replies(text):
        return ['done "gave up"'] if "Turn 2" in text else ['press "Export"', "press return"]

    async def run():
        async with session(monkeypatch, replies, CAPS) as (ws, s, asked):
            await shows(ws, 18, el(1, "File"))
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="export it", join=True)
            await take(ws, 'done "gave up"')  # and never the return
            assert 'no control called "Export"' in asked[1]

    asyncio.run(run())


def test_the_gate_judges_the_control_the_name_found(monkeypatch):
    async def run():
        async with session(monkeypatch, lambda _: ['press "Send"'], CAPS) as (ws, s, _):
            await shows(ws, 18, el(1, "Send"))
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="write to Anna", join=True)
            q = await until(ws, "confirm.request")  # asserts no computer.commands went out first
            assert 'button "Send"' in q["summary"]

    asyncio.run(run())


PAGE = '{"adSlotRenderer":{"videoId":"AAAAAAAAAAA"}},{"videoRenderer":{"videoId":"jfKfPfyJRdk","thumbnail":{}}},{"videoRenderer":{"videoId":"BBBBBBBBBBB"}}'


def test_play_finds_the_first_video_that_is_no_ad():
    asked = []

    def youtube(request):
        asked.append(str(request.url))
        return httpx.Response(200, text="x" * 70_000 + PAGE)

    found = asyncio.run(video.find("lofi & rain", httpx.MockTransport(youtube)))
    assert found == "https://www.youtube.com/watch?v=jfKfPfyJRdk"
    assert asked == ["https://www.youtube.com/results?search_query=lofi+%26+rain"]
    for r in (httpx.Response(429), httpx.Response(200, text="<html>")):
        assert asyncio.run(video.find("lofi", httpx.MockTransport(lambda _, r=r: r))) is None


@pytest.mark.parametrize("found", ["https://www.youtube.com/watch?v=jfKfPfyJRdk", None])
def test_play_opens_the_video_itself(monkeypatch, found):
    async def find(_):
        return found

    monkeypatch.setattr(video, "find", find)

    async def run():
        async with session(monkeypatch, lambda _: ['play "lofi rain"']) as (ws, s, _):
            await send(ws, "input.text.append", text="play a lofi video", join=True)
            await take(ws, f'open "{found or "https://www.youtube.com/results?search_query=lofi+rain"}"')

    asyncio.run(run())


@pytest.mark.parametrize("line", ["drag 10 10 90 60", "hold mouse"])
def test_a_drag_in_the_background_asks_for_the_pointer_and_goes_on_with_it(monkeypatch, line):
    """Apps ignore it otherwise: a diagram in Freeform went nowhere for two minutes."""

    def replies(text):
        return ['done "drawn"'] if "May I use it" in text else ["move 10 10", line]

    async def run():
        async with session(monkeypatch, replies, ask_pointer=True) as (ws, s, asked):
            s.mode = "background"
            await send(ws, "input.text.append", text="draw a box", join=True)
            await take(ws, "move 10 10")
            assert "real pointer" in (await until(ws, "say"))["text"]
            assert (await until(ws, "error"))["code"] == "needs_pointer"  # nothing was sent
            assert (await ended(ws))["waiting"] is True
            s.mode = "drive"  # the app starts its client again with the pointer
            await send(ws, "input.text.append", text="Yes, use my pointer.", join=True)
            await take(ws, 'done "drawn"')
            assert "Task: draw a box\n" in asked[-1]

    asyncio.run(run())


@pytest.mark.parametrize("first", ["press #1", 'open "Mail"'])
def test_a_name_is_not_pressed_on_the_screen_from_before(monkeypatch, first):
    """The step before has shown nothing yet: another frame of the same screen does not count."""
    monkeypatch.setattr("paraglide.brain.loop.APPEARS_WITHIN_S", 0.6)

    def replies(text):
        return ['done "x"'] if "Turn 2" in text else [first, 'press "Next"']

    async def run():
        async with session(monkeypatch, replies, CAPS) as (ws, s, asked):
            await shows(ws, 18, el(1, "Next"))
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="go two pages on", join=True)
            await take(ws, first)
            await shows(ws, 19, el(1, "Next"), color="gray")
            await take(ws, 'done "x"')
            assert "nothing on screen changed after" in asked[1]

    asyncio.run(run())


def test_after_typing_the_same_screen_is_the_right_one(monkeypatch):
    async def run():
        async with session(monkeypatch, lambda _: ['type #1 "Budget"', 'press "Save"'], CAPS) as (ws, s, _):
            await shows(ws, 18, el(1, "Name", "AXTextField"), el(2, "Save", x=60))
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="call it Budget and save", join=True)
            await take(ws, 'type #1 "Budget"')
            await take(ws, "press #2")

    asyncio.run(run())


def test_a_drag_asks_last_and_a_direct_one_is_refused(monkeypatch):
    async def run():
        async with session(monkeypatch, lambda _: ['say "Drawing it now"', "drag 1 1 9 9"], ask_pointer=True) as (
            ws,
            s,
            _,
        ):
            s.mode = "background"
            await send(ws, "input.text.append", text="draw a box", join=True)
            await take(ws, 'say "Drawing it now"')
            said = [(await until(ws, "say"))["text"] for _ in range(2)]
            assert "real pointer" in said[1]
            assert (await until(ws, "error"))["code"] == "needs_pointer"
            await ended(ws)
            assert "real pointer" in (await s.call("act", lines=["drag 1 1 9 9"]))[-1]

    asyncio.run(run())


def test_text_no_box_took_is_not_sent(monkeypatch):
    """Typed before the reply box had the keyboard: Send would send an empty message."""
    plan = ["press #1", 'type "Budget"', 'press "Next"', 'done "ok"']

    def replies(text):
        return ['done "gave up"'] if "Turn 2" in text else plan

    async def run():
        async with session(monkeypatch, replies, CAPS) as (ws, s, asked):
            await shows(ws, 18, el(1, "Open"))
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="call it Budget and go on", join=True)
            await take(ws, "press #1")
            with pytest.raises(TimeoutError):  # nothing is typed before the box is there
                async with asyncio.timeout(0.2):
                    await until(ws, "computer.commands")
            box = el(1, "Message", "AXTextArea"), el(2, "Next", x=60)
            await shows(ws, 19, *box, color="gray")
            await take(ws, 'type "Budget"')
            await take(ws, 'done "gave up"')
            assert "nowhere on the screen" in asked[1]

    asyncio.run(run())


def test_text_that_shows_is_sent(monkeypatch):
    plan = ['type "Budget"', 'press "Next"']

    async def run():
        async with session(
            monkeypatch,
            lambda _: plan,
            CAPS,
        ) as (ws, s, _):
            await shows(ws, 18, el(1, "Message", "AXTextArea"), el(2, "Next", x=60))
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="call it Budget and go on", join=True)
            await take(ws, plan[0])
            await shows(ws, 19, el(1, "Message", "AXTextArea", value="Budget"), el(2, "Next", x=60))
            await take(ws, "press #2")

    asyncio.run(run())


def test_a_name_that_never_came_is_not_waited_for_that_long_again(monkeypatch):
    monkeypatch.setattr("paraglide.brain.loop.REACTS_WITHIN_S", 9)
    monkeypatch.setattr("paraglide.brain.loop.APPEARS_WITHIN_S", 0.8)
    monkeypatch.setattr("paraglide.brain.loop.SHOWS_WITHIN_S", 0.1)

    async def run():
        async with session(monkeypatch, lambda t: ['done "x"'] if "Turn 3" in t else ['press "Rename"'], CAPS) as (
            ws,
            s,
            asked,
        ):
            await shows(ws, 18, el(1, "File"))
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="rename it", join=True)
            await asked_by_now(asked, 2)
            begun = asyncio.get_running_loop().time()
            await asked_by_now(asked, 3)
            assert asyncio.get_running_loop().time() - begun < 0.6

    asyncio.run(run())


def test_a_page_that_is_loading_is_not_asked_about(monkeypatch):
    """The model could only say wait, and that costs a whole turn."""
    page = [el(n, f"Item {n}", x=n * 12) for n in range(1, 7)]

    def replies(text):
        return ['done "x"'] if "Turn 2" in text else ["press #1"]

    async def run():
        async with session(monkeypatch, replies, CAPS, slow=0.3) as (ws, s, asked):
            await shows(ws, 18, *page)
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="have a look at it", join=True)
            await take(ws, "press #1")
            await shows(ws, 19, el(1, "Back"), color="gray")
            await asyncio.sleep(0.15)
            await shows(ws, 20, *page[:5], color="black")
            await take(ws, 'done "x"')
            assert "Item 5" in asked[-1]

    asyncio.run(run())


def test_the_same_message_is_not_sent_twice_by_mistake(monkeypatch):
    """The planner took the page after Send for the inbox and answered again."""

    def replies(text):
        return ['done "sent"'] if "already pressed" in text else ['type #1 "Friday it is"', "press #2"]

    async def run():
        async with session(monkeypatch, replies, CAPS) as (ws, s, asked):
            await shows(ws, 18, el(1, "Message", "AXTextArea"), el(2, "Go", x=60))
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text="have a look at it", join=True)
            for seq, color in ((19, "gray"), (20, "black")):
                await take(ws, 'type #1 "Friday it is"')
                await shows(ws, seq, el(1, "Message", "AXTextArea", value=color), el(2, "Go", x=60), color=color)
                if seq == 19:
                    await take(ws, "press #2")
                    await shows(ws, 21, el(1, "Message", "AXTextArea"), el(2, "Go", x=60), color="red")
            await take(ws, 'done "sent"')

    asyncio.run(run())
