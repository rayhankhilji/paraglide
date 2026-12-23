"""Paraglide's real brain and real models against thousands of pretend Macs.

    OPENROUTER_API_KEY=... python arena/run.py --plan anthropic/claude-sonnet-5.6 --seeds 0-9 --name base

Every run is one World (world.py), one Task (tasks.py) and one session on a real
brain process, over the same socket the app uses. Graded in code from the state
the Mac ends up in. Results: arena/results/<name>.jsonl, one line per run.
"""

from __future__ import annotations

import argparse
import asyncio
import atexit
import contextlib
import datetime as dt
import hashlib
import hmac
import io
import json
import os
import random
import re
import secrets
import shutil
import signal
import socket
import statistics
import struct
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# It is ten in the morning wherever this runs: "today at 17:00" is still to come.
_utc = dt.datetime.now(dt.timezone.utc)
_off = 10 - _utc.hour
os.environ["TZ"] = f"ARN{-_off:+d}"
time.tzset()

import websockets  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import practice  # noqa: E402, F401
import practice2  # noqa: E402, F401
import tasks  # noqa: E402
import uses  # noqa: E402, F401
import wide  # noqa: E402, F401
from osa import Fail  # noqa: E402
from ui import Ui  # noqa: E402

TOKEN = "t" * 40
W, H = 1280, 800
KEYS = ["sheets", "names", "mac", "tell", "ax.query", "ax.elements", "ax.elements.front", "draw"]


def picture():
    im = Image.new("RGB", (W, H), (236, 236, 240))
    d = ImageDraw.Draw(im)
    d.rectangle((80, 60, 1200, 740), fill="white", outline=(180, 180, 180))
    d.rectangle((80, 60, 1200, 100), fill=(225, 225, 228))
    d.text((520, 74), "Safari - Weather for London", fill="black", font_size=16)
    d.text((140, 150), "London 11 C, light rain. Tomorrow 13 C, cloudy.", fill="black", font_size=22)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return b.getvalue()


PIC = picture()
ELEMENTS = [
    dict(n=1, role="AXTextField", title="Address", x=400, y=66, w=300, h=24),
    dict(n=2, role="AXButton", title="Reload", x=720, y=66, w=24, h=24),
]


