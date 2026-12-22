"""Dates as AppleScript prints them, which depends on the Mac's language and region.

`Tuesday, 22 December 2026 at 09:00:00` on one Mac is `Dienstag, 22. Dezember
2026 um 09:00:00` on the next and `12/22/26, 9:00:00 AM` on a third. Instead of
knowing them all, the Mac is asked once to print two dozen dates the brain
knows, and the reading is learned from that.
"""

from __future__ import annotations

import datetime as dt
import re

# (days from today, hour, minute): every month twice, on different days of the
# week, once in the morning and once in the evening.
SAMPLES = [(15 * k, 21 if k % 2 else 9, 47 if k % 3 else 38) for k in range(25)]
_NUMBER = re.compile(r"\d+")
_WORD = re.compile(r"[^\W\d_]+", re.U)


def moment(days: int, seconds: int = 0) -> str:
    """An AppleScript date that means the same in every language."""
    out = "(current date) - (time of (current date))"
    if days:
        out += f" {'+' if days > 0 else '-'} {abs(days)} * days"
    if seconds:
        out += f" + {seconds}"
    return out


def said_by(value: dt.datetime, today: dt.date) -> str:
    return moment((value.date() - today).days, value.hour * 3600 + value.minute * 60 + value.second)


ASK = "get {" + ", ".join(moment(d, h * 3600 + m * 60) for d, h, m in SAMPLES) + "}"


class DateReader:
    """Learns from (date, how the Mac prints it) pairs; `read` is None for what it cannot tell."""

    def __init__(self, today: dt.date, printed: list[str]):
        midnight = dt.datetime.combine(today, dt.time())
        known = [midnight + dt.timedelta(days=d, hours=h, minutes=m) for d, h, m in SAMPLES]
        pairs = [
            (d, [int(n) for n in _NUMBER.findall(s)], [w.casefold() for w in _WORD.findall(s)])
            for d, s in zip(known, printed)
        ]
        self.ok = len(printed) == len(known)
        width = min((len(n) for _, n, _ in pairs), default=0)

        def place(value, but=()):
            return next((i for i in range(width) if i not in but and all(n[i] == value(d) for d, n, _ in pairs)), None)

        self.year = place(lambda d: d.year)
        self.short_year = self.year is None
        if self.short_year:
            self.year = place(lambda d: d.year % 100)
        self.minute = place(lambda d: d.minute)
        self.hour = place(lambda d: d.hour, (self.minute,))
        self.half = self.hour is None  # a twelve hour clock
        if self.half:
            self.hour = place(lambda d: (d.hour - 1) % 12 + 1, (self.minute,))
        self.month = place(lambda d: d.month)
        self.day = place(lambda d: d.day, (self.month,))
        self.months: dict[str, int] = {}
        if self.month is None:
            for m in range(1, 13):
                inside = [set(w) for d, _, w in pairs if d.month == m]
                others = set().union(*(set(w) for d, _, w in pairs if d.month != m))
                for w in (set.intersection(*inside) if inside else set()) - others:
                    self.months[w] = m
        late = [set(w) for d, _, w in pairs if d.hour >= 12]
        early = set().union(*(set(w) for d, _, w in pairs if d.hour < 12))
        self.pm = (set.intersection(*late) if late else set()) - early
        found = None not in (self.year, self.minute, self.hour, self.day) and (
            self.month is not None or len(set(self.months.values())) == 12
        )
        self.ok = self.ok and found and not (self.half and not self.pm)

    def read(self, text: str) -> dt.datetime | None:
        if not self.ok or not text:
            return None
        n, words = [int(x) for x in _NUMBER.findall(text)], [w.casefold() for w in _WORD.findall(text)]
        try:
            month = n[self.month] if self.month is not None else next(self.months[w] for w in words if w in self.months)
            hour = n[self.hour]
            if self.half:
                hour = hour % 12 + (12 if self.pm & set(words) else 0)
            return dt.datetime(
                n[self.year] + (2000 if self.short_year else 0), month, n[self.day], hour, n[self.minute]
            )
        except (IndexError, StopIteration, ValueError):
            return None
