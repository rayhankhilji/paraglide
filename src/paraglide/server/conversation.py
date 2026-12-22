"""What was asked and answered, apart from the connection it was said over.

A task that ends on a question waits here with everything said and done so
far; the user's answer goes on with it. The app's overlay disconnects each
time it is put away, so with `keep_conversation` this outlives a session.
In memory; on disk only as part of a session log the user turned on.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..direct.known import Known
from ..sheets import Sheets

WAITING_TTL_S = 15 * 60


@dataclass
class Waiting:
    """A task that ended on a question to the user."""

    task_id: int
    title: str
    mode: str
    user: bool  # the user started it (typed or spoken)
    dialogue: list[tuple[str, str]]
    confirmed: list[str]
    notes: list[str]
    since: float = field(default_factory=time.monotonic)
    pointer: bool = False  # the question: may it use the real pointer (Drive) for this


@dataclass
class Conversation:
    # Acting modes: earlier tasks and how they ended, oldest first:
    # (time.monotonic, mode, request, result, from_user).
    history: list[tuple[float, str, str, str, bool]] = field(default_factory=list)
    sheets: Sheets = field(default_factory=Sheets)  # the panels on the user's screen, and what their buttons do
    known: Known = field(default_factory=Known)  # their own things, as last read (direct/known.py)
    _waiting: Waiting | None = None

    @property
    def waiting(self) -> Waiting | None:
        if self._waiting is not None and time.monotonic() - self._waiting.since > WAITING_TTL_S:
            self._waiting = None
        return self._waiting

    @waiting.setter
    def waiting(self, w: Waiting | None) -> None:
        self._waiting = w

    def clear(self) -> None:
        self.history.clear()
        self._waiting = None