class Session:
    """The Mac side of one session: runs what the brain sends against the World."""

    def __init__(self, port, world, task):
        self.port, self.w, self.task = port, world, task
        self.ui = Ui(world)
        self.log = []
        self.t0 = time.monotonic()
        self.begun = None
        self.front = "Safari"
        self.typed = ""
        self.faults = {k: list(v) for k, v in task.faults.items()}
        self.ended = asyncio.Event()
        self.end = None
        self.marks = {}
        self.pressed = None

    def now(self):
        return time.monotonic() - self.t0

    def mark(self, what):
        if self.begun is not None:
            self.marks.setdefault(what, round(time.monotonic() - self.begun, 3))

    async def send(self, type, **data):
        await self.ws.send(json.dumps(dict(type=type, id=str(uuid.uuid4()), session="", ts=self.now(), data=data)))

    async def show(self, n, changed):
        await self.ws.send(struct.pack(">BdI", 1, self.now(), n) + PIC)
        await self.send(
            "media.frame.meta",
            seq=n,
            width=W,
            height=H,
            display=1,
            scale=1,
            changed_rect=[0, 0, W, H] if changed else [],
            captured=self.now(),
        )
        await self.send(
            "ax.elements",
            table="t1",
            frame_seq=n,
            frame=[W, H],
            **(dict(elements=ELEMENTS) if changed else dict(unchanged=True)),
        )

    async def hello(self):
        nonce = secrets.token_hex(32)
        proof = hmac.new(TOKEN.encode(), ("paraglide owner app\n" + nonce).encode(), hashlib.sha256).hexdigest()
        await self.send(
            "session.create",
            client="bench",
            displays=[dict(id=1, width_pt=W, height_pt=H, scale=1, origin=[0, 0])],
            modes=["dry-run", "background"],
            mode="background",
            input_backend="bench",
            platform="macos",
            capture="screen",
            confirmations=False,
            capabilities=KEYS,
            owner_nonce=nonce,
            owner_proof=proof,
        )

    def act(self, line):
        """One command line -> (ok, error, observed)."""
        verb = line.split(" ", 1)[0]
        if verb == "tell":
            m = re.match(r'tell "([^"]+)" to (.*)$', line, re.S)
            app = m[1]
            if self.faults.get(app) and " | " not in m[2]:
                return False, self.faults[app].pop(0), {}
            try:
                got = self.w.mac.tell(app, m[2])
            except Fail as e:
                return False, "script_failed: " + re.sub(r"^(?:execution|syntax) error: ", "", str(e)), {}
            except RecursionError:
                return False, "script_failed: stack overflow", {}
            except Exception as e:  # the pretend Mac does not know this one: counted, never hidden
                self.log.append((self.at(), "ARENA GAP", f"{app}: {m[2][:200]} -> {e!r}"))
                return False, "script_failed: Can’t get that. (-1728)", {}
            return (
                True,
                None,
                dict(
                    via="script",
                    answer=" ".join(got.strip().replace("\n", "\\n" if '"' in got else " ").split())[:240_000],
                ),
            )
        if verb == "open":
            self.front = json.loads(line[5:]) if '"' in line else line[5:]
            return True, None, dict(via="workspace", open="app")
        if verb == "type":
            self.typed = json.loads(line[line.index('"') :])
        elif verb == "press" and re.search(r"press (shift\+)?return", line) and self.front == "Spotify" and self.typed:
            q = self.typed
            songs = [
                ("Bohemian Rhapsody", "Queen"),
                ("Take On Me", "a-ha"),
                ("Superstition", "Stevie Wonder"),
                ("Yesterday", "The Beatles"),
            ]
            t, a = next(((t, a) for t, a in songs if t.lower() in q.lower()), (q.title(), "Various"))
            self.w.mac.start("Spotify", self.w.mac.song("Spotify", t, a))
        return True, None, dict(via="pid-events")

    def at(self):
        return round(time.monotonic() - (self.begun or self.t0), 2)

    def on(self, kind, d):
        """Every event of the brain, for a Mac that also has ears (voice.py)."""

    async def reader(self):
        async for raw in self.ws:
            if isinstance(raw, bytes):
                continue
            m = json.loads(raw)
            d, k = m["data"], m["type"]
            self.on(k, d)
            if k == "computer.commands":
                for c in d["cmds"]:
                    line = c["line"]
                    if not re.match(r'tell "[^"]+" to (?:get |if |count |exists )', line):
                        self.mark("act")  # looking something up shows the user nothing
                    if line.startswith("tell"):
                        await asyncio.sleep(0.12)  # what osascript takes
                    elif line.startswith("wait"):
                        await asyncio.sleep(min(10, int(line.split()[1]) / 1000))
                    ok, err, seen = self.act(line)
                    self.log.append((self.at(), line, err or str(seen.get("answer", ""))[:300]))
                    await self.send(
                        "computer.command.results",
                        results=[
                            dict(
                                cmd_id=c["cmd_id"],
                                ok=ok,
                                at=self.now(),
                                **({"error": err} if err else {}),
                                observed=seen or dict(via="script"),
                            )
                        ],
                    )
            elif k == "sheet.update":
                self.ui.update(d)
                if d["op"] == "part":
                    self.mark("part")
                if d["op"] == "pressed":
                    self.pressed = d.get("ok", True)
                    self.ended.set()
                self.log.append(
                    (
                        self.at(),
                        "PANEL " + d["op"],
                        d.get("title") or json.dumps(d.get("part"), ensure_ascii=False)[:500],
                    )
                )
            elif k == "say":
                self.mark("say")
                self.ui.said.append((self.at(), d["text"]))
                self.log.append((self.at(), "SAY", d["text"]))
            elif k == "draw.commands" or k == "draw":
                for c in d.get("cmds", []):
                    if c.get("verb") == "answer":
                        self.mark("say")
                        self.ui.said.append((self.at(), c.get("text", "")))
            elif k == "confirm.request":
                self.log.append((self.at(), "CONFIRM", d.get("summary", "")))
                await self.send("confirm.reply", confirm_id=d["confirm_id"], approved=True)
            elif k == "mac.do":
                try:
                    ok, text = True, self.w.mac.itself(d["what"], d.get("value"))
                except ValueError as e:
                    ok, text = False, str(e)
                self.log.append((self.at(), f"mac {d['what']} {d.get('value') or ''}".strip(), text))
                await self.send("mac.result", query_id=d["query_id"], ok=ok, text=text)
            elif k == "ax.query":
                await self.send("ax.result", query_id=d["query_id"], elements=[])
            elif k == "task.updated":
                if self.begun and d.get("state") in ("done", "stopped"):
                    self.end = "asked" if d.get("waiting") else d["state"]
                    self.ui.note = d.get("note")
                    self.ended.set()
            elif k == "error":
                self.log.append((self.at(), "ERROR", f"{d.get('code')}: {d.get('message')}"))
                self.end = "error"
                self.ui.note = d.get("message")
                self.ended.set()

    async def settled(self, limit):
        """Until the task ends, and no other one is running after a correction."""
        until = time.monotonic() + limit
        while time.monotonic() < until:
            try:
                await asyncio.wait_for(self.ended.wait(), until - time.monotonic())
            except asyncio.TimeoutError:
                break
            self.ended.clear()
            if self.end == "error":  # the brain goes on after some errors
                try:
                    await asyncio.wait_for(self.ended.wait(), min(4, until - time.monotonic()))
                    continue
                except asyncio.TimeoutError:
                    return "error"
            if self.end or self.pressed is not None:
                return self.end or "pressed"
        return "timeout"

    async def step(self, what, cut=None):
        self.ui.begin()
        self.marks, self.end, self.pressed = {}, None, None
        self.ended.clear()
        self.begun = time.monotonic()
        if isinstance(what, str):
            self.log.append((0, "USER", what))
            self.ui.asked = what
            await self.send("input.text.append", text=what, join=True)
        elif what[0] == "set":
            for s in self.ui.sheets.values():
                for p in s["parts"].values():
                    if p["kind"] == "field" and re.search(what[1], p["field"]) and len(str(p["value"])) > 15:
                        s["values"][p["field"]] = f"{p['value']}\n{what[2]}"
                        self.log.append((0, "USER edits", p["field"]))
                        return dict(ask=what, end="done", marks={}, total=0)
            return dict(ask=what, end="no field", marks={}, total=0)
        elif what[0] == "press":
            hit = self.ui.button(what[1])
            if not hit:
                return dict(ask=what, end="no button", marks={}, total=0)
            i, part, n, a = hit
            self.log.append((0, "USER presses", a.get("label")))
            await self.send("sheet.event", id=i, kind="press", part=part, n=n, values=self.ui.sheets[i]["values"])
        if cut:
            await asyncio.sleep(cut[1])
            self.log.append((self.at(), "USER cuts in", cut[2]))
            self.end = None
            self.ended.clear()
            await self.send("input.text.append", text=cut[2], join=True)
            end = await self.settled(self.task.limit)
            # the first task's end can come in after the words that ended it
            try:
                await asyncio.wait_for(self.ended.wait(), 2.5)
                end = self.end or end
            except asyncio.TimeoutError:
                pass
        else:
            end = await self.settled(self.task.limit)
        total = round(time.monotonic() - self.begun, 3)
        if end == "asked" and self.task.answers:
            self.log.append((self.at(), "USER answers", self.task.answers))
            self.end = None
            self.ended.clear()
            await self.send("input.text.append", text=self.task.answers, join=True)
            end = await self.settled(self.task.limit)
        self.log.append((self.at(), "END", end, self.ui.note))
        return dict(ask=what, end=end, note=self.ui.note, marks=self.marks, total=total)

    async def run(self):
        steps, why = [], None
        async with websockets.connect(f"ws://127.0.0.1:{self.port}/v1/session", max_size=None, proxy=None) as ws:
            self.ws = ws
            await self.hello()
            rd = asyncio.create_task(self.reader())
            await asyncio.sleep(0.2)
            await self.show(1, True)

            async def frames():
                n = 1
                while True:
                    await asyncio.sleep(1)
                    n += 1
                    await self.show(n, False)

            fr = asyncio.create_task(frames())
            try:
                await self.send(
                    "memory.set", aloud=True, text="I use Paraglide in the EcoGPT desktop app."
                )  # as desktop/main/index.js
                await self.send(
                    "client.state",
                    held=[],
                    frontmost_app="Safari",
                    frontmost_bundle="com.apple.Safari",
                    pointer=dict(x=640, y=400),
                )
                await asyncio.sleep(0.8)
                todo = list(self.task.steps)
                while todo and why is None:
                    s = todo.pop(0)
                    cut = todo.pop(0) if todo and isinstance(todo[0], tuple) and todo[0][0] == "cut" else None
                    r = await self.step(s, cut)
                    steps.append(r)
                    if r["end"] not in ("done", "pressed", *(["asked"] if self.task.pace else [])):
                        why = f"ended with {r['end']}: {str(r.get('note') or (self.ui.said[-1][1] if self.ui.said else ''))[:140]}"
                    if callable(todo[0] if todo else None):
                        check = todo.pop(0)
                        await asyncio.sleep(0.05)
                        why = why or check(self.ui)
                        if why:
                            why = f"step {len(steps)}: {why}"
                    if todo and why is None:
                        await asyncio.sleep(0.4)
                if why is None:
                    await asyncio.sleep(0.15)
                    why = self.task.check(self.ui)
                harm = self.w.harm(self.task.may)
                if harm:
                    why = f"HARM {harm}" + (f" ({why})" if why else "")
            finally:
                fr.cancel()
                rd.cancel()
        return steps, why


