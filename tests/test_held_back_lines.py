"""Which lines are held back as a second send, how long a name is waited for,
and how often the next request starts over while the screen moves."""

import asyncio
import json
import time

import pytest

from paraglide import ground
from paraglide.decide.base import Question
from paraglide.decide.structured import _rows, answers
from test_brain import _live
from test_conversation import take
from test_head_start import asked_by_now, session
from test_late_lines import CAPS, el, shows, table
from test_server import ack, send, until


async def begin(ws, *els):
    await shows(ws, 18, *els)
    await asyncio.sleep(0.05)
    await send(ws, "input.text.append", text="have a look at it", join=True)


def by_turn(**plans):
    """t1=[...], t2=[...]: what the planner writes on each turn, the last one from then on."""

    def replies(text):
        turns = [int(k[1:]) for k in plans if f"Turn {k[1:]} of" in text]
        return plans[f"t{turns[0]}"] if turns else list(plans.values())[-1]

    return replies


def test_the_same_name_in_the_dialog_that_asks_is_pressed(monkeypatch):
    async def run():
        plan = by_turn(t1=["press #1"], t2=["press #5"], t3=['done "published"'])
        async with session(monkeypatch, plan, CAPS) as (ws, s, asked):
            s.confirmations = False
            await begin(ws, el(1, "Publish"))
            await take(ws, "press #1")
            await shows(ws, 19, el(5, "Publish", x=60), el(6, "Cancel", x=90), color="gray")
            await take(ws, "press #5")

    asyncio.run(run())


def test_the_same_search_on_another_site_is_no_second_send(monkeypatch):
    plan = ['type "iphone 16"', "press return", 'open "https://ebay.com"', 'type "iphone 16"', "press return"]

    async def run():
        replies = by_turn(t1=plan, t2=['done "x"'])
        async with session(monkeypatch, replies, CAPS) as (ws, s, asked):
            s.confirmations = False
            await begin(ws, el(1, "Search", "AXTextField"))
            for i, line in enumerate(plan):
                await take(ws, line)
                await shows(
                    ws, 19 + i, el(1, "Search", "AXTextField", value=f"v{i}"), color="gray" if i % 2 else "black"
                )

    asyncio.run(run())


def test_a_line_held_back_as_a_second_send_runs_when_written_again(monkeypatch):
    async def run():
        plan = by_turn(t1=["press #1"], t2=["press #1"], t3=["press #1"], t4=['done "x"'])
        async with session(monkeypatch, plan, CAPS, app_response_timeout_s=0.4) as (ws, s, asked):
            s.confirmations = False
            await begin(ws, el(1, "Send"), el(2, "Draft", x=60))
            await take(ws, "press #1")
            await take(ws, "press #1")
            assert "already sent" in asked[2] and len(asked) == 3

    asyncio.run(run())


@pytest.mark.parametrize("text, held", [("see you there", True), ("42", False)])
def test_a_line_that_ends_in_return_sends_too(monkeypatch, text, held):
    async def run():
        line = f'type "{text}\\n"'
        plan = by_turn(t1=[line, line], t2=['done "x"'])
        async with session(monkeypatch, plan, CAPS) as (ws, s, asked):
            s.confirmations = False
            await begin(ws, el(1, "Message", "AXTextArea"))
            await take(ws, line)
            await shows(ws, 19, el(1, "Message", "AXTextArea", value="a"), color="gray")
            cmd = (await until(ws, "computer.commands"))["cmds"][0]
            await ack(ws, cmd)
            assert cmd["line"] == ('done "x"' if held else line)

    asyncio.run(run())


def test_choosing_the_same_file_again_is_no_second_send(monkeypatch):
    plan = ['type "Budget"', "press #1", 'type "Budget"', "press #1"]

    async def run():
        async with session(monkeypatch, by_turn(t1=plan, t2=['done "x"']), CAPS) as (ws, s, asked):
            s.confirmations = False
            row = el(1, "notes", "AXRow")
            await begin(ws, row, el(2, "Name", "AXTextField"))
            for i, line in enumerate(plan):
                await take(ws, line)
                await shows(
                    ws, 19 + i, row, el(2, "Name", "AXTextField", value=f"v{i}"), color="gray" if i % 2 else "black"
                )

    asyncio.run(run())


def test_an_app_that_was_just_opened_gets_time_to_show(monkeypatch):
    monkeypatch.setattr("paraglide.brain.loop.REACTS_WITHIN_S", 0.2)

    async def run():
        plan = by_turn(t1=['open "Slack"', 'press "Search"'], t2=['done "x"'])
        async with session(monkeypatch, plan, CAPS) as (ws, s, asked):
            await begin(ws, el(1, "File"))
            await take(ws, 'open "Slack"')
            await asyncio.sleep(0.6)
            await shows(ws, 19, el(4, "Search"), color="gray")
            await take(ws, "press #4")

    asyncio.run(run())


def test_a_screen_that_never_rests_does_not_ask_again_and_again(monkeypatch):
    async def run():
        plan = by_turn(t1=["press #1"], t2=['say "hm"', "wait 100"])
        async with session(monkeypatch, plan, CAPS, slow=2.5) as (ws, s, asked):
            await begin(ws, el(1, "Record"), el(2, "Level", x=60))
            await take(ws, "press #1")
            for i in range(14):
                await shows(ws, 19 + i, el(1, "Stop"), el(2, f"Level {i}", x=60), color="gray" if i % 2 else "black")
                await asyncio.sleep(0.1)
            assert len(asked) <= 5  # turn 1, then turn 2 at the change, twice more, and at rest

    asyncio.run(run())


def test_typing_into_a_cell_waits_for_no_box(monkeypatch):
    plan = ["press #1", 'type "5"', "press #2", 'type "6"']

    async def run():
        async with session(monkeypatch, by_turn(t1=plan, t2=['done "x"']), CAPS) as (ws, s, asked):
            cells = el(1, "A1", "AXCell"), el(2, "A2", "AXCell", x=60)
            await begin(ws, *cells)
            await asked_by_now(asked, 1)
            begun = time.monotonic()
            for i, line in enumerate(plan):
                await take(ws, line)
                await shows(ws, 19 + i, *cells, color="gray" if i % 2 else "black")
            assert time.monotonic() - begun < 0.9

    asyncio.run(run())


def test_a_second_look_without_an_answer_leaves_the_first_one():
    brain, *_ = _live(['done "a"\n', 'press a\ndone "b"\n'], max_turns=10)
    looks = []

    class No:
        probability, backend, latency_ms = 0.1, "x", 1

    async def decide(questions, **more):
        looks.append(1)
        brain.ring.changes += 1
        return [No()] if len(looks) == 1 else None

    brain._decide = decide
    assert asyncio.run(brain.run("t")).turns > 1


def test_fields_are_found_by_name_on_windows_and_linux():
    t = table(el(1, "Message", "field"), el(2, "Send", "button"), el(3, "City", "combobox"), el(4, "Send", "text"))
    assert ground.find(t, "Message", field=True) == [1] and ground.find(t, "City", field=True) == [3]
    assert ground.find(t, "Send") == [2]


def test_a_loose_quote_in_the_reason_does_not_lose_the_verdict():
    raw = '{"answers":[{"name":"d","type":"predicate","why":"it says "Sent" now","probability":0.9}]}'
    with pytest.raises(ValueError):
        json.loads(raw)
    got = answers([Question("d", "predicate", "is it done")], _rows(raw), "b", 0.0)
    assert got[0].probability == 0.9
    with pytest.raises(ValueError):
        _rows('{"answers":[{"name":"d",')
