"""Named-element commands (ground.py): exact matches only, never a guess, always through the gate."""

import asyncio

import pytest
from test_server import ack, client, frame, send, until

from paraglide.elements import ElementTable
from paraglide.ground import lines

ELS = [
    ("AXTextField", dict(placeholder="Search")),
    ("AXButton", dict(title="Search")),
    ("AXButton", dict(title="Save As…")),
    ("AXButton", dict(title="OK")),
    ("AXButton", dict(title="OK", layer="sheet")),
    ("AXLink", dict(title="Home")),
    ("AXButton", dict(title="Publish", enabled=False)),
    ("AXTextField", dict(label="Name")),
    ("AXStaticText", dict(title="Total")),
    ("AXButton", dict(title="Delete")),
    ("AXTab", dict(title="Close")),
    ("AXButton", dict(title="Close Tab")),
    ("AXTextField", dict(label="Check")),
    ("AXTextField", dict(label="Check box")),
    ("AXRow", dict(title="Inbox")),
    ("AXButton", dict(title="Inbox")),
    ("AXTextField", dict(label="Phone")),
    ("AXStaticText", dict(title="Phone")),
    ("AXTextField", dict(label="Link")),
    ("AXTextField", dict(label="Link text")),
    ("AXButton", dict(title="On Hold")),
    ("AXButton", dict(title="Hold")),
    ("AXButton", dict(title="On Air")),
    ("AXButton", dict(title="The Times")),
    ("AXButton", dict(title="Times")),
    ("AXButton", dict(title="New Tab")),
]


def table(**kw):
    els = {i: dict(role=r, x=0, y=0, w=10, h=10, **e) for i, (r, e) in enumerate(ELS, 1)}
    return ElementTable("t", 1, 100, 100, els, **kw)


@pytest.mark.parametrize(
    "text, want",
    [
        ("Click the Search button.", ["press #2"]),
        ("please tap on save as", ["press #3"]),
        ("click Home", ["press #6"]),
        ("click the home link", ["press #6"]),
        ("Type Jev into the search field, then press the Search button.", ['type #1 "Jev"', "press #2"]),
        ('type "today\'s date" into Name', ['type #8 "today\'s date"']),
        # Never a guess: ties, disabled, unknown, not a control.
        ("click Search", None),
        ("click OK", None),
        ("click publish", None),
        ("click Checkout", None),
        ("click Total", None),
        # One unknown clause sends the whole request to the model.
        ("click the search button then tell me what it says", None),
        ("click Home and then click Checkout", None),
        # A key's name is the key, whatever button has it.
        ("press Home", None),
        ("hit delete", None),
        ("type Jev into the search field then press delete", None),
        # The kind word may be the end of a name.
        ("click close tab", None),
        ("type 42 in check box", None),
        ("click new tab", ["press #26"]),
        # Nor a word before or after it swallowed: which of the two is a guess.
        ("type Docs into the link text field", None),
        ("type Docs into the link", ['type #19 "Docs"']),
        ("click On Hold", None),
        ("click on air", ["press #23"]),
        ("click The Times", None),
        # Another role with the name is a tie, a caption next to its field is not.
        ("click Inbox", None),
        ("type 42 in the phone field", ['type #17 "42"']),
        # Text that is described, not spelled.
        ("type a reply into the name field", None),
        ("type today's date into the name field", None),
        ("enter my email in the name field", None),
        ("enter his email in the name field", None),
        ("type in Jev into the search field", None),
        ("type hello and press enter in the search field", None),
        ("type hello in capital letters in the search field", None),
        ("type Jev instead of Sam in the name field", None),
        ("type nothing in the name field", None),
        ("type me a poem in the name field", None),
        ("type what I copied into the name field", None),
        ("type username in the name field", None),
        ("type This into name", None),
        ("Type Nothing into Name", None),
        ("type Enter in the name field", None),
        ("type 42, in Name", ['type #8 "42"']),
        ('type "a  b" into Name', None),
        ('type "a" and "b" into the name field', None),
        ('type "hello there" into the name field', ['type #8 "hello there"']),
        ("don't click Home", None),
        ("click Home if it is there", None),
        ("click Home twice", None),
    ],
)
def test_only_an_exact_unique_name_matches(text, want):
    assert lines(text, table()) == want


def test_an_incomplete_or_missing_table_matches_nothing():
    assert lines("click Home", None) is None
    assert lines("click Home", table(truncated=True)) is None


def element(n, role, title, y):
    return dict(n=n, role=role, title=title, x=8, y=y, w=40, h=20)


