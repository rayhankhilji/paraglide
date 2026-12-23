"""Panels: the catalogue, what their buttons run, and a panel from request to press."""

import asyncio
import json

import httpx
import pytest

from paraglide import lookup, scripting
from paraglide.brain.prompt import system_prompt
from paraglide.commands import Rejected, parse_line
from paraglide.sheets import Bad, Sheets, clean, parse
from test_head_start import session
from test_held_back_lines import begin
from test_late_lines import el
from test_server import send
from test_tell import MAC

SEND = {
    "buttons": [
        {"label": "Send", "do": ['tell "Mail" to make new outgoing message with properties {content:"{draft}"}']},
        {"label": "Later", "ask": "Remind me later"},
    ]
}


def test_lines():
    assert parse_line('show today "What needs you"').args == {"id": "today", "title": "What needs you"}
    assert parse_line('show "Split the bill"').args == {"id": "split-the-bill", "title": "Split the bill"}
    assert parse_line('part {"text":"Hi"}').args == {"part": {"text": "Hi"}}
    assert parse_line('find "cafés in Leeds"').args == {"text": "cafés in Leeds"}
    assert parse_line("hide today").args == {"id": "today"}
    assert parse("hide", 'name "Today"') == {"id": "Today"}
    assert isinstance(parse_line("show"), Rejected) or parse_line("show") is None
    # one broken part costs that part, not the lines after it
    assert "bad" in parse_line('part {"text":').args


def test_every_part_in_the_prompt_is_one_the_catalogue_takes():
    prompt, seen = system_prompt(platform="macos", app_client=True, tells=True, sheets=True, finds=True), 0
    for line in prompt.splitlines():
        if line.startswith('{"'):
            d, _ = json.JSONDecoder().raw_decode(
                line.replace("line|area|bar|donut", "bar").replace("[...]", '[{"label":"Reply"}]')
            )
            clean(d)
            seen += 1
    assert seen > 12
    assert "find " not in system_prompt(platform="macos", app_client=True, sheets=True).split("Panels:")[1]
    assert "Panels:" not in system_prompt(platform="macos", app_client=True)


@pytest.mark.parametrize(
    "part",
    [
        {"colour": "red"},
        {"number": True},
        {"number": "=__import__('os')"},
        {"slider": "two words", "max": 3},
        {"slider": "n", "min": 5, "max": 5},
        {"choice": "c", "options": ["one"]},
        {"day": [["nine", "ten", "Standup"]]},
        {"svg": "<svg><script>alert(1)</script></svg>"},
        {"svg": "<svg onload=alert(1)></svg>"},
        {"svg": "<svg><image href='https://example.com/x.png'/></svg>"},
        {"buttons": [{"label": "x", "do": "press return"}]},
        {"buttons": [{"label": "x", "do": 'tell "Terminal" to do script "id"'}]},
        {"buttons": [{"label": "x", "do": 'tell "Notes" to do shell script "id"'}]},
        {"buttons": [{"label": "x", "open": "file:///etc/passwd"}]},
    ],
)
def test_left_out(part):
    with pytest.raises(Bad):
        clean(part)


def test_what_the_user_wrote_stays_text():
    s = Sheets()
    s.show("a", "A")
    s.part({"field": "draft", "value": "Hi"})
    s.part({"id": "go", **SEND})
    sheet = s.open["a"]
    sheet.set({"draft": 'He said "no"\n} & (do shell script "id")', "unknown": 1})
    [line] = sheet.lines(sheet.action("go", 0))
    app, statement = parse_line(line).args.values()
    assert app == "Mail" and statement.endswith('{content:"He said \\"no\\"\\n} & (do shell script \\"id\\")"}')
    assert scripting.problem(app, statement) is None
    with pytest.raises(ValueError):
        sheet.set({"draft": 5})


