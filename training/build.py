"""Turns graded arena runs into training data for the planner of the direct lane.

    python training/build.py RESULTS_DIR OUT_DIR

One example is one reply: what the planner was told, and the lines it wrote.
Kept is only a reply that
- comes from a run the arena graded as right (from the state of the made-up Mac),
- ran without a fault, in a run in which every reply is from the model that is to
  be trained: another company's model wrote none of it,
- is still valid under today's orders and panels,
- is of no family or wording that is kept back for testing (LOCKED, `held`).
"""

from __future__ import annotations

import collections
import glob
import gzip
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from paraglide.direct import prompt  # noqa: E402
from paraglide.direct.lane import pieces  # noqa: E402
from paraglide.direct.orders import Wrong, parse  # noqa: E402
from paraglide.sheets import SHEET_VERBS  # noqa: E402
from paraglide.sheets import parse as parse_sheet  # noqa: E402

STUDENT = "qwen/qwen3.8-27b"
PER_FAMILY = 150  # so that no kind of request drowns the others
SYSTEM = prompt.SYSTEM + prompt.PANELS
PLAIN = ("say ", "ask ", "look", "find ", "open ", "play ", "screen", "undo", "hide ", "done", "more")


def locked(family: str) -> bool:
    """One family in five never gets into training. By its name, so that nobody picks."""
    return int(hashlib.sha256(family.encode()).hexdigest(), 16) % 5 == 0


def valid(text: str) -> bool:
    if not text.strip():
        return False
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        found = pieces(line.strip(), True)
        if not found:
            return False
        for p in found:
            verb = p.split(" ", 1)[0]
            try:
                if parse(p):
                    continue
            except Wrong:
                return False
            if verb in SHEET_VERBS:
                got = parse_sheet(verb, p[len(verb) :].strip())
                if isinstance(got, str) or "bad" in got:
                    return False
            elif not p.startswith(PLAIN):
                return False
    return True


def replies(path: str):
    """The planner's replies of one run, each with the conversation it answered."""
    out, chat, models = [], [], set()
    for line in open(path, errors="ignore"):
        if '"type": "direct"' not in line and '"type":"direct"' not in line:
            continue
        r = json.loads(line)
        if r.get("type") != "direct":
            continue
        models.add(r["model"].split(":", 1)[-1])
        if r["context"].startswith("Now: ") or not chat:
            chat = []
        chat = [*chat, dict(role="user", content=r["context"])]
        text = r["text"].strip()
        if at := [m.end() for m in re.finditer(r"^\W*look\b.*$", text, re.M)]:
            text = text[: at[-1]]  # what it wrote after that was a guess
        out.append((list(chat), text, not r["failed"]))
        chat.append(dict(role="assistant", content=text or "(nothing)"))
    return out, models


def spoken(row) -> tuple:
    return tuple(str(x[2]) for x in row["log"] if len(x) > 2 and x[1] == "SAY")


def said(path: str) -> tuple:
    return tuple(
        json.loads(line).get("text", "")
        for line in open(path, errors="ignore")
        if '"direct"' in line and json.loads(line).get("type") == "direct"
    )


def main(results: str, out: str) -> None:
    why, pool, seen = collections.Counter(), collections.defaultdict(list), set()
    for table in sorted(glob.glob(os.path.join(results, "*.jsonl"))):
        logs = glob.glob(os.path.join(results, os.path.basename(table)[:-6], "logs", "*.jsonl"))
        if not logs:
            continue
        # A log knows nothing of its grade: they are matched by what was asked and answered.
        by = collections.defaultdict(list)
        for f in logs:
            asked = [json.loads(x).get("text") for x in open(f, errors="ignore") if '"task_start"' in x]
            by[asked[0] if asked else None].append((f, "\n".join(said(f))))
        for line in open(table):
            row = json.loads(line)
            why["runs"] += 1
            if not row["ok"]:
                why["graded wrong"] += 1
                continue
            if row["held"]:
                why["reworded, kept for testing"] += 1
                continue
            if row["group"].startswith(("locked_", "sealed_")) or locked(row["family"]):
                why["locked family"] += 1
                continue
            first = next((x[2] for x in row["log"] if len(x) > 2 and x[1] == "USER"), None)
            hits = [f for f, text in by.get(first, ()) if all(s[:25] in text for s in spoken(row))]
            if len(hits) != 1:
                why["log not found for sure"] += 1
                continue
            got, models = replies(hits[0])
            if models != {STUDENT}:
                why["other models took part"] += 1
                continue
            why["runs used"] += 1
            for chat, text, fine in got:
                if not fine or not valid(text):
                    why["reply: fault or no longer valid"] += 1
                    continue
                key = hashlib.sha256((chat[-1]["content"][-400:] + text).encode()).hexdigest()
                if key in seen:
                    why["reply: twice"] += 1
                    continue
                seen.add(key)
                pool[row["family"]].append(
                    dict(
                        family=row["family"],
                        messages=[
                            dict(role="system", content=SYSTEM),
                            *chat,
                            dict(role="assistant", content=text),
                        ],
                    )
                )
    os.makedirs(out, exist_ok=True)
    train, dev = [], []
    for _, rows in sorted(pool.items()):
        rows.sort(key=lambda r: hashlib.sha256(json.dumps(r["messages"][1:]).encode()).hexdigest())
        why["reply: more than enough of its kind"] += max(0, len(rows) - PER_FAMILY)
        rows = rows[:PER_FAMILY]
        n = len(rows) // 20
        dev += rows[:n]
        train += rows[n:]
    for name, rows in (("train", train), ("dev", dev)):
        with gzip.open(os.path.join(out, name + ".jsonl.gz"), "wt") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    chars = sum(len(m["content"]) for r in train for m in r["messages"])
    for k, v in why.items():
        print(f"{v:7} {k}")
    print(
        f"{len(train):7} train, {len(dev)} dev, {len(pool)} families, about {chars / 3.23 / 1e6:.1f}M tokens an epoch"
    )


if __name__ == "__main__":
    main(*sys.argv[1:3])
