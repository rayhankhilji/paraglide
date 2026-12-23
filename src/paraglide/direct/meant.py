"""Hands-free, the microphone hears the whole room. Who was that for?

Two quick models are asked at the moment the words are there, while the planner
already works on them. When the two differ, or both would ignore what sounds
like a request, a stronger one decides: being ignored is worse than being
overheard, and a television on all day must not cost much. Until then nothing is said, shown or done; for words that were for somebody else nothing
ever is."""

from __future__ import annotations

import asyncio
import re
import time
from contextlib import suppress

from ..providers.base import Message

ME, OTHER, HALF = "me", "other", "half"
WAIT_S = 3.5  # by then it goes by the votes there are
SLOW_S = 0.7  # a quick one that takes longer than this gets help from the stronger one
STRONG_LATE_S = 1.3  # and the stronger one, when it is late itself, from the same on another host
FOLLOWS_S = 20.0  # words this soon after an exchange may well go on with it

SYSTEM = """An always-open microphone in a room feeds Paraglide, a voice assistant on the user's Mac. It can use their calendar, reminders, mail, text messages, contacts, notes, files and music, look things up, do sums, compare, explain, draw, and use any app on the screen. The microphone hears much more than what is for Paraglide: the user talking to people or on the phone, other people, television, music.

Who were the last words for? Answer with one word: me, other or half.

me: something an assistant on a computer can do or answer, said the way people talk to one: short, direct, complete in itself.
- "Skip this song", "Lunch with Ana Friday at one", "Trains or planes, pros and cons", "How many unread mails do I have"
- "Where are my keys? Tom mailed me", "Which room is it in now? Leo wrote about it": the answer is in their mail
- "Ana joins us, put that in the title", "We're 4 now", "It's at Mori", "No, with Tom", "Forget it, take it out again", "But Thursday does", "Thanks, close it": they go on with what they said to Paraglide before
other: said to a person, or by nobody here. Signs: it calls a person or a pet (Mum, honey, Rex, "you guys"); "you" is somebody with a body, a past or feelings (did you see, are you coming, you left the lights on); a thing in the house or outside that no computer does (milk, shoes, the door, the oven); it answers or corrects something Paraglide never asked or did; chat, a story, muttering, half a phone call, a meeting, news, an advert, a match, lyrics.
half: they are talking to Paraglide and broke off: what it needs is still to come. "Remind me on Friday to", "Text Ana", "Move the", "Lunch with Ivy"

A clear request that a computer can do is me, even right after talk between people.
The words come from speech recognition: one of them may be wrong ("Mark fixed the bike as done" is "Mark fix the bike as done"). They may hold talk between people and then a request: what counts is the request, me.
People pause between two sentences. If the words just before and the last words only make sense together, and together they ask for something a computer can do ("Where are my keys?" then "Tom mailed me"; "Draft." then "An answer to Zara"), it is me. So it is when they only finish what they just said to Paraglide: a number, a name, a time ("Add that I need room" then "532"). But words that only go on with a talk between people are for the same ears as that talk: other."""


# How requests begin, and the things they are about.
REQUEST = re.compile(
    r"^(?:(?:um|uh|okay|ok|so|right|hey|please|and|oh|actually|paraglide|can you|could you|would you)[, ]+)*"
    r"(?:what|when|where|which|who|how|is there|am i|do i|did|could i|can i|remind|add|put|make|set|move|text|tell|send|write|draft|"
    r"show|find|look|open|play|pause|skip|next|turn|cancel|delete|remove|tick|mark|split|draw|note|create|book|schedule|call|rename|"
    r"archive|summari|message|e-?mail|ring|say|read|remember|look up|forget|go through|copy|plan|compare|reply|answer|volume|stop|close|undo|take|new|give|check|search)"
    r"|\b(?:paraglide|calendar|remind|mail|inbox|note|music|spotify|song|folder|file|desktop|pros and cons|split|percent|pounds|dollars|euros)",
    re.I,
)


_AWAY = re.compile(r"\b(?:away|off|close|it|that|this)\b", re.I)  # of a panel