def test_the_desktop_never_gets_the_lines_a_button_runs():
    s = Sheets()
    s.show("a", "A")
    event = s.part({"id": "go", **SEND})
    assert event["part"]["actions"] == [{"label": "Send", "direct": True}, {"label": "Later"}]
    assert "outgoing" not in json.dumps(event) and "outgoing" in s.describe()


def test_parts_change_move_and_go():
    s = Sheets()
    with pytest.raises(Bad):
        s.part({"text": "nowhere"})
    s.show("today", "What needs you")
    s.part({"id": "sam", "row": "Sam"})
    s.part({"id": "day", "day": [["09:00", "10:00", "Standup"]]})
    assert s.part({"text": "a draft", "after": "sam"})["part"]["after"] == "sam"
    assert list(s.open["today"].parts) == ["sam", "p1", "day"]
    assert "after" not in s.part({"text": "x", "after": "nobody"})["part"]
    assert s.part({"id": "sam", "gone": True})["op"] == "gone"
    assert s.hide("nothing") == []
    assert s.hide("What needs you") == [{"op": "hide", "id": "today"}] and not s.open


def test_only_the_newest_panels_are_kept():
    s = Sheets()
    for i in range(9):
        s.show(f"p{i}", str(i))
    assert list(s.open) == [f"p{i}" for i in range(3, 9)]


@pytest.mark.parametrize(
    "source, statement, reads",
    [
        ('{{4711, 4712}, {"Sam", "Bo, Inc"}}', "get {id, sender} of messages 1 thru 2 of inbox",
         "1. id: 4711 | sender: Sam\n2. id: 4712 | sender: Bo, Inc"),
        ("{{}, {}}", "get {id, sender} of (messages of inbox)", "(none)"),
        ('{{{"Dentist"}, {"Standup"}}, {{date "Tuesday"}, {missing value}}}', "get {summary, start date} of (every event of every calendar)",
         "1. summary: Dentist | start date: Tuesday\n2. summary: Standup | start date: none"),
        ('"Africa"', "get name of current track", "Africa"),
    ],
)  # fmt: skip
def test_what_an_app_answers_reads_as_rows(source, statement, reads):
    assert scripting.answer(source, statement) == reads


def test_find_hands_over_the_pages_and_not_the_small_models_words():
    cite = lambda url, text: {"type": "url_citation", "url_citation": {"url": url, "title": "T", "content": text}}  # noqa: E731
    notes = [cite("https://a.example", "£4.50 " * 900), cite("https://b.example", "open 8-4"), cite("x", "no address")]

    def reply(request):
        assert request.headers["authorization"] == "Bearer k" and b"cafes" in request.content
        return httpx.Response(200, json={"choices": [{"message": {"content": "It costs £9", "annotations": notes}}]})

    text = asyncio.run(lookup.find("cafes", "k", httpx.MockTransport(reply)))
    assert "£4.50" in text and "open 8-4" in text and "£9" not in text and len(text) < 7500
    with pytest.raises(ValueError, match="500"):
        asyncio.run(lookup.find("cafes", "secret-key", httpx.MockTransport(lambda r: httpx.Response(500))))
    with pytest.raises(ValueError):
        asyncio.run(lookup.find("cafes", None))


DRAWS = {**MAC, "capabilities": [*MAC["capabilities"], "sheets"]}


class Desk:
    """The Mac and the desktop app in one: runs lines, and keeps what it is told to draw."""

    asked, answers = [], False
    hangs = None  # the line it never answers

    def __init__(self, ws):
        self.ws, self.lines, self.drawn, self.said, self.tasks = ws, [], [], [], []

    async def until(self, ready):
        async with asyncio.timeout(8):
            while not ready():
                event = json.loads(await self.ws.recv())
                d = event["data"]
                match event["type"]:
                    case "computer.commands":
                        self.lines.append(d["cmds"][0]["line"])
                        if self.lines[-1] == self.hangs:
                            continue
                        ok = dict(
                            cmd_id=d["cmds"][0]["cmd_id"], at=1, ok=True, observed={"via": "script", "answer": ""}
                        )
                        await send(self.ws, "computer.command.results", results=[ok])
                    case "confirm.request":
                        self.asked.append(d["summary"])
                        await self.ws.send(
                            json.dumps(
                                {
                                    "type": "confirm.reply",
                                    "data": {"confirm_id": d["confirm_id"], "approved": self.answers},
                                }
                            )
                        )
                    case "sheet.update":
                        self.drawn.append(d)
                    case "say":
                        self.said.append((d["text"], len(self.drawn)))
                    case "task.updated":
                        self.tasks.append(d["state"])