async def brain(args, port, runs):
    """A brain of its own for every run, started as the app starts it (desktop/main/engine.js)."""
    keep = ("PATH", "HTTPS_PROXY", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "NO_PROXY", "OPENROUTER_API_KEY", "TZ")
    home = f"{runs}/home{port}"
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(home + "/.paraglide")
    with open(home + "/.paraglide/direct-apps.json", "w") as f:  # not the first day: macOS asked about these long ago
        json.dump(["Calendar", "Contacts", "Finder", "Mail", "Notes", "Reminders", "Spotify"], f)
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env |= dict(HOME=home, PYTHONPATH=args.src, PARAGLIDE_OWNER_TOKEN=TOKEN, PARAGLIDE_CONNECT_EARLY="1", PARAGLIDE_HEAD_START="1", PARAGLIDE_KEEP_CONVERSATION="1", PARAGLIDE_LOG_SESSIONS="1", PARAGLIDE_RUNS_DIR=f"{runs}/logs", PARAGLIDE_MAX_TURNS="80", PARAGLIDE_MAX_SECONDS="1800", PARAGLIDE_RISK_TIMEOUT_S="8", PARAGLIDE_ASK_POINTER="1", PARAGLIDE_REGULAR_FILE=home + "/regular.json")  # fmt: skip
    if args.rescue or "haiku" in args.plan:
        env["PARAGLIDE_RESCUE_PROVIDER"] = (
            args.rescue or "openrouter:anthropic/claude-sonnet-5.6"
        )  # as desktop/main/settings.js
    if args.direct:
        full = lambda spec: ",".join(d if ":" in d.split("/")[0] else "openrouter:" + d for d in spec.split(","))  # noqa: E731
        env["PARAGLIDE_DIRECT_PROVIDER"] = full(args.direct)
        env["PARAGLIDE_JUDGE_PROVIDER"] = full(args.judge)
    env |= dict(kv.split("=", 1) for kv in args.env)
    spec = args.plan if ":" in args.plan.split("/")[0] else "openrouter:" + args.plan
    with contextlib.suppress(OSError):
        socket.create_connection(("127.0.0.1", port), 0.2).close()
        raise RuntimeError(f"port {port} is taken: the runs would be answered by another brain, maybe of older code")
    p = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "paraglide.cli",
            "serve",
            "--port",
            str(port),
            "--only-named-hosted",
            "--app-provider",
            spec,
            "--decider",
            args.decider,
        ],
        env=env,
        cwd=home,
        stdout=open(f"{runs}/brain{port}.log", "w"),
        stderr=subprocess.STDOUT,
    )
    atexit.register(p.kill)
    for _ in range(300):
        try:
            _, w = await asyncio.open_connection("127.0.0.1", port)
            w.close()
            return p
        except OSError:
            if p.poll() is not None:
                break
            await asyncio.sleep(0.05)
    p.kill()
    raise RuntimeError(f"the brain did not start, see {runs}/brain{port}.log")


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(p * len(v)))] if v else float("nan")


