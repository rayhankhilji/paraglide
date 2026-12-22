"""What a recorded task reads like (story.py), and what is kept of it."""

import asyncio

from paraglide.clock import SessionClock
from paraglide.story import main, tell
from paraglide.telemetry import KEEP_SESSIONS, Telemetry
from test_conversation import ended, take
from test_head_start import session
from test_server import send


def test_a_task_tells_what_was_asked_seen_written_and_done(monkeypatch, tmp_path):
    monkeypatch.setenv("PARAGLIDE_LOG_SESSIONS", "1")

    async def run():
        async with session(monkeypatch, lambda _: ["press escape", 'done "closed"']) as (ws, s, _):
            s.telemetry = Telemetry(tmp_path, s.clock, session_id="one", frames=True)
            s.cfg.log_frames = True
            await send(ws, "input.text.append", text="close this", join=True)
            await take(ws, "press escape")
            await take(ws, 'done "closed"')
            await ended(ws)

    asyncio.run(run())
    text = tell(tmp_path)
    for part in (
        "close this  (drive)",
        "TURN 1:",
        "task-one.17.jpg",
        "> press escape",
        "1.1 press escape",
        "ENDED done",
        "TIME",
    ):
        assert part in text, part
    assert (tmp_path / "task-one.17.jpg").read_bytes().startswith(b"\xff\xd8")
    assert (tmp_path / "task-one.17.jpg").stat().st_mode & 0o077 == 0
    assert "test-key" not in text


def test_only_the_newest_sessions_and_tasks_are_kept_and_told(tmp_path, capsys):
    assert main([str(tmp_path)]) == 1 and "Nothing recorded" in capsys.readouterr().out
    for i in range(KEEP_SESSIONS + 3):
        t = Telemetry(tmp_path, SessionClock(), session_id=f"s{i:02}", frames=True)
        t.event("task_start", text=f"task {i}", mode="drive")
        t.frame(1, b"\xff\xd8")
        t.close()
    assert len(list(tmp_path.glob("*.jsonl"))) <= KEEP_SESSIONS + 1
    assert len(list(tmp_path.glob("*.jpg"))) <= KEEP_SESSIONS + 1
    assert tell(tmp_path, 2).count("(drive)") == 2


def test_without_log_frames_no_screenshot_is_kept(tmp_path):
    t = Telemetry(tmp_path, SessionClock())
    assert t.frame(1, b"x") is None and not list(tmp_path.glob("*.jpg"))


def test_a_connection_without_a_task_and_a_full_disk_leave_no_trace(tmp_path, monkeypatch):
    Telemetry(tmp_path, SessionClock(), frames=True).close()
    assert not list(tmp_path.iterdir())  # it would push a real one out
    t = Telemetry(tmp_path, SessionClock(), frames=True)

    def full(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("os.open", full)
    t.event("task_start")
    assert t.frame(1, b"x") is None
