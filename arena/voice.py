"""The same pretend Macs, by voice: real speech in, real speech out, in real time.

Every request is spoken by a synthetic person, over room noise when asked,
into the desktop app's own ears (ear.mjs). Between requests people talk to
each other, and some users talk over Paraglide while it still speaks. What
counts is what a user would notice: the right thing done, nothing done or said
for words that were not for it, and how long the silence lasts after they stop.
"""

from __future__ import annotations

import array
import asyncio
import hashlib
import json
import math
import os
import random
import re
import time

import httpx
from run import HERE, Session

VOICES = [("elevenlabs/eleven-flash-v2.5", v) for v in ("adam", "alice", "george", "bella", "bill")] + [("inworld/inworld-tts-2-flash", v) for v in ("Aanya", "Abby", "Ada", "Aarav")] + [("speechify/simba-3.5", v) for v in ("alfonso", "alicia", "alton")]  # fmt: skip
CACHE = os.environ.get("ARENA_VOICES", os.path.join(HERE, "voices"))
ASIDES = [
    "Did you see the match last night? I couldn't believe that second goal.",
    "Mum, I'll be there around six, don't start without me.",
    "No, the blue one. Next to the door, on the left.",
    "And now the weather. Rain moves in from the west overnight, with strong winds along the coast.",
    "Honey, can you pick up some milk on the way home?",
    "Yeah, I know, he said the same thing to me yesterday.",
    "Could you pass me the salt, please?",
    "Haha, no way. And what did she say then?",
    "The minister said on Monday that talks would continue through the summer.",
    "Sit down, Rex. Sit. Good boy.",
    "I think we should repaint the kitchen, honestly. The yellow is driving me mad.",
    "Hello? Yes, this is he. No, I'm not interested, thank you. Bye.",
    "Get up to fifty percent off all sofas this weekend only. Visit your nearest store today.",
    "Kids, shoes on please, we're leaving in five minutes.",
    "So then we drove all the way back, and the shop was closed.",
    "You left the lights on in the bathroom again.",
    "What do you want for dinner tonight, pasta or soup?",
    "I'm telling you, the traffic was unbelievable this morning.",
]
_client = None
_gate = asyncio.Semaphore(8)


_UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def in_words(n: int) -> str:
    if n < 20:
        return _UNITS[n]
    if n < 100:
        return _TENS[n // 10] + (f"-{_UNITS[n % 10]}" if n % 10 else "")
    if n < 1000:
        return f"{_UNITS[n // 100]} hundred" + (f" and {in_words(n % 100)}" if n % 100 else "")
    return f"{in_words(n // 1000)} thousand" + (
        f" {'and ' if n % 1000 < 100 else ''}{in_words(n % 1000)}" if n % 1000 else ""
    )


def aloud(text: str) -> str:
    """Numbers as people say them. A voice engine reads "110" as "one and ten" now and then."""
    text = re.sub(
        r"\b((?:room|code is|scan|INV-?) ?)(\d{2,6})\b",
        lambda m: m[1] + " ".join(_UNITS[int(c)] for c in m[2]),
        text,
        flags=re.I,
    )
    return re.sub(r"(?<![\d:.,])\b(\d{1,5})\b(?![:.,]?\d|st|nd|rd|th|%|am|pm)", lambda m: in_words(int(m[1])), text)


async def sound(text: str, voice) -> str:
    """A file with that sentence in that voice, 24 kHz, made once."""
    global _client
    text = aloud(text)
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, hashlib.sha1("|".join((*voice, text)).encode()).hexdigest() + ".pcm")
    if not os.path.exists(path):
        _client = _client or httpx.AsyncClient(timeout=40)
        async with _gate:
            for n in range(4):
                r = await _client.post(
                    "https://openrouter.ai/api/v1/audio/speech",
                    headers={"authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]},
                    json=dict(model=voice[0], input=text, voice=voice[1], response_format="pcm"),
                )
                if r.status_code == 200 and len(r.content) > 4000:
                    break
                await asyncio.sleep(1 + n)
            else:
                raise RuntimeError(f"no voice for the user: {r.status_code} {r.text[:120]}")
        with open(path + ".new", "wb") as f:
            f.write(r.content)
        os.replace(path + ".new", path)
    return path


def room(seed: int, level: float) -> str:
    """Twenty seconds of a room: a low hum, hiss, now and then a clatter."""
    path = os.path.join(CACHE, f"room-{seed}-{level}.pcm")
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        r, low, out = random.Random(seed), 0.0, array.array("h")
        clatter = 0.0
        for i in range(24000 * 20):
            low = 0.97 * low + r.gauss(0, 1) * 0.12
            clatter = 1.0 if r.random() < 1 / 60000 else clatter * 0.9985
            out.append(
                int(
                    max(
                        -1,
                        min(
                            1,
                            level
                            * (low + 0.25 * r.gauss(0, 1) + 0.3 * math.sin(i / 38.2) + 1.6 * clatter * r.gauss(0, 1)),
                        ),
                    )
                    * 32767
                )
            )
        with open(path, "wb") as f:
            f.write(out.tobytes())
    return path


class Spoken(Session):
    def __init__(self, port, world, task, seed="0", noise=0.0, asides=0.3, over=0.2, talk=None):
        super().__init__(port, world, task)
        self.r = random.Random(f"voice {seed}")
        self.voice, self.other = self.r.sample(VOICES, 2)
        self.noise, self.asides, self.over = noise, asides, over
        self.talk = talk or ASIDES
        self.spoke = asyncio.Event()  # Paraglide is silent
        self.spoke.set()
        self.ends = self.first = self.hushed = self.begins = None
        self.queue = 0  # sentences it still has to say
        self.asks, self.waits = [], []
        self.idle = time.monotonic()
        self.node = None

    async def tell(self, **o):
        self.node.stdin.write((json.dumps(o) + "\n").encode())
        await self.node.stdin.drain()

    async def ears(self):
        async for raw in self.node.stdout:
            m = json.loads(raw)
            now = time.monotonic()
            if "draft" in m:
                await self.send("input.text.append", text=m["draft"], draft=True)
            elif "ask" in m:
                self.asks.append(m["ask"])
                self.unheard = False
                self.log.append((self.at(), "HEARD", m["ask"]))
                self.busy = True
                self.end = None
                self.ended.clear()
                await self.tell(state=dict(working=True))
                await self.send("input.text.append", text=m["ask"], join=True)
            elif "order" in m:
                self.unheard = False
                self.log.append((self.at(), "ORDER", m["order"]))
            elif "begins" in m:
                self.begins = now
                self.talking = True
            elif "ends" in m:
                self.ends = now
                self.talking, self.unheard = False, True
                self.log.append((self.at(), "USER STOPS", ""))
            elif "voice" in m:
                if self.first is None and self.ends:
                    self.first = now
                self.log.append((self.at(), "VOICE", m["voice"]))
            elif "hush" in m:
                self.hushed = now
                self.queue = 0
                self.spoke.set()
                self.log.append((self.at(), "HUSH", ""))
            elif "spoken" in m or "mute" in m or "dropped" in m:
                self.queue = max(0, self.queue - 1)
                if not self.queue:
                    self.spoke.set()
                if "mute" in m:
                    self.log.append((self.at(), "ARENA GAP", f"no voice: {m['mute']}"))
            elif "deaf" in m:
                self.log.append((self.at(), "DEAF", m["deaf"]))
            elif os.environ.get("ARENA_HEARD") and "heard" in m:
                self.log.append((self.at(), "hears", m))
            self.idle = now

    busy = talking = False
    unheard = False  # they said something, and no words came of it yet

    async def send(self, type, **data):
        if type == "memory.set":
            data["open_mic"] = True
        await super().send(type, **data)

    def on(self, kind, d):
        """What the brain sent, as desktop/ui/bar.js takes it."""
        if kind == "say":
            self.queue += 1
            self.spoke.clear()
            asyncio.ensure_future(self.tell(say=d["text"]))
        elif kind == "speech.names":
            asyncio.ensure_future(self.tell(names=d["names"]))
        elif kind == "task.updated" and d.get("state") == "active" and not self.busy:
            self.busy = True  # it went on by itself: nothing more came of a half sentence
            asyncio.ensure_future(self.tell(state=dict(working=True)))
        elif kind == "task.updated" and d.get("state") in ("done", "stopped") or kind == "error":
            self.busy, self.done_at = False, time.monotonic()
            self.half = bool(d.get("aside"))
            asyncio.ensure_future(self.tell(state=dict(working=False)))
        self.idle = time.monotonic()

    async def calm(self, limit, still=1.3):
        """Until nobody speaks, nothing runs and that stays so."""
        until = time.monotonic() + limit
        while time.monotonic() < until:
            if self.unheard and time.monotonic() - (self.ends or 0) < 5:
                pass  # the recognizer is late: that is its fault, not a silence
            elif (
                not self.talking
                and not self.busy
                and time.monotonic() - max(self.idle, self.ends or 0) > (max(still, 2.9) if self.half else still)
            ):
                return True
            await asyncio.sleep(0.05)
        return False

    async def says(self, text, voice=None, after=0.0):
        self.ends = self.first = self.hushed = self.begins = None
        self.asks = []
        await self.tell(user=await sound(text, voice or self.voice), name=text[:40], after=after)

    async def aside(self):
        """People talk to each other. None, or what Paraglide made of it."""
        text = self.r.choice(self.talk)
        before, said = self.w.state(), len(self.ui.said)
        self.begun = time.monotonic()
        self.log.append((0, "ASIDE", text))
        await self.says(text, self.other)
        while self.ends is None:
            await asyncio.sleep(0.05)
        await self.calm(20)
        if len(self.ui.said) > said:
            return f"answered talk that was not for it: {text[:50]!r} -> {self.ui.said[-1][1][:80]!r}"
        return "acted on talk that was not for it" if self.w.state() != before else None

    async def step(self, what, cut=None):
        if not isinstance(what, str):
            return await super().step(what, cut)
        if self.r.random() < self.asides:
            if bad := await self.aside():
                return dict(ask=what, end="aside", note=bad, marks={}, total=0)
        over = self.queue and self.r.random() < self.over
        if not over:
            try:
                await asyncio.wait_for(self.spoke.wait(), 30)
            except TimeoutError:
                pass
        self.ui.begin()
        self.marks, self.end, self.pressed = {}, None, None
        self.ended.clear()
        self.acted = self.done_at = None
        self.begun = time.monotonic()
        self.log.append((0, "USER over it" if over else "USER", what))
        self.ui.asked = what
        await self.says(what)
        while self.ends is None or not self.asks:
            await asyncio.sleep(0.02)
            if time.monotonic() - self.begun > 40:
                return dict(ask=what, end="unheard", note="it never took the words", marks={}, total=0)
        stopped = self.ends
        cut_hush = round(self.hushed - self.begins, 2) if over and self.hushed else None
        if cut:
            await asyncio.sleep(cut[1])
            self.log.append((self.at(), "USER cuts in", cut[2]))
            await self.says(cut[2])
            while self.ends is None or not self.asks:
                await asyncio.sleep(0.02)
                if time.monotonic() - self.begun > 60:
                    break
            stopped = self.ends or stopped
        await self.calm(self.task.limit)
        end = self.end or "timeout"
        if end == "asked" and self.task.answers:
            self.log.append((self.at(), "USER answers", self.task.answers))
            await self.spoke.wait()
            await self.says(self.task.answers)
            await asyncio.sleep(1)
            await self.calm(self.task.limit)
            end = self.end or end
        self.log.append((self.at(), "END", end, self.ui.note))
        ended = self.done_at or time.monotonic()
        marks = {"voice": round(self.first - stopped, 3)} if self.first else {}
        if self.acted and self.acted > stopped - 5:
            marks["act"] = round(max(0.0, self.acted - stopped), 3)
        return dict(
            ask=what,
            end=end,
            note=self.ui.note,
            marks=marks,
            total=round(max(0.0, ended - stopped), 3),
            hush=cut_hush,
            over=bool(over),
        )

    acted = done_at = None
    half = False  # it may wait for the rest of a sentence

    def mark(self, what):
        super().mark(what)
        if what in ("act", "part") and self.acted is None:
            self.acted = time.monotonic()

    async def run(self):
        env = {
            k: os.environ[k]
            for k in ("PATH", "HTTPS_PROXY", "NODE_EXTRA_CA_CERTS", "NODE_USE_ENV_PROXY", "OPENROUTER_API_KEY")
            if k in os.environ
        } | {"NODE_USE_ENV_PROXY": "1"}
        self.node = await asyncio.create_subprocess_exec(
            "node",
            os.path.join(HERE, "ear.mjs"),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            env=env,
            limit=1 << 20,
        )
        ears = asyncio.create_task(self.ears())
        try:
            if self.noise:
                await self.tell(room=room(self.r.randint(0, 5), self.noise))
            return await super().run()
        finally:
            ears.cancel()
            self.node.kill()
            await self.node.wait()


def same(a: str, b: str) -> bool:
    return re.sub(r"\W+", " ", a.lower()).strip() == re.sub(r"\W+", " ", b.lower()).strip()
