"""`hold mouse` with no known start point: the planner is told, the task goes on."""

import asyncio

from test_conversation import take
from test_head_start import session
from test_held_back_lines import begin, by_turn
from test_late_lines import CAPS, el, shows
from test_server import until


def test_a_hold_with_no_start_point_does_not_end_the_task(monkeypatch):
    async def run():
        plan = by_turn(t1=["hold mouse left", "release mouse"], t2=["move 60 60"])
        async with session(monkeypatch, plan, {**CAPS, "platform": "macos"}) as (ws, s, asked):
            s.confirmations = False
            await begin(ws, el(1, "Canvas"))
            await until(ws, "computer.safety.finished")
            await shows(ws, 19, el(1, "Canvas"), color="gray")
            await take(ws, "move 60 60")

    asyncio.run(run())
