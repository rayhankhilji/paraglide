"""A planner request sent before its turn begins.

Any chat model answers one request at a time, so the wait for its first words
is most of a turn. The brain asks early where it can already tell the next
question: while the user finishes a sentence, and while it waits to see
whether an action changed the screen. The turn takes the answer only when it
would have asked exactly the same thing; otherwise the request is dropped.
Nothing is parsed, checked or run before the turn takes it."""

from __future__ import annotations

import asyncio
import re
from typing import AsyncIterator, Sequence

from ..providers.base import Frame, Message, Provider

# Its own task being on the list by now does not change what was asked for.
_LISTED = re.compile(r"^Tasks:\n#\d+ \[active\] [^\n]*\n(?!#)", re.M)
_POINTER = re.compile(r'"pointer": \{[^{}]*\}(?:, )?|, "pointer": \{[^{}]*\}')


HAND_PX = 24  # a pointer that moved less than this still points at the same thing


def _question(messages: Sequence[Message]) -> tuple[list[tuple[str, str]], list[float]]:
    """The words, and apart from them where the pointer is ("click this")."""
    at = [float(n) for m in messages for p in _POINTER.findall(m.content) for n in re.findall(r"-?\d+(?:\.\d+)?", p)]
    return [(m.role, _LISTED.sub("", _POINTER.sub("", m.content))) for m in messages], at


def same_question(a: Sequence[Message], b: Sequence[Message]) -> bool:
    (words, at), (others, there) = _question(a), _question(b)
    return words == others and len(at) == len(there) and all(abs(x - y) <= HAND_PX for x, y in zip(at, there))


class HeadStart:
    def __init__(
        self,
        provider: Provider,
        messages: list[Message],
        images: Sequence[Frame],
        max_tokens: int,
        *,
        table,
        changes: int,
    ):
        self.provider = provider
        self.frame = images[-1]
        self.table = table
        self.changes = changes  # changed frames the ring had counted by then
        self.failed = False
        self._asked = list(messages)
        self._parts: asyncio.Queue = asyncio.Queue()
        self._task = asyncio.create_task(self._pump(messages, images, max_tokens))

    async def _pump(self, messages, images, max_tokens) -> None:
        stream = self.provider.stream(messages, images=images, max_tokens=max_tokens)
        try:
            async for chunk in stream:
                self._parts.put_nowait(chunk)
            self._parts.put_nowait(None)
        except Exception as exc:
            self.failed = True
            self._parts.put_nowait(exc)
        finally:
            if (close := getattr(stream, "aclose", None)) is not None:
                await close()

    def asked(self, messages: Sequence[Message]) -> bool:
        return not self.failed and same_question(messages, self._asked)

    async def stream(self) -> AsyncIterator[str]:
        try:
            while (part := await self._parts.get()) is not None:
                if isinstance(part, Exception):
                    raise part
                yield part
        finally:
            self.drop()

    def drop(self) -> None:
        self._task.cancel()