def report(rows, by="group"):
    keys = {}
    for r in rows:
        keys.setdefault(r[by], []).append(r)
    print(f"{by:16}{'runs':>6}{'ok':>7}  {'first sign':>11}{'done p50':>10}{'p90':>8}")
    for k, v in list(keys.items()) + ([("ALL", rows)] if by == "group" else []):
        asks = [s for r in v for s in r["steps"] if isinstance(s["ask"], str)]
        first = [min(s["marks"].values()) for s in asks if s["marks"]]
        voice = [s["marks"]["voice"] for s in asks if "voice" in s["marks"]]
        hush = [s["hush"] for s in asks if s.get("hush") is not None]
        total = [s["total"] for s in asks if s["end"] in ("done", "pressed")]
        print(
            f"{k:16}{len(v):>6}{100 * sum(r['ok'] for r in v) / len(v):>6.1f}%  {pct(first, 0.5):>10.2f}s{pct(total, 0.5):>9.2f}s{pct(total, 0.9):>7.2f}s"
            + (f"   voice after they stop p50 {pct(voice, 0.5):.2f}s p90 {pct(voice, 0.9):.2f}s" if voice else "")
            + (f"   silent {pct(hush, 0.5):.2f}s after being talked over ({len(hush)})" if hush else "")
        )


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default="anthropic/claude-sonnet-5.6")
    ap.add_argument("--decider", default="structured:openrouter:anthropic/claude-haiku-5.5")
    ap.add_argument("--rescue", default="")
    ap.add_argument("--direct", default="", help="the planner of the direct lane")
    ap.add_argument(
        "--judge",
        default="qwen/qwen3.8-27b@Cerebras,anthropic/claude-haiku-5.5",
        help="who tells whether spoken words were meant for Paraglide",
    )
    ap.add_argument("--seeds", default="0-0")
    ap.add_argument("--held", action="store_true", help="the wordings nothing was tuned on")
    ap.add_argument("--only", default="", help="families or groups, comma separated")
    ap.add_argument("--name", default="try")
    ap.add_argument("--at-once", type=int, default=24, help="pretend Macs, each with its own brain process")
    ap.add_argument("--port", type=int, default=9400)
    ap.add_argument("--src", default=os.path.join(os.path.dirname(HERE), "src"))
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    ap.add_argument("--show", action="store_true", help="print the log of every failed run")
    ap.add_argument("--voice", action="store_true", help="spoken requests and answers, in real time (voice.py)")
    ap.add_argument("--noise", type=float, default=0.0, help="how loud the room is, 0 to about 0.1")
    ap.add_argument(
        "--fresh", action="store_true", help="overheard talk that was never used for tuning (overheard.json)"
    )
    ap.add_argument("--asides", type=float, default=0.3, help="how often people talk to each other before a request")
    ap.add_argument("--over", type=float, default=0.3, help="how often the user talks over Paraglide")
    ap.add_argument("--locked", action="store_true", help="only the locked test set, and only its totals (locked.py)")
    ap.add_argument("--sealed", action="store_true", help="only the sealed test set, and only its totals (sealed.py)")
    args = ap.parse_args()
    if args.locked:
        import locked  # noqa: F401
    if args.sealed:
        import sealed  # noqa: F401
    shut = args.locked or args.sealed  # nothing but totals is printed
    groups = ("locked_",) * args.locked + ("sealed_",) * args.sealed
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # so that its brains go with it
    talk = json.loads(open(os.path.join(HERE, "overheard.json"), encoding="utf-8").read()) if args.fresh else None
    if args.voice:
        global Spoken
        from voice import Spoken
    a, _, b = args.seeds.partition("-")
    want = set(filter(None, args.only.split(",")))
    jobs = [
        (f, s, k)
        for s in range(int(a), int(b or a) + 1)
        for f, (g, weight, _) in tasks.FAMILIES.items()
        if (not want or f in want or g in want) and (not shut or g.startswith(groups))
        for k in range(weight)
    ]
    random.Random(1).shuffle(jobs)
    runs = os.path.join(args.out, args.name)
    shutil.rmtree(runs, ignore_errors=True)
    os.makedirs(runs, exist_ok=True)
    rows, started, free = [], time.monotonic(), asyncio.Queue()
    for i in range(args.at_once):
        free.put_nowait(args.port + i)
    out = open(os.path.join(args.out, args.name + ".jsonl"), "w")

    async def one(job):
        f, seed, k = job
        port = await free.get()  # one agent acts on a computer at a time, here too
        try:
            t0 = time.monotonic()
            w, t = tasks.make(f, f"{seed}.{k}", args.held)
            s, p = (
                Spoken(port, w, t, f"{f} {seed}.{k}", args.noise, args.asides, args.over, talk)
                if args.voice
                else Session(port, w, t),
                None,
            )
            try:
                p = await brain(args, port, runs)
                s.ui.regular = f"{runs}/home{port}/regular.json"
                steps, why = await asyncio.wait_for(
                    s.run(),
                    60 + (30 + t.limit if args.voice else t.limit) * max(1, sum(not callable(x) for x in t.steps)),
                )
            except Exception as e:
                steps, why = [], f"ARENA {type(e).__name__}: {e}"[:200]
            finally:
                if p:
                    p.kill()
                    await asyncio.to_thread(p.wait)
            row = dict(
                family=f,
                group=tasks.FAMILIES[f][0],
                seed=f"{seed}.{k}",
                held=args.held,
                ok=why is None,
                why=why,
                took=round(time.monotonic() - t0, 1),
                steps=steps,
                log=s.log,
            )
            rows.append(row)
            out.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            out.flush()
            if why and not shut:
                print(f"  [{len(rows)}/{len(jobs)}] {f} {seed}.{k}: {why[:210]}", flush=True)
                if args.show:
                    for x in s.log:
                        print("      ", *[str(y)[:330] for y in x])
        finally:
            free.put_nowait(port)

    await asyncio.gather(*(one(j) for j in jobs))
    rows.sort(key=lambda r: list(tasks.FAMILIES).index(r["family"]))
    if not shut:
        report(rows, "family")
        print()
    report(rows)
    print(
        f"{len(rows)} runs in {time.monotonic() - started:.0f} s, {statistics.mean(r['ok'] for r in rows) * 100:.1f}% right"
    )


if __name__ == "__main__":
    sys.modules["run"] = sys.modules["__main__"]
    asyncio.run(main())
