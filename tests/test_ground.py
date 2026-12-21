"""Named-element commands (ground.py): exact matches only, never a guess, always through the gate."""

import asyncio

import pytest
from test_server import ack, client, send, until

from freefall.elements import ElementTable
from freefall.ground import lines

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
]


def table(**kw):
    els = {i: dict(role=r, x=0, y=0, w=10, h=10, **e) for i, (r, e) in enumerate(ELS, 1)}
    return ElementTable("t", 1, 100, 100, els, **kw)


@pytest.mark.parametrize(
    "text, want",
    [
        ("Click the Search button.", ["press #2"]),
        ("please tap on save as", ["press #3"]),
        ("press Home", ["press #6"]),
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
        ("press Home and then click Checkout", None),
        # Text that is described, not spelled.
        ("type a reply into the name field", None),
        ("type today's date into the name field", None),
        ("enter my email in the name field", None),
        ("enter his email in the name field", None),
        ("don't click Home", None),
        ("click Home if it is there", None),
        ("click Home twice", None),
    ],
)
def test_only_an_exact_unique_name_matches(text, want):
    assert lines(text, table()) == want


def test_an_incomplete_or_missing_table_matches_nothing():
    assert lines("press Home", None) is None
    assert lines("press Home", table(truncated=True)) is None


def element(n, role, title, y):
    return dict(n=n, role=role, title=title, x=8, y=y, w=40, h=20)


@pytest.mark.parametrize("title, asks", [("Search", False), ("Send", True)])
def test_a_named_press_uses_no_model_and_keeps_the_gate(monkeypatch, title, asks):
    from freefall.server import session as mod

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
