"""What a session remembers is bounded: it can stay open for weeks."""

import asyncio
import json

from test_server import ack, client, send

from paraglide.live.agent import REFS_KEPT, LiveAgent, LiveMetrics
from paraglide.server import session as session_mod
from paraglide.tasks import TaskStore


def test_finished_tasks_are_forgotten_and_ids_never_return(monkeypatch):
    monkeypatch.setattr(session_mod, "DONE_TASKS_KEPT", 5)

    async def run():
        async with client() as (ws, s):
            for i in range(12):
                await send(ws, "input.text.append", text=f"job {i}")
                async with asyncio.timeout(5):
                    while True:
                        e = json.loads(await ws.recv())
                        if e["type"] == "computer.commands":
                            for c in e["data"]["cmds"]:
                                await ack(ws, c)
                        if e["type"] == "task.updated" and e["data"]["state"] in ("done", "stopped"):
                            break
                    await s.job
                s.ring.push(s.ring.newest(), seq=100 + i)
            kept = [t.id for t in s.tasks.list()]
            assert len(kept) == 5 and kept == sorted(kept)
            for ids in (s._published_tasks, s.user_tasks):
                assert set(ids) == set(kept)
            for name in ("notes", "history"):
                rows = s.tasks.db.execute(f"SELECT DISTINCT task_id FROM {name}")
                assert {r[0] for r in rows} <= {*kept, None}

    asyncio.run(run())


def test_live_refs_are_bounded_and_never_renumbered():
    agent = LiveAgent.__new__(LiveAgent)
    agent.refs, agent._ref_count = {}, 0
    names = [LiveAgent._ref(agent, object()) for _ in range(REFS_KEPT * 3)]
    assert len(agent.refs) == REFS_KEPT and len(set(names)) == len(names)
    assert names[-1] in agent.refs and names[0] not in agent.refs


def test_live_metrics_are_bounded():
    assert all(d.maxlen for d in (LiveMetrics().tool_calls, LiveMetrics().errors))


def test_a_task_is_kept_by_when_it_finished_not_when_it_was_added():
    s = TaskStore()
    first, *rest = [s.add(f"q{i}") for i in range(4)]
    for t in rest:
        s.done(t.id)
    s.done(first.id)
    s.prune(2)
    assert s.get(first.id) is not None and len(s.list()) == 2
