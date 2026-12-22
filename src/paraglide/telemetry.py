"""Local-only JSONL log of timings and events. Nothing ever leaves the machine.

One file per session under `runs/`. Each line is a JSON object with `t`
(session seconds), `type` and fields. Typed text is stored, so treat runs/ as
private. Frames are stored only with `log_frames`: the screenshot each model
call looked at, next to the log, for the newest KEEP_SESSIONS sessions.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from codecs import BOM_UTF8
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .clock import SessionClock


KEEP_SESSIONS = 20


def _tidy(d: Path) -> None:
    """Drop what `log_frames` kept (task-*) of all but the newest sessions."""
    logs = sorted(d.glob("task-*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in logs[KEEP_SESSIONS:]:
        for f in [*d.glob(f"{old.stem}.*.jpg"), old]:
            f.unlink(missing_ok=True)


class Telemetry:
    def __init__(
        self,
        runs_dir: str | Path,
        clock: SessionClock,
        session_id: str | None = None,
        enabled: bool = True,
        frames: bool = False,
    ):
        self.frames = frames
        self.clock = clock
        self.session_id = session_id or time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        self.enabled = enabled
        self.path: Path | None = None
        self._fh = None
        if enabled:
            d = Path(runs_dir)
            # Typed text lands here: a new runs dir and every log are owner-only.
            # An existing dir keeps the mode its owner gave it.
            d.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.path = d / f"{'task-' if frames else ''}{self.session_id}.jsonl"
            if not frames:
                self._open()

    def _open(self) -> None:
        fd = os.open(self.path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        self._fh = os.fdopen(fd, "a", encoding="utf-8")

    def event(self, type_: str, **fields: Any) -> None:
        if self.path is None:
            return
        rec = {"t": round(self.clock.now(), 4), "type": type_, **fields}
        try:
            if self._fh is None:
                if not self.frames:
                    return
                # Only now: an app that connects each time it is shown would
                # push the tasks out with empty sessions.
                _tidy(self.path.parent)
                self._open()
            self._fh.write(json.dumps(rec, default=str) + "\n")
            self._fh.flush()
        except OSError:
            if not self.frames:
                raise
            self.path = None  # a full disk must not end the task

    def frame(self, seq: int, jpeg: bytes) -> str | None:
        """Keep a screenshot; the name of its file, or None."""
        if not (self.frames and self.path):
            return None
        path = self.path.with_suffix(f".{seq}.jpg")
        try:
            with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "wb") as fh:
                fh.write(jpeg)
        except OSError:
            return None
        return path.name

    def close(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None
        self.frames = False


class RunRecordError(ValueError):
    def __init__(self, line: int, message: str, *, unterminated: bool = False) -> None:
        super().__init__(f"line {line}: {message}")
        self.unterminated = unterminated


def iter_run(path: str | Path) -> Iterator[dict[str, Any]]:
    """Read events in order, identifying a possibly interrupted final write."""
    path = Path(path)
    if path.exists() and not path.is_file():
        # A device such as /dev/zero, or a FIFO: reading it never ends, so it
        # is not a run log. Reported like any other unreadable record.
        raise RunRecordError(0, "not a regular file")
    with path.open("rb") as fh:
        for lineno, row in enumerate(fh, 1):
            # Windows PowerShell may prepend a BOM to the file, never to each record.
            if lineno == 1:
                row = row.removeprefix(BOM_UTF8)
            if not row.strip():
                continue
            unterminated = not row.endswith(b"\n")
            # Decode each record separately so a partial UTF-8 sequence at EOF
            # does not prevent earlier records from being read.
            try:
                line = row.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise RunRecordError(
                    lineno,
                    "invalid UTF-8",
                    unterminated=unterminated and exc.reason == "unexpected end of data",
                ) from None
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                raise RunRecordError(lineno, "invalid JSON record", unterminated=unterminated) from None
            if not isinstance(record, dict) or not isinstance(record.get("type"), str):
                raise RunRecordError(lineno, "expected an event object with a string type")
            yield record


def read_run(path: str | Path) -> list[dict[str, Any]]:
    return list(iter_run(path))