@pytest.mark.parametrize("title, asks", [("Search", False), ("Send", True)])
def test_a_named_press_uses_no_model_and_keeps_the_gate(monkeypatch, title, asks):
    from paraglide.server import session as mod

    def no_model(*a, **k):
        raise AssertionError("a named element must not build a planner")

    monkeypatch.setattr(mod, "get_provider", no_model)

    async def run():
        async with client(mode="background", target_app="Fixture", capture_mode="app") as (ws, s):
            await send(
                ws,
                "ax.elements",
                table="t1",
                frame_seq=17,
                frame=[128, 96],
                elements=[element(1, "AXButton", title, 10)],
            )
            await asyncio.sleep(0.05)
            await send(ws, "input.text.append", text=f"click the {title} button")
            if asks:
                c = await until(ws, "confirm.request")
                await send(ws, "confirm.reply", confirm_id=c["confirm_id"], approved=False)
                await until(ws, "task.updated", state="stopped")
            else:
                c = (await until(ws, "computer.commands"))["cmds"][0]
                assert c["line"].startswith("press #1")
                await ack(ws, c)
                await until(ws, "task.updated", state="done")

    asyncio.run(run())


APP = dict(mode="background", target_app="Fixture", capture_mode="app")


async def show(ws, table, seq, *elements):
    await send(ws, "ax.elements", table=table, frame_seq=seq, frame=[128, 96], elements=list(elements))
    await asyncio.sleep(0.05)


def test_a_table_that_renumbers_never_moves_the_press():
    """The number is read from the table the press is sent on: an older one can press Archive for "click Reply"."""

    async def run():
        async with client(**APP) as (ws, _):
            await show(ws, "t1", 17, element(1, "AXButton", "Archive", 10), element(2, "AXButton", "Details", 40))
            await ws.send(frame(18, "red"))
            await asyncio.sleep(0.02)
            await send(ws, "input.text.append", text="click Details")
            await asyncio.sleep(0.05)
            await ws.send(frame(19, "blue"))
            await send(ws, "ax.elements", table="t1", frame_seq=18, frame=[128, 96], unchanged=True)
            await asyncio.sleep(0.05)
            new = [element(1, "AXButton", "Banner", 0), element(2, "AXButton", "Archive", 20)]
            await show(ws, "t2", 19, *new, element(3, "AXButton", "Details", 50))
            c = (await until(ws, "computer.commands"))["cmds"][0]
            assert (c["element"]["table"], c["element"]["n"]) in {("t1", 2), ("t2", 3)}, c
            await ack(ws, c)

    asyncio.run(run())


def test_the_second_step_is_matched_and_gated_on_the_new_screen():
    async def run():
        async with client(**APP) as (ws, _):
            await show(ws, "t1", 17, element(1, "AXButton", "Next", 10), element(2, "AXButton", "Accept", 40))
            await send(ws, "input.text.append", text="click Next then click Accept")
            c = (await until(ws, "computer.commands"))["cmds"][0]
            await ws.send(frame(18, "red"))
            dialog = element(5, "AXButton", "Accept", 40) | {"dialog": "Send payment of $900?"}
            await show(ws, "t2", 18, dialog)
            await ack(ws, c)
            ask = await until(ws, "confirm.request")
            await send(ws, "confirm.reply", confirm_id=ask["confirm_id"], approved=False)
            await until(ws, "task.updated", state="stopped")

    asyncio.run(run())


def test_a_name_that_is_no_longer_unique_goes_to_the_planner(monkeypatch):
    async def run():
        async with client(**APP) as (ws, s):
            await show(ws, "t1", 17, element(1, "AXButton", "Archive", 10))
            planned = asyncio.Event()

            async def plan(b, t, routine=None):
                planned.set()

            monkeypatch.setattr(s, "plan", plan)
            monkeypatch.setattr(s, "scripted_ok", lambda mode: True)
            await ws.send(frame(18, "red"))
            await asyncio.sleep(0.02)
            await send(ws, "input.text.append", text="click Archive")
            await show(ws, "t2", 18, element(1, "AXButton", "Archive", 10), element(2, "AXButton", "Archive", 40))
            async with asyncio.timeout(3):
                await planned.wait()

    asyncio.run(run())


TWO = (element(1, "AXTextField", "Name", 10), element(2, "AXButton", "Next", 40))


def test_a_step_that_changed_nothing_stops_the_ones_after_it():
    async def run():
        async with client(**APP) as (ws, _):
            await show(ws, "t1", 17, *TWO)
            await send(ws, "input.text.append", text="type Jev into Name then click Next")
            c = (await until(ws, "computer.commands"))["cmds"][0]
            await ack(ws, c)
            await ws.send(frame(18))
            await send(ws, "ax.elements", table="t1", frame_seq=18, frame=[128, 96], unchanged=True)
            assert "changed nothing" in (await until(ws, "error"))["message"]
            await until(ws, "task.updated", state="stopped")

    asyncio.run(run())


def test_a_later_step_is_never_matched_on_the_old_screens_table():
    async def run():
        async with client(**APP) as (ws, _):
            await show(ws, "t1", 17, *TWO, element(3, "AXButton", "Accept", 70))
            await send(ws, "input.text.append", text="click Next then click Accept")
            c = (await until(ws, "computer.commands"))["cmds"][0]
            await ack(ws, c)
            await asyncio.sleep(0.05)
            await ws.send(frame(18, "red"))
            assert "Stopped before" in (await until(ws, "error"))["message"]

    asyncio.run(run())