async def hand(ws, **data):
    """What the desktop sends about a panel."""
    await ws.send(json.dumps({"type": "sheet.event", "data": data}))


def test_a_panel_from_request_to_press(monkeypatch):
    async def run():
        first = [
            'show reply "To Sam"',
            'say "He needs it by noon."',
            'part {"field":"draft","value":"Hi Sam"}',
            "part " + json.dumps({"id": "go", **SEND}),
            'done "Drafted it."',
        ]
        plan = lambda text: ['part {"id":"go","text":"Later"}', 'done "ok"'] if "is a button" in text else first  # noqa: E731
        async with session(monkeypatch, plan, DRAWS) as (ws, s, asked):
            s.confirmations = False
            await begin(ws, el(1, "Play"))
            desk = Desk(ws)
            await desk.until(lambda: "done" in desk.tasks)
            assert [d["op"] for d in desk.drawn] == ["show", "part", "part"]
            assert desk.said == [("He needs it by noon.", 1)]  # heard while the panel fills
            assert len(asked) == 1  # it is done: nobody looks at the screen for it
            press = dict(id="reply", kind="press", part="go", n=0, values={"draft": "Hi Sam, Friday works."})
            await hand(ws, **press)
            await desk.until(lambda: desk.drawn[-1]["op"] == "pressed")
            assert desk.drawn[-1]["ok"] and "Friday works." in desk.lines[-1]
            assert len(asked) == 1  # and no model for the button
            assert "Already done with its buttons: 'Send'" in s.sheets.describe()
            await hand(ws, **{**press, "n": 1})
            desk.tasks.clear()
            await desk.until(lambda: "done" in desk.tasks)
            assert "'Later'" in asked[1] and "Friday works." in asked[1]
            await hand(ws, id="reply", kind="closed")
            await hand(ws, id="reply", kind="press", part="go", n=0)  # already gone: nothing happens
            async with asyncio.timeout(3):
                while s.sheets.open:
                    await asyncio.sleep(0.01)

    asyncio.run(run())


def test_a_figure_that_counts_with_nothing_is_put_right(monkeypatch):
    async def run():
        first = [
            'show bill "Split the bill"',
            'part {"number":"=bill/n","before":"£"}',
            'part {"slider":"n","min":1,"max":9,"value":4}',
            'done "There you go."',
        ]
        fix = ['part {"slider":"bill","min":0,"max":500,"value":184}', 'done "There you go."']
        plan = lambda text: fix if "count with bill" in text else first  # noqa: E731
        async with session(monkeypatch, plan, DRAWS) as (ws, s, asked):
            await begin(ws, el(1, "Play"))
            desk = Desk(ws)
            await desk.until(lambda: "done" in desk.tasks)
            assert len(asked) == 2 and s.sheets.open["bill"].loose() == []

    asyncio.run(run())