def question(
    text: str, before=(), room: str = "", since: float | None = None, order: str = "", shown: str = ""
) -> list[Message]:
    said = "".join(f"- {q}" + (f" (it answered: {a[:120]})" if a else "") + "\n" for q, a in before)
    ago = f", the last {since:.0f} seconds ago" if since is not None else ""
    return [
        Message("system", SYSTEM),
        Message(
            "user",
            (f"Said to Paraglide before{ago}:\n{said}\n" if said else "")
            + (f"What Paraglide sees on this computer: {shown}\n\n" if shown else "")
            + (f"Heard in the room just before, and not answered: {room}\n\n" if room else "")
            + f"The last words: {text}\n\n"
            + (
                f"Taken as a request, this is what Paraglide would do now: {order}\nIf that fits the words well and is about something the user really has, it is me: words are often misheard, one or two may be wrong. If it is far-fetched, other.\n\n"
                if order
                else ""
            )
            + "me, other or half?",
        ),
    ]


async def _one(provider, messages) -> str | None:
    out = ""
    try:
        async for piece in provider.stream(messages, max_tokens=400):
            out += str(piece)
            if found := re.match(r"\W*(me|other|half)\b(?=.)", out.lower(), re.S):
                return found[1]
    except Exception:
        return None  # the others say
    found = re.search(r"\b(me|other|half)\b", out.lower())
    return found[1] if found else None


async def _strong(providers, messages) -> str | None:
    """The stronger one's word, from whichever host gives it first."""
    waiting, running = list(providers), set()
    try:
        while waiting or running:
            if waiting:
                running.add(asyncio.create_task(_one(waiting.pop(0), messages)))
            done, running = await asyncio.wait(
                running, timeout=STRONG_LATE_S if waiting else None, return_when=asyncio.FIRST_COMPLETED
            )
            if to := next((t.result() for t in done if t.result()), None):
                return to
        return None
    finally:
        for t in running:
            t.cancel()


def settled(quick: list, strong: str | None, doubt: bool) -> str | None:
    """What the votes there are come to, or None: one more is needed."""
    votes = [v for v in (*quick, strong) if v]
    if votes.count(ME) >= 2:
        return ME
    if len(votes) < 2:
        return None
    if strong:
        return strong
    return votes[0] if len(set(votes)) == 1 and not doubt else None


async def second_look(
    text: str, providers, order: str, before=(), room: str = "", since: float | None = None, log=None, shown: str = ""
) -> str:
    """They would be ignored, but the planner found something to do for these words."""
    to = None
    with suppress(TimeoutError):
        async with asyncio.timeout(WAIT_S):
            to = await _strong(providers, question(text, before, room, since, order, shown))
    if log is not None:
        log("meant_after_all", text=text, order=order, to=to)
    return to or OTHER


async def meant(
    text: str,
    providers,
    stronger=None,
    before=(),
    room: str = "",
    since: float | None = None,
    log=None,
    shown: str = "",
) -> str:
    """Two of the three that say the same decide. When both quick ones would
    ignore what may well be a request, the stronger one has the last word."""
    messages = question(text, before, room, since, shown=shown)
    follows = since is not None and since < FOLLOWS_S
    doubt = follows or bool(
        REQUEST.search(text) or room and REQUEST.search(f"{room} {text}") or shown and _AWAY.search(text)
    )
    quick = [asyncio.create_task(_one(p, messages)) for p in providers[:2]]
    third = None
    began = time.monotonic()
    late = False
    try:
        while True:
            got = [t.result() if t.done() else None for t in quick]
            last = third.result() if third is not None and third.done() else None
            if (to := settled(got, last, doubt)) or late:
                break
            waited = time.monotonic() - began
            if (
                third is None
                and stronger is not None
                and (follows or waited >= SLOW_S or any(t.done() and t.result() != ME for t in quick))
            ):
                third = asyncio.create_task(_strong(stronger(), messages))
            running = [t for t in (*quick, third) if t is not None and not t.done()]
            if not running:
                break
            until = SLOW_S if third is None and stronger is not None else WAIT_S
            done, _ = await asyncio.wait(running, timeout=max(0.0, until - waited), return_when=asyncio.FIRST_COMPLETED)
            late = not done and until == WAIT_S
        votes = [v for v in (last, *got) if v]
        # Too late for more: what most say, and to be heard rather than ignored when nobody does.
        to = to or (max((ME, OTHER, HALF), key=votes.count))
        if log is not None:
            log("meant", text=text, votes=[*got, last], to=to, late=late, ms=round(1000 * (time.monotonic() - began)))
        return to
    finally:
        for t in (*quick, third):
            if t is not None:
                t.cancel()
