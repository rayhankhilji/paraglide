"""What Paraglide does by itself at set times: "every weekday at 8, read me my day".

A short list in one file. The planner writes it (`every {...}`), the desktop app
reads it and, when one is due, asks for it as if the user had just said it, so
the same rules and the same questions apply."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
from pathlib import Path

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
GROUPS = {"daily": DAYS, "every day": DAYS, "weekdays": DAYS[:5], "weekends": DAYS[5:]}
MOST = 40


def load(path: str) -> list[dict]:
    try:
        rows = json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return []
    return [r for r in rows if isinstance(r, dict) and r.get("id") and r.get("at")] if isinstance(rows, list) else []


def save(path: str, rows: list[dict]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    new = p.with_suffix(".new")
    new.write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf-8")
    os.replace(new, p)  # the app never reads half a list


def days_of(value) -> list[str]:
    """ "weekdays", "mon", ["Monday", "thu"] -> ["mon", ...]. Raises ValueError."""
    out: list[str] = []
    for v in value if isinstance(value, list) else [value]:
        v = str(v).strip().lower()
        if v in GROUPS:
            out += GROUPS[v]
        elif v[:3] in DAYS:
            out.append(v[:3])
        else:
            raise ValueError('days is "daily", "weekdays", "weekends" or a list like ["mon","thu"]')
    if not out:
        raise ValueError("days is empty")
    return [d for d in DAYS if d in out]


def entry(d: dict, old: dict | None = None, now: dt.datetime | None = None) -> dict:
    """One entry, new or changed. Raises ValueError with what is wrong."""
    row = dict(old or {})
    now = now or dt.datetime.now()
    if "at" in d:
        if not (m := re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(d["at"]).strip())):
            raise ValueError('at is a time like "08:00"')
        row["at"] = f"{int(m[1]):02}:{m[2]}"
    if "days" in d:
        row["days"] = days_of(d["days"])
        row.pop("day", None)
    if "day" in d:
        row["day"] = dt.date.fromisoformat(str(d["day"])[:10]).isoformat()
        row.pop("days", None)
    for this, that in (("do", "say"), ("say", "do")):
        if text := str(d.get(this) or "").strip():
            row[this] = text[:600]
            row.pop(that, None)
    if not row.get("at") or not (row.get("days") or row.get("day")):
        raise ValueError("it needs at, and days or day")
    if not (row.get("do") or row.get("say")):
        raise ValueError("it needs do (a request, in the user's words) or say (what to tell them)")
    if row.get("day") and dt.datetime.fromisoformat(f"{row['day']} {row['at']}") <= now:
        raise ValueError("that time is over already")
    row["since"] = now.isoformat(timespec="seconds")
    return row


def told(row: dict) -> str:
    """Said shortly: "weekdays at 08:00: Read me my day"."""
    days = row.get("days") or []
    on = next((n for n, g in GROUPS.items() if list(g) == days), None) or ", ".join(days) or row.get("day", "")
    return f"{on} at {row['at']}: {row.get('do') or 'say ' + repr(row.get('say'))}"