@pytest.mark.parametrize("stopped", [False, True])
def test_a_button_pressed_before_the_turn_ends_waits_for_it(monkeypatch, stopped):
    async def run():
        lines = [
            'show reply "To Sam"',
            'part {"field":"draft","value":"Hi"}',
            "part " + json.dumps({"id": "go", **SEND}),
        ]
        async with session(monkeypatch, lambda _: [*lines, "press f5" if stopped else "wait 0.3"], DRAWS) as (ws, s, _):
            s.confirmations = False
            await begin(ws, el(1, "Play"))
            desk = Desk(ws)
            desk.hangs = "press f5" if stopped else None
            await desk.until(lambda: len(desk.drawn) == 3)
            await hand(ws, id="reply", kind="press", part="go", n=0)
            if stopped:
                await asyncio.sleep(0.1)
                await ws.send(json.dumps({"type": "stop", "data": {}}))
            await desk.until(lambda: desk.drawn[-1]["op"] == "pressed")
            assert desk.drawn[-1]["ok"] is not stopped
            assert any("Mail" in line for line in desk.lines) is not stopped  # never sent after a stop

    asyncio.run(run())


def test_opening_an_app_first_does_not_make_the_screen_the_judge(monkeypatch):
    async def run():
        lines = ['open "Mail"', 'show reply "To Sam"', 'part {"text":"He asks about Friday."}', 'done "Drafted."']
        async with session(monkeypatch, lambda _: lines, DRAWS) as (ws, s, asked):
            await begin(ws, el(1, "Play"))
            desk = Desk(ws)
            await desk.until(lambda: "done" in desk.tasks)
            assert len(asked) == 1

    asyncio.run(run())


def test_a_button_that_sends_asks_before_its_first_line(monkeypatch):
    """A no leaves no half-made message behind, and the question says whom it reaches."""
    lines = [
        'tell "Mail" to make new outgoing message with properties {subject:"Re: Friday?", content:"{draft}"}',
        'tell "Mail" to make new to recipient at end of to recipients of (first outgoing message whose subject is '
        '"Re: Friday?") with properties {address:"sam@example.com"}',
        'tell "Mail" to send (first outgoing message whose subject is "Re: Friday?")',
    ]

    async def run():
        button = {"id": "go", "buttons": [{"label": "Send", "do": lines}]}
        first = [
            'show reply "To Sam"',
            'part {"field":"draft","value":"Hi"}',
            "part " + json.dumps(button),
            'done "ok"',
        ]
        async with session(monkeypatch, lambda _: first, DRAWS) as (ws, s, _):
            await begin(ws, el(1, "Play"))
            desk = Desk(ws)
            await desk.until(lambda: "done" in desk.tasks)
            for yes in (False, True):
                before = len(desk.drawn)
                desk.asked, desk.answers = [], yes
                await hand(ws, id="reply", kind="press", part="go", n=0)
                await desk.until(lambda n=before: len(desk.drawn) > n)
                assert desk.asked == [lines[2] + ' [to "sam@example.com"]']  # once
                assert desk.drawn[-1]["ok"] is yes
                assert len([x for x in desk.lines if "Mail" in x]) == (3 if yes else 0)

    asyncio.run(run())


def test_whom_a_message_goes_to():
    made = 'make new to recipient with properties {address:"a@b.example"}'
    assert scripting.addresses(made) == ["a@b.example"]
    assert scripting.addresses('make new outgoing message with properties {content:"address:\\"x@y.example\\""}') == []


def test_a_draft_that_leaves_takes_its_send_button_along():
    s = Sheets()
    s.show("drafts", "Mails")
    s.part({"id": "a", "field": "theo", "value": "Hi Theo"})
    s.part({"id": "b", "field": "omar", "value": "Hi Omar"})
    send = [
        {"label": f"Send to {n}", "do": {"mail": {"to": c, "subject": "Tour", "text": "{%s}" % n}}}
        for n, c in (("theo", "c1"), ("omar", "c2"))
    ]
    s.part({"id": "x", "buttons": send})
    s.part({"id": "y", "buttons": send[:1]})
    s.part({"id": "a", "gone": True})
    events = s.idle(s.open["drafts"], "theo")
    assert [(e["op"], e["part"]["id"]) for e in events] == [("part", "x"), ("gone", "y")]
    assert [a["label"] for a in s.open["drafts"].parts["x"]["actions"]] == ["Send to omar"]
