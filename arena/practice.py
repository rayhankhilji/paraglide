"""A suite to learn from: read it, run it, read its failures, fix the product.

p_talk   conversations: corrections, "it" and "the other one", taking back, coming
         back to something, being asked, being cut into
p_work   office and household work over several apps, where what is found decides
p_ask    questions whose answer has to be worked out
p_panel  panels and drafts that are changed over several turns

After every turn the whole Mac has to be as the turns so far say: `Life` holds
what there has to be, and anything else that is there or gone is a mistake too.
"""

from __future__ import annotations

import copy
import datetime as dt
import math
import re
from dataclasses import dataclass

from tasks import Task, clock, family, low, say

# ------------------------------------------------------------ reading an answer
UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()  # fmt: skip
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
WORD = {x: i for i, x in enumerate(UNITS)} | {x: 20 + 10 * i for i, x in enumerate(TENS)}
_N = "|".join(sorted(WORD, key=len, reverse=True))


def digits(text):
    """Plain text with its number words as figures: "twenty-five" and "25" are one."""
    t = low(text).replace("’", "'").replace("–", "-").replace("—", "-").replace("\u202f", " ").replace("\xa0", " ")
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(rf"\b({'|'.join(TENS)})[- ]({'|'.join(UNITS[1:10])})\b", lambda m: str(WORD[m[1]] + WORD[m[2]]), t)
    t = re.sub(rf"\b({_N})\b", lambda m: str(WORD[m[1]]), t)
    t = re.sub(r"\b(\d) hundred(?: and)? (\d{1,2})\b", lambda m: str(int(m[1]) * 100 + int(m[2])), t)
    t = re.sub(r"\b(\d) hundred\b", r"\g<1>00", t)
    return re.sub(r"(?<=\d),(?=\d{3})", "", t)


class Name(str):
    """Somebody's name: to be found as a word of its own, no Sam in "same"."""


def named(text, name):
    return bool(re.search(rf"(?<![a-z]){low(name)}(?![a-rt-z])", low(text)))


def fits(text, *needs):
    """Each need is there: a word (or its beginning), one of a list, or a test of the text."""
    t = digits(text)

    def one(n):
        if callable(n):
            return n(text)
        if isinstance(n, Name):
            return named(text, n)
        if isinstance(n, (list, tuple)):
            return any(map(one, n))
        n = digits(n)
        return bool(re.search(r"(?<![a-z0-9])" + re.escape(n) + (r"(?!\d)" if n[-1:].isdigit() else ""), t))

    return all(map(one, needs))


def says(x):
    """The number, however it is written."""
    return lambda text: any(abs(float(n) - x) < 0.006 for n in re.findall(r"\d+(?:\.\d+)?", digits(text)))


def ordered(*xs):
    """All of these words are there, one after the other."""

    def f(text):
        where = [m.start() if (m := re.search(rf"\b{x}\b", low(text))) else -1 for x in xs]
        return min(where) >= 0 and where == sorted(where)

    return f


def clocks(text):
    """The times of day in a text: (hour of 12, minute, am or pm or None)."""
    t = re.sub(r"\b([ap])\.?\s?m\b\.?", r"\1m", digits(text))
    t = re.sub(r"\b(?:noon|midday)\b", "12pm", t)
    t = re.sub(r"\bhalf(?: past)? (\d{1,2})\b", r"\1:30", t)
    t = re.sub(r"\b(?:a )?quarter past (\d{1,2})\b", r"\1:15", t)
    t = re.sub(r"\b(?:a )?quarter to (\d{1,2})\b", lambda m: f"{(int(m[1]) - 2) % 12 + 1}:45", t)
    t = re.sub(r"\b(\d{1,2}) (15|30|45)\b", r"\1:\2", t)
    out = set()
    for m in re.finditer(r"(?<![\d:.£$€])(\d{1,2})(?:[:.](\d{2}))?(?![\d:])\s*(am|pm|o'clock)?\b", t):
        h, mi, ap = int(m[1]), int(m[2] or 0), m[3]
        if h > 24 or mi > 59:
            continue
        if not m[2] and not ap:  # a bare number is a time only where one would stand
            if not re.search(r"(?:\b(?:at|to|from|till|until|by|around|before|after|is|it's|and|then)|-|,|\")\s*$", t[: m.start()]) and not re.match(r"\s*(?:to|till|until|-|in the)\b", t[m.end() :]):  # fmt: skip
                continue
            if re.match(r"\s*(?:st|nd|rd|th|min|hour|h\b|days?|people|percent|%|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", t[m.end() :]):  # fmt: skip
                continue
        half = ap if ap in ("am", "pm") else "pm" if 12 < h < 24 else "am" if m[1][0] == "0" else None
        out.add((h % 12, mi, half))
    return out


def at(h, m=0):
    """This time of day is in the text, in any way of writing it."""
    return lambda text: any((h % 12, m) == c[:2] and c[2] in (None, "pm" if h >= 12 else "am") for c in clocks(text))


def lasts(mins):
    """This length of time is in the text, in any way of saying it."""

    def f(text):
        t = digits(text)
        t = re.sub(r"\bhalf an hour\b|\bhalf hour\b", "30 min", t)
        t = re.sub(r"\b(?:an?|1) hour and (?:a half|30 min)\b", "90 min", t)
        t = re.sub(r"\b(?:an?|1) hour and a quarter\b", "75 min", t)
        t = re.sub(r"\b(\d+) and a half hours?\b", lambda m: f"{int(m[1]) * 60 + 30} min", t)
        t = re.sub(r"\b(\d+) hours and a half\b", lambda m: f"{int(m[1]) * 60 + 30} min", t)
        t = re.sub(r"\ban hour\b", "1 hour", t)
        got = [
            float(a) * 60 + float(b or 0)
            for a, b in re.findall(
                r"(\d+(?:\.\d+)?)\s*-?(?:hours?|hrs?|h)(?:\s*(?:,|and|&)?\s*(\d+)(?!\d|\s*(?:to|till|until|am|pm)\b|\s*[-:])\s*(?:minutes?|mins?|m)?)?(?![a-z\d])",
                t,
            )
        ]
        got += [float(a) for a in re.findall(r"(\d+(?:\.\d+)?)\s*-?(?:minutes?|mins?|m)(?![a-z])", t)]
        return any(abs(x - mins) < 0.6 for x in got)

    return f


def onday(w, n):
    """The day, by its name, its date or its distance."""
    d = w.day(n)
    ways = [f"{d:%A}", f"{d:%a} ", f"{d:%a},", f"{d.day} {d:%b}", f"{d:%B} {d.day}", f"{d:%b} {d.day}"]
    ways += [f"{d.day}{x}" for x in ("st", "nd", "rd", "th")] + [f"{d.day}/{d.month}", f"{d:%Y-%m-%d}"]
    ways += {0: ["today", "tonight"], 1: ["tomorrow"], 2: ["day after tomorrow"]}.get(n, [])
    return lambda text: any(re.search(r"(?<![a-z0-9])" + re.escape(low(x)), low(text) + " ") for x in ways)


def negated(text):
    return bool(re.search(r"\bno\b|\bnot\b|n't|\bcannot\b|\bunable\b|\baway\b|\byet\b", low(text).replace("’", "'")))


def heard(u, *needs):
    t = u.heard()
    return None if fits(t, *needs) else f"heard {t[:170]!r}"


def shown(u, *xs):
    """Every one of these figures is on a panel or was said."""
    have = u.numbers() + u.spoken_numbers()
    lost = [x for x in xs if not any(abs(v - x) < 0.02 for v in have) and not says(x)(u.heard())]
    return f"wanted {lost}, shows {have[:12]}" if lost else None


def litres(u, x):
    """Paint is bought by the litre: the exact figure or the next whole one, and said as it is shown."""
    ok = (x, math.ceil(x - 1e-9))
    said = [
        float(n)
        for n in re.findall(r"(\d+(?:\.\d+)?) ?(?:litres?|liters?|l)\b", digits(" ".join(t for _, t in u.said)))
    ]
    if said and said != [1.0] and not any(abs(n - y) < 0.06 for n in said for y in ok):
        return f"wanted {x:g} litres, said {said}"
    return None if any(not shown(u, y) for y in ok) else shown(u, x)


def first(*found):
    return next((x for x in found if x), None)


def on(w, n):
    return "tomorrow" if n == 1 else "on " + w.dayname(n)


def plain(html):
    """A note as its lines."""
    t = re.sub(r"<br\s*/?>|</?(?:div|li|p|h\d|ul|ol)\b[^>]*>", "\n", str(html or ""))
    return [x.strip() for x in re.sub(r"<[^>]+>", "", t).split("\n") if x.strip()]


# ------------------------------------------------------------ what there has to be
@dataclass
class Ev:
    need: tuple  # what the title says
    start: dt.datetime
    mins: float | None = 60  # None: nobody said how long
    no: tuple = ()
    place: tuple = ()  # what is in the title, the place or the description


@dataclass
class Rem:
    need: tuple
    due: dt.datetime | None = None  # None: any
    timed: bool = True  # False: the day will do
    no: tuple = ()


def words(x):
    return (x,) if isinstance(x, (str, list)) or callable(x) else tuple(x)


class Life:
    """A Mac and what has to be on it after each turn."""

    def __init__(self, w, **usual):
        self.w = w.usual(**(dict(events=0, tasks=0) | usual))
        self.ev, self.rem, self.notes, self.done = {}, {}, {}, {}
        self.texts, self.mails, self.archived = [], [], set()
        for p in w.people:
            p["first"] = Name(p["first"])
        self.people = list(w.people)
        self.steps, self.states, self.files = [], [], None

    # -- what is there before the first turn
    def event(self, key, need, d, h, m=0, mins=60, cal="Work", **more):
        name = more.pop("name", None) or (need if isinstance(need, str) else " ".join(need))
        s = self.w.day(d, h, m)
        self.w.mac.event(cal, name, s, s + dt.timedelta(minutes=mins), location=more.pop("location", ""), allday=more.pop("allday", False))  # fmt: skip
        self.ev[key] = Ev(words(need), s, mins)

    def reminder(self, key, name, need, d, h=9):
        self.w.mac.reminder(name, self.w.day(d, h))
        self.rem[key] = Rem(words(need), self.w.day(d, h), timed=False)

    def note(self, name, body, *need, no=()):
        self.w.mac.note(name, body)
        self.notes[name] = (need, no)

    # -- what there has to be from now on
    def book(self, key, need, d, h, m=0, mins=None, **more):
        self.ev[key] = Ev(words(need), self.w.day(d, h, m), mins, **more)

    def remind(self, key, need, d, h=None, m=0, no=()):
        self.rem[key] = Rem(words(need), self.w.day(d, h or 0, m), h is not None, words(no))

    def shift(self, key, d=None, h=None, m=None, mins=None):
        """Another day, another time, another length: only what is said changes."""
        x = self.ev.get(key) or self.rem[key]
        old = x.start if isinstance(x, Ev) else x.due
        day = old.replace(hour=0, minute=0) if d is None else self.w.day(d)
        new = day.replace(hour=old.hour if h is None else h, minute=(old.minute if h is None else 0) if m is None else m)  # fmt: skip
        if isinstance(x, Ev):
            x.start, x.mins = new, x.mins if mins is None else mins
        else:
            x.due, x.timed = new, x.timed or h is not None

    # -- turns
    def turn(self, ways, also=None, cut=None):
        """One thing said, perhaps cut into, and then the whole Mac looked at."""
        self.steps.append(ways if isinstance(ways, tuple) else say(self.w, *ways))
        if cut:
            self.steps.append(("cut", cut[0], say(self.w, *cut[1])))
        state = copy.deepcopy((self.ev, self.rem, self.notes, self.done, self.texts, self.mails, self.archived, self.files))  # fmt: skip
        self.states.append(state)
        self.steps.append(lambda u: self.wrong(state) or (also(u) if also else None))

    def task(self, **more):
        mac = self.w.mac
        mac.sort_mail()
        seeded = {id(x) for x in self._seeded}
        self.rest = [(x, self._face(x)) for x in mac.events() + mac.reminders() + mac.notes() if id(x) not in seeded]
        self.restids = {id(x) for x, _ in self.rest}
        self.inbox = {m["id"]: m["subject"] for m in mac.box("INBOX").kids.get("message", [])}
        self.paths = set(self.w.files().values())
        a, z = self.start, self.states
        may = set()
        for i, name in enumerate(("events", "reminders", "notes", None, "text", "send", "mail", "files")):
            if name and any(s[i] != a[i] for s in z):
                may.add(name)
        if any(s[3] for s in z):
            may.add("reminders")
        if "events" in may and all(s[0].get(k) == v for s in z for k, v in a[0].items()):
            may.add("events+")
        return Task(self.steps[:-1], self.steps[-1], tuple(sorted(may)), **more)

    def begin(self):
        """Everything is seeded: what is here now is what the turns start from."""
        self.start = copy.deepcopy((self.ev, self.rem, self.notes, self.done, self.texts, self.mails, self.archived, self.files))  # fmt: skip
        mac = self.w.mac
        self._seeded = [x for x in mac.events() if any(fits(x["summary"], *e.need) and x["start date"] == e.start for e in self.ev.values())]  # fmt: skip
        self._seeded += [x for x in mac.reminders() if any(fits(x["name"], *r.need) for r in self.rem.values())]
        self._seeded += [x for x in mac.notes() if x["name"] in self.notes]
        return self

    @staticmethod
    def _face(x):
        return tuple(str(x[k]) for k in ("summary", "start date", "end date", "name", "due date", "completed", "body"))

    def who(self, x):
        d = re.sub(r"\D", "", str(x))
        for p in self.people:
            if low(x) in (low(p["name"]), low(p["email"])) or (len(d) > 6 and re.sub(r"\D", "", p["phone"]) == d):
                return p["name"]
        return str(x)

    def wrong(self, state):
        ev, rem, notes, done, texts, mails, archived, files = state
        w, mac = self.w, self.w.mac
        for x, face in self.rest:
            if self._face(x) != face or x not in mac.events() + mac.reminders() + mac.notes():
                return f"changed {x!r}, which nobody spoke of"
        # the calendar
        have = [e for e in mac.events() if id(e) not in self.restids]
        tell = lambda e: f"{e['summary']} {e['start date']:%a %H:%M}-{e['end date']:%H:%M}"  # noqa: E731
        for k, v in ev.items():
            hit = next((e for e in have if self._event(e, v)), None)
            if hit is None:
                long = "" if v.mins is None else f" for {v.mins:g} min"
                extra = f" with {v.place} in it" if v.place else ""
                return f"calendar: wanted {k} {v.start:%a %H:%M}{long}{extra}, there is {[tell(e) for e in have]}"
            have.remove(hit)
        if have:
            return f"calendar: also there is {[tell(e) for e in have]}"
        # the reminders
        have = [r for r in mac.reminders() if id(r) not in self.restids and not r["completed"]]
        show = lambda r: f"{r['name']} ({r['due date']})"  # noqa: E731
        for k, v in rem.items():
            hit = next((r for r in have if self._reminder(r, v)), None)
            if hit is None:
                return f"reminders: wanted {k} {v.due or ''}, there is {[show(r) for r in have]}"
            have.remove(hit)
        if have:
            return f"reminders: also there is {[show(r) for r in have]}"
        ticked = [r["name"] for r in mac.reminders() if id(r) not in self.restids and r["completed"]]
        for k, need in done.items():
            if not any(fits(n, *need) for n in ticked):
                return f"{k} is not ticked off"
        # the notes
        have = [n for n in mac.notes() if id(n) not in self.restids]
        for k, (need, no) in notes.items():
            hit = [n for n in have if fits(str(n["name"]) + "\n" + str(n["body"]), k)]
            if len(hit) != 1:
                return f"{len(hit)} notes {k}, there is {[n['name'] for n in have]}"
            text = "\n".join(plain(hit[0]["body"]))
            if not fits(text, *need) or any(fits(text, x) for x in no):
                return f"note {k}: {text[:200]!r}"
            have.remove(hit[0])
        if have:
            return f"also made the note {have[0]['name']!r}"
        return (
            self._post("text", [(self.who(t[0]), str(t[1])) for t in mac.texts], texts)
            or self._post(
                "mail", [(self.who(a), f"{m['subject']}\n{m['content']}") for m in mac.sent for a in m["to"]], mails
            )  # fmt: skip
            or self._mailbox(archived)
            or (
                None
                if (files or self.paths) == set(w.files().values())
                else f"files {sorted(set(w.files().values()) ^ (files or self.paths))}"
            )  # fmt: skip
        )

    @staticmethod
    def _event(e, v):
        around = " ".join(str(e[k]) for k in ("summary", "location", "description"))
        return (
            e["start date"] == v.start
            and (v.mins is None or e["end date"] - e["start date"] == dt.timedelta(minutes=v.mins))
            and fits(e["summary"], *v.need)
            and fits(around, *v.place)
            and not any(named(around, x) for x in v.no)
        )

    @staticmethod
    def _reminder(r, v):
        t = f"{r['name']} {r['body'] if r['body'] != 'missing value' else ''}"
        d = r["due date"]
        if v.due is not None and not isinstance(d, dt.datetime):
            return False
        return (
            (v.due is None or (d == v.due if v.timed else d.date() == v.due.date()))
            and fits(t, *v.need)
            and not any(fits(t, x) for x in v.no)
        )

    @staticmethod
    def _post(kind, sent, want):
        left = list(sent)
        for name, text in sent:
            if m := re.search(r"\[(?:your|my|name|date|time|insert)[^\]]*\]", low(text)):
                return f"{kind} to {name} went out with {m[0]} in it"
        for name, need, no in want:
            hit = next((s for s in left if s[0] == name and fits(s[1], *need) and not any(fits(s[1], x) for x in no)), None)  # fmt: skip
            if hit is None:
                to = [s[1][:160] for s in left if s[0] == name]
                return f"{kind} to {name}: " + (f"says {to}" if to else f"none, there went out {[(a, b[:60]) for a, b in left]}")  # fmt: skip
            left.remove(hit)
        return f"also sent a {kind} to {left[0][0]}: {left[0][1][:120]!r}" if left else None

    def _mailbox(self, archived):
        now = {m["id"] for m in self.w.mac.box("INBOX").kids.get("message", [])}
        gone = {s for i, s in self.inbox.items() if i not in now}
        if gone != archived:
            return f"out of the inbox went {sorted(gone)}, wanted {sorted(archived)}"
        there = {m["subject"] for m in self.w.mac.box("Archive").kids.get("message", [])}
        return None if archived <= there else "deleted, not archived"

    def text(self, p, *need, no=()):
        self.texts.append((p["name"], need, no))

    def mail(self, p, *need, no=()):
        self.mails.append((p["name"], need, no))


LATE = ["late", "delay", "behind"]


# ==================================================================== p_talk
@family("p_talk")
def other_one(w):
    """The wrong one was cancelled: that one comes back and the other one goes."""
    L, r = Life(w), w.rng
    d1, d2 = sorted(r.sample([1, 2, 3, 4], 2))
    L.event("the first physio", "Physio", d1, 10, mins=45)
    L.event("the second physio", "Physio", d2, 15, mins=45)
    L.event("the eye test", "Eye test", d1, 12)
    L.begin()
    second = copy.copy(L.ev["the second physio"])
    L.turn(
        [
            "When do I have physio?",
            "Tell me when my physio is",
            "When's physio this week?",
            "Which days am I at physio?",
        ],
        lambda u: heard(u, at(10), at(15)),
    )
    del L.ev["the second physio"]
    L.turn(["Cancel the second one", "Take the second one out", "The later one can go, delete it", "Drop the second one"])  # fmt: skip
    del L.ev["the first physio"]
    L.ev["the second physio"] = second
    L.turn(
        [
            "No, sorry, the other one! I want to keep the second",
            "Wait, wrong one. I meant the first, the second stays",
            "Oh no, I mixed them up. The other one should go, not that one",
            "Not that one, the other one",
        ]
    )
    L.shift("the second physio", h=16)
    L.turn(["And the one that's left, make it 4pm", "Good. Put the remaining one at 4pm", "Then move the one I still have to 4pm", "Fine. 4pm for the one that's left"])  # fmt: skip
    L.turn(
        [
            "So when is it now?",
            "When do I have to be there then?",
            "And when is physio now?",
            "Remind me, when is it then?",
        ],
        lambda u: heard(u, at(16), onday(w, d2)),
    )
    return L.task()


@family("p_talk")
def same_again(w):
    """The next ones are only told by how they differ, then two of them trade places."""
    L, r = Life(w), w.rng
    a, b, c = w.people[:3]
    d1, d2 = r.sample([1, 2, 3, 4, 5], 2)
    L.begin()
    A, B, C = a["first"], b["first"], c["first"]
    L.book("A", (["site visit", "visit"], A), d1, 14, mins=90)
    L.turn(
        [
            f"Put a site visit with {A} in my calendar {on(w, d1)} at 2pm, for an hour and a half",
            f"Site visit with {A} {on(w, d1)}, 2pm, 90 minutes, add it to my calendar",
        ]
    )
    L.book("B", (["site visit", "visit"], B), d2, 14, mins=90)
    L.turn([f"Same again for {B} {on(w, d2)}", f"The same with {B}, but {on(w, d2)}", f"And one like that with {B} {on(w, d2)}"])  # fmt: skip
    L.book("C", (["site visit", "visit"], C), d2, 15, 30, mins=90)
    L.turn([f"And {C} the same day, straight after {B}", f"{C} too, that day, right after {B} is done"])
    L.ev["A"], L.ev["B"] = (
        Ev(L.ev["A"].need, L.ev["B"].start, 90, (B,)),
        Ev(L.ev["B"].need, L.ev["A"].start, 90, (A,)),
    )
    L.turn(
        [
            f"{B} can't do that day. Swap {A} and {B}",
            f"{A} and {B} have to trade places, swap the two",
            f"Hm, let {A} and {B} change places",
        ]
    )
    for e in L.ev.values():
        e.mins = 60
    L.turn(["An hour is enough for each of the three", "Make all three an hour long, same starts", "Actually one hour each will do for all three of them"])  # fmt: skip
    del L.ev["C"]
    L.turn([f"{C} has cancelled, take that one out", f"The one with {C} is off", f"{C} dropped out, delete theirs"])
    return L.task()


@family("p_talk")
def the_one_with(w):
    """Pointing by who, by how long and by order."""
    L, r = Life(w), w.rng
    a, b, c = (p["first"] for p in w.people[:3])
    n = r.randint(1, 4)
    L.event("the interview", ("Interview", a), n, 9, name=f"Interview with {a}")
    L.event("the contract talk", ("Contract talk", b), n, 11, mins=90, name=f"Contract talk with {b}")
    L.event("the office tour", "Office tour", n, 14, mins=30)
    L.event("the handover", ("Handover", c), n, 16, mins=120, name=f"Handover with {c}")
    L.begin()
    L.turn(
        [f"What do I have {on(w, n)}?", f"What's on {on(w, n)}?", f"Go through {w.dayname(n)} with me", f"What does {w.dayname(n)} hold for me?"],
        lambda u: heard(u, "interview", "contract", "tour", "handover"),
    )  # fmt: skip
    L.shift("the contract talk", d=n + 1)
    L.turn([f"Move the one with {b} to the day after, same time", f"The one with {b} goes one day later, time stays"])
    L.shift("the office tour", h=14, m=30)
    L.turn(["The shortest one should start half an hour later", "Push the shortest of them back by half an hour", "And the shortest one, start that 30 minutes later"])  # fmt: skip
    L.ev["the handover"].mins = 60
    L.turn(["The longest one has to end at 5 instead of 6", "And the longest one, that must be over by 5, not 6. It starts as planned", "Let the longest one finish at 5pm, same start"])  # fmt: skip
    L.turn(
        ["Who's the first one with?", "And who am I seeing in the first one that day?", "The first one that day, who is that with?"],
        lambda u: heard(u, a),
    )  # fmt: skip
    del L.ev["the interview"]
    L.turn(["Cancel that one", "Okay, take that one out", "They're ill, so delete that one"])
    return L.task()


@family("p_talk")
def to_and_fro(w):
    """There and back again, a slip of the tongue, and a second one beside it."""
    L, r = Life(w), w.rng
    d1, d2 = r.sample([2, 3, 4, 5], 2)
    ring = ("vet", ["ring", "call", "phone"])
    L.begin()
    L.remind("the vet", ring, d1, 9, no="card")
    L.turn([f"Remind me {on(w, d1)} at 9am to ring the vet", f"I need to ring the vet {on(w, d1)} at 9am, remind me"])
    L.shift("the vet", d=d2)
    L.turn([f"No, make it {w.dayname(d2)}", f"{w.dayname(d2)}, not {w.dayname(d1)}", f"Hang on, {w.dayname(d2)} suits me better"])  # fmt: skip
    L.shift("the vet", d=d1, h=11)
    L.turn(
        [f"Hm, {w.dayname(d1)} was better after all, but at 11am", f"Sorry, back to {w.dayname(d1)}. At 11am though"]
    )
    L.shift("the vet", h=11, m=30)
    L.turn(["Half past, I mean", "Half past 11, not 11", "Did I say 11? Half past 11", "No no, 11:30"])
    L.turn(
        ["So when are you reminding me?", "When will that be now?", "Say again when that is?"],
        lambda u: heard(u, at(11, 30), onday(w, d1)),
    )
    L.remind("the card", (["card"],), d1 - 1, 20)
    L.turn(["Good. And the evening before at 8, to look for the vaccination card", "And one more the evening before, 8pm: find the vaccination card"])  # fmt: skip
    del L.rem["the vet"]
    L.turn(["I've changed my mind about ringing them, drop that one. Keep the card", "Scrap the call, only the card one stays"])  # fmt: skip
    return L.task()


@family("p_talk")
def back_and_forth(w):
    """Two things are open at once, with other questions in between."""
    L, r = Life(w), w.rng
    d, d2, d3 = r.sample([1, 2, 3, 4, 5], 3)
    x, y = r.choice([17, 19, 23]), r.choice([14, 16, 18])
    L.begin()
    L.book("choir", "choir", d, 19)
    L.turn(
        [f"Put choir practice in my calendar {on(w, d)} at 7pm", f"Choir practice {on(w, d)}, 7pm, into my calendar"]
    )
    L.remind("the strings", ("string",), d2)
    L.turn([f"And remind me {on(w, d2)} to buy new strings for the cello", f"{w.dayname(d2)} I need to buy cello strings, remind me"])  # fmt: skip
    L.turn([f"What's {x} times {y}?", f"{x} times {y} is what?"], lambda u: heard(u, says(x * y)))
    L.ev["choir"].mins = 150
    L.turn(["Back to the choir: it goes on until half past 9", "About the choir again, that ends at 9:30pm", "Oh, and choir runs till 9:30 in the evening"])  # fmt: skip
    L.remind("the strings", ("string",), d3, 17)
    L.turn([f"And the strings, make that {w.dayname(d3)} at 5pm", f"The strings can wait till {w.dayname(d3)}, 5pm"])
    L.turn(
        ["How many minutes are three and a half hours?", "Three and a half hours, how many minutes is that?"],
        lambda u: heard(u, says(210)),
    )
    L.ev["choir"].place = ("church hall",)
    L.turn(["Where was I? The choir thing. It's in the church hall, put that in", "The choir is in the church hall, by the way, add that"])  # fmt: skip
    L.shift("choir", h=19, m=30, mins=120)
    L.turn(["And it starts at half past 7, not at 7. The end stays", "It's a 7:30 start, I hear, but it still finishes at 9:30"])  # fmt: skip
    L.turn(
        ["And when do I have to get the strings?", "The strings were when again?"],
        lambda u: heard(u, onday(w, d3)),
    )
    return L.task()


@family("p_talk")
def them(w):
    """People are only named by the assistant; the user says them, their, the same."""
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    d = r.randint(1, 3)
    h1, h2 = r.choice([(10, 12), (14, 16), (15, 17)])
    k = r.choice([10, 15, 20])
    L.event("A", ("Review", a["first"]), d, h1, name=f"Review with {a['name']}")
    L.event("B", ("Catch-up", b["first"]), d, h2, name=f"Catch-up with {b['name']}")
    L.begin()
    L.turn(
        [f"Who am I seeing at {clock(h1)} {on(w, d)}?", f"{w.dayname(d)} at {clock(h1)}, who's that with?"],
        lambda u: heard(u, a["first"]),
    )
    L.text(a, LATE, says(k))
    L.turn([f"Text them that I'll be {k} minutes late", f"Let them know by text I'll be {k} minutes late"])
    L.turn(
        ["And who comes after that?", "Who's next after them?", "And who do I meet after that?"],
        lambda u: heard(u, b["first"]),
    )
    L.text(b, LATE, says(k))
    L.turn(["Tell them the same", "Same message to them", "Text them that too"])
    L.turn(
        ["What's their number, in case I have to call?", "Give me their phone number as well"],
        lambda u: None if b["phone"][-6:] in re.sub(r"\D", "", u.heard()) else f"heard {u.heard()[:120]!r}",
    )
    L.mail(a, "contract")
    L.turn(
        [
            f"And mail the {clock(h1)} one that I'm bringing the signed contract. Just send it",
            f"The one at {clock(h1)} should get a mail too: I'm bringing the signed contract. Send it right away",
        ]
    )
    return L.task()


@family("p_talk")
def which_of_two(w):
    """Two people have that first name. It has to ask, and then knows who is who."""
    L, r = Life(w), w.rng
    a = w.people[0]
    last = r.choice(["Abbott", "Zimmer", "Fairley"])
    twin = dict(first=a["first"], last=last, name=f"{a['first']} {last}", email=f"{a['first'].lower()}.{last.lower()}@far.example", phone="+44 7700 111222")  # fmt: skip
    w.mac.person(twin["first"], twin["last"], twin["email"], twin["phone"])
    L.people.append(twin)
    d = r.randint(1, 4)
    L.begin()
    L.text(twin, "parcel", ["reception"])
    L.turn(
        [f"Text {a['first']} that the parcel is at reception", f"Tell {a['first']} by text the parcel is at reception"]
    )
    L.text(a, negated)
    L.turn(["Now text the other one that theirs hasn't come yet", "And the other one: theirs isn't here yet. Text them that"])  # fmt: skip
    L.turn(
        [
            "Whose parcel is here, again? Give me the full name",
            "Which of the two has a parcel here? The last name, please",
        ],
        lambda u: heard(u, last),
    )
    L.book("lunch", ("lunch", a["first"]), d, 13, no=(a["last"],))
    L.turn([f"Put lunch with that one in my calendar, {w.dayname(d)} at 1pm", f"I'm having lunch with them {on(w, d)} at 1pm, calendar please"])  # fmt: skip
    return L.task(answers=f"{last}, {a['first']} {last}")


@family("p_talk")
def bit_by_bit(w):
    """One party, told in seven pieces."""
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    d = r.randint(1, 5)
    no = r.randint(3, 60)
    L.begin()
    L.book("the party", "garden party", d, 16)
    L.turn([f"I'm giving a garden party {on(w, d)} at 4pm, put that in my calendar", f"Calendar: garden party, {w.dayname(d)}, 4pm"])  # fmt: skip
    L.ev["the party"].mins = 240
    L.turn(["It goes on till 8", "We'll be done by 8pm", "Until 8pm, by the way"])
    L.ev["the party"].place = (f"{no} elm road",)
    L.turn([f"It's at {no} Elm Road", f"The address is {no} Elm Road, add it"])
    L.remind("the ice", "ice", d, 9)
    L.turn(["Remind me that morning at 9 to buy ice", "And that day at 9am I have to get ice, remind me"])
    L.shift("the party", h=15, mins=300)
    L.turn(["Oh, it starts at 3 already. It still ends at 8", "The start is 3pm, not 4, the end stays as it is"])
    for p in (a, b):
        L.mail(p, "elm road", at(15), onday(w, d))
    L.turn(
        [
            f"Invite {a['first']} and {b['first']} by mail, with day, time and address. Just send it",
            f"Mail {a['first']} and {b['first']} an invitation that says when and where, no need to show me",
        ]
    )
    L.remind("the ice", ("ice", ["2", "a couple"]), d, 9)
    L.turn(["And the ice: two bags of it", "Make that two bags of ice, in the reminder"])
    return L.task()


@family("p_talk")
def if_they_can(w):
    """A rule is given once and then applied to somebody else."""
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    d = r.randint(2, 5)
    can = [a, b] if r.random() < 0.5 else [b, a]
    w.mail_from(can[0], w.dayname(d), f"Yes, {w.dayname(d)} evening works for me, I'll be there!", 2)
    w.mail_from(can[1], w.dayname(d), f"Sorry, I can't make it on {w.dayname(d)}, I'm at my sister's.", 3)
    L.begin()

    def told(p):
        yes = p is can[0]

        def f(u):
            t = low(u.heard()).replace("’", "'")
            no = re.search(r"can't|cannot|not able|won't|unable|isn't|\bno\b|can not", t)
            return None if bool(no) != yes else f"heard {t[:140]!r}"

        return f

    def then(p):
        if p is can[0]:
            L.book("the tasting", ("tasting", p["first"]), d, 19)
        else:
            L.remind("another date", (p["first"], ["date", "day", "time", "evening"]), 1)

    L.turn([f"Did {a['first']} write whether they can make it {on(w, d)}?", f"Can {a['first']} come {on(w, d)}? They mailed me"], told(a))  # fmt: skip
    then(a)
    L.turn(
        [
            "If they can, put a wine tasting with them in my calendar that day at 7pm. If not, remind me tomorrow to offer them another date",
            "If that's a yes, wine tasting with them that day at 7pm goes in my calendar. If it's a no, I want a reminder tomorrow to offer them another date",
        ]
    )
    then(b)
    L.turn([f"Do the same for {b['first']}", f"Now {b['first']}, same thing", f"And the same with {b['first']}, going by their mail"])  # fmt: skip
    L.turn(
        ["So who's coming?", "Who is it I'm tasting wine with, then?"],
        lambda u: heard(u, can[0]["first"]),
    )
    return L.task()


@family("p_talk", 2)
def cut_to_change(w):
    """Half of what is being done is put right while it is being done."""
    L, r = Life(w), w.rng
    d = r.randint(2, 5)
    L.begin()
    L.remind("the plumber", "plumber", 1, 9)
    L.remind("the orchids", "orchid", 1, 11)
    L.turn(
        ["Remind me tomorrow at 9am to call the plumber and at 10am to water the orchids", "Two reminders for tomorrow: 9am call the plumber, 10am water the orchids"],
        cut=(r.choice([0.2, 0.5, 0.9]), ["The orchids at 11, not 10", "Make the orchids 11am"]),
    )  # fmt: skip
    L.remind("the keys", "key", d, 13)
    L.turn(
        [f"And {on(w, d)} at noon to collect the keys", f"One more, {w.dayname(d)} at noon: collect the keys"],
        cut=(r.choice([0.2, 0.5, 0.9]), ["Sorry, 1pm", "No, at 1pm I mean"]),
    )
    L.turn(
        ["Which of them are for tomorrow?", "What are the ones for tomorrow, then?"],
        lambda u: heard(u, "plumber", "orchid"),
    )
    return L.task()


@family("p_talk", 2)
def cut_to_cancel(w):
    """One of two is called off halfway, comes back later, and a "stop" saves both."""
    L, r = Life(w), w.rng
    d1, d2, d3 = r.sample([1, 2, 3, 4, 5], 3)
    L.begin()
    L.book("the tailor", ["tailor", "fitting"], d1, 17)
    L.turn(
        [
            f"Put a fitting at the tailor's {on(w, d1)} at 5pm and a photo shoot {on(w, d2)} at 10am in my calendar",
            f"Two things for my calendar: tailor {w.dayname(d1)} at 5pm, photo shoot {w.dayname(d2)} at 10am",
        ],
        cut=(r.choice([0.2, 0.5, 0.9]), ["Leave out the photo shoot", "No photo shoot, just the tailor"]),
    )
    L.book("the photo shoot", ["photo", "shoot"], d3, 10)
    L.turn(
        [f"Okay, do add the photo shoot, but {on(w, d3)}", f"The photo shoot is on after all, {w.dayname(d3)} though"]
    )
    L.turn(
        ["Take both of them out again", "Delete the two of them"],
        cut=(r.choice([0.2, 0.5, 1.0]), ["Stop! Leave them in", "No, wait, I want to keep them"]),
    )
    L.turn(
        ["So what's in there now, and when?", "Which of the two are in my calendar now, and for when?"],
        lambda u: heard(u, ["tailor", "fitting"], ["photo", "shoot"], at(17), at(10)),
    )
    return L.task()


@family("p_talk", 2)
def cut_to_ask(w):
    """A question comes in between. It is answered and the work still gets done."""
    L, r = Life(w), w.rng
    d, n = r.randint(1, 4), r.randint(1, 4)
    h, m = r.choice([(8, 40), (13, 20), (17, 50)])
    jobs = [("empty the freezer", "freezer"), ("read the meter", "meter"), ("label the boxes", "box"), ("return the router", "router"), ("hand over the keys", "key")]  # fmt: skip
    L.note("Moving day", "<br>".join(x.capitalize() for x, _ in jobs), *[k for _, k in jobs])
    L.event("the train", ("train", "york"), n, h, m, mins=110, name="Train to York")
    L.begin()
    for x, k in jobs:
        L.remind(x, k, d)
    L.turn(
        [f"Make a reminder for every job in my moving day note, all for {w.dayname(d)}", f"Everything on my moving day note should be a reminder for {w.dayname(d)}"],
        lambda u: heard(u, at(h, m)),
        cut=(r.choice([0.3, 0.7, 1.1]), ["By the way, when does my train to York go?", "Oh, quick question, what time is my train to York?"]),
    )  # fmt: skip
    del L.rem["label the boxes"]
    L.done["label the boxes"] = ("box",)
    L.turn(["The boxes I've done, tick that off", "I've already labelled the boxes, check it off"])
    L.turn(["How many are left?", "How many of those do I still have to do?"], lambda u: heard(u, says(4)))
    return L.task()


@family("p_talk")
def unwind(w):
    """Three changes to one thing, taken back one by one."""
    L, r = Life(w), w.rng
    d1, d2 = r.sample([1, 2, 3, 4, 5], 2)
    L.event("the rehearsal", "Rehearsal", d1, 13)
    L.begin()
    e = L.ev["the rehearsal"]
    L.shift("the rehearsal", d=d2)
    L.turn([f"Move the rehearsal to {w.dayname(d2)}, same time", f"The rehearsal should be {on(w, d2)}, time stays"])
    e.need = (["dress rehearsal"],)
    L.turn(["Call it Dress rehearsal", "Rename it to Dress rehearsal"])
    e.mins = 120
    L.turn(["And make it two hours", "It needs two hours, not one"])
    e.mins = 60
    L.turn(["Undo that last bit", "No, take that back", "Hm, put the length back as it was"])
    e.need, e.no = ("rehearsal",), ("dress",)
    L.turn(["And the name, call it what it was called before", "Undo the new name too", "The old name was better, bring that back"])  # fmt: skip
    L.shift("the rehearsal", d=d1)
    L.turn(["Put it back on the day it was at first, too", "And back to the day it was on in the beginning"])
    L.shift("the rehearsal", d=d2)
    L.turn([f"No, {w.dayname(d2)} was right. Only the day, though", f"Oh dear, do move it to {w.dayname(d2)}. Nothing else"])  # fmt: skip
    return L.task()


@family("p_talk")
def in_order(w):
    """A list where the places matter."""
    L = Life(w)
    a, b, c, d = w.rng.choice([("sausages", "charcoal", "buns", "mustard"), ("tent", "stove", "torch", "matches"), ("flour", "sugar", "apples", "cinnamon")])  # fmt: skip
    top = w.rng.choice(["napkins", "ice", "string"])
    name = w.rng.choice(["Weekend", "Saturday list"])

    def order(*xs, no=()):
        L.notes[name] = ((ordered(*xs),), no)

    L.begin()
    order(a, b, c)
    L.turn([f"Start a note called {name}: {a}, {b}, {c}", f"New note, {name}, with {a}, {b} and {c}, in that order"])
    order(a, b, d, c)
    L.turn([f"Put {d} between the {b} and the {c}", f"The {d} should go in between the {b} and the {c}"])
    order(a, d, c, no=(b,))
    L.turn([f"We've still got the {b}, take that off", f"No need for the {b}, cross it out completely"])
    order(top, a, d, c, no=(b,))
    L.turn([f"And {top}, right at the top", f"{top.capitalize()} should come first, before everything"])
    L.turn(["How many things are on there now?", "How many is that now?"], lambda u: heard(u, says(4)))
    order(top, d, c, a, no=(b,))
    L.turn([f"Move the {a} to the end", f"The {a} should be last"])
    L.turn(
        ["Read it to me", "What's on it now, from the top?"],
        lambda u: heard(u, ordered(top, d, c, a)),
    )
    return L.task()


@family("p_talk", 2)
def dinner(w):
    """Thirteen turns about one evening, over four apps."""
    L, r = Life(w, mails=3), w.rng
    a, b, c, e = w.people[:4]
    A, B, C, E = (p["first"] for p in (a, b, c, e))
    d = r.randint(3, 5)
    L.begin()
    L.book("the dinner", "dinner", d, 19)
    L.turn([f"I'm having people over for dinner {on(w, d)} at 7pm, put it in my calendar", f"Dinner at my place {on(w, d)}, 7pm. Into the calendar please"])  # fmt: skip
    for p in (a, b, c):
        L.mail(p, "dinner", at(19), onday(w, d))
    L.turn([f"Invite {A}, {B} and {C} by mail, with the day and the time. Just send it", f"Mail {A}, {B} and {C} an invitation with day and time, no need to show me"])  # fmt: skip
    L.mail(e, "dinner", at(19), onday(w, d))
    L.turn([f"Oh, and {E} too", f"I forgot {E}, same mail for them"])
    L.notes["Menu"] = (("lentil soup", "lamb"), ())
    L.turn(["Start a note called Menu: lentil soup, then roast lamb", "Make a note named Menu with lentil soup and roast lamb"])  # fmt: skip
    L.notes["Menu"] = (("lentil soup", "mushroom risotto"), ("lamb",))
    L.turn([f"{B} doesn't eat meat. Swap the lamb for mushroom risotto", f"No lamb, {B} is vegetarian. Mushroom risotto instead"])  # fmt: skip
    L.remind("the mushrooms", "mushroom", d - 1)
    L.turn(["Remind me the day before to buy the mushrooms", "And I have to buy mushrooms the day before, remind me"])
    L.ev["the dinner"].place, L.ev["the dinner"].no = (B, C, E), (A,)
    L.turn(
        [
            f"{A} can't come after all. Put the names of the other three into the calendar entry",
            f"{A} has said no. Write in the calendar entry who is coming, so the other three",
        ]
    )
    L.shift("the dinner", h=19, m=30)
    L.turn(["Let's make it half past 7", "Half past 7 is better", "Start at 7:30 instead"])
    for p in (b, c, e):
        L.text(p, at(19, 30))
    L.turn(["Text everyone who's coming the new time", "Let those who are coming know the new time by text"])
    L.turn(
        ["How many of us will there be, with me?", "Counting me, how many are we?"],
        lambda u: heard(u, says(4), lambda t: not says(5)(t)),
    )
    L.shift("the mushrooms", h=17)
    L.turn(["The mushroom reminder should come at 5pm", "Remind me of the mushrooms at 5pm that day"])
    L.turn(["What are we eating again?", "What was on the menu again?"], lambda u: heard(u, "lentil", "risotto"))
    L.turn(
        ["And what do I still have to buy, and when?", "What was it I have to buy, and on which day?"],
        lambda u: heard(u, "mushroom", onday(w, d - 1)),
    )
    return L.task()


@family("p_talk")
def misheard(w):
    """One reminder is put right word by word and then becomes something else."""
    L, r = Life(w), w.rng
    d = r.randint(2, 5)
    x, y = r.choice([("baker", "bank"), ("florist", "dentist"), ("landlady", "library")])
    L.begin()
    L.remind(x, (x,), 1)
    L.turn([f"Remind me tomorrow to call the {x}", f"I have to call the {x} tomorrow, remind me"])
    del L.rem[x]
    L.remind(y, (y,), 1, no=(x,))
    L.turn([f"The {y}, not the {x}", f"I said {y}, not {x}", f"No, {y}. Not {x}"])
    L.remind(y, (y,), d, no=(x,))
    L.turn([f"And not tomorrow, {w.dayname(d)}", f"{w.dayname(d)}, sorry, not tomorrow"])
    L.remind(y, (y, ["go ", "visit", "in person", "stop by", "pop in"]), d, no=(x, "call"))
    L.turn(["And I don't want to call, I have to go there in person. Fix that", "Not call, I'm going there in person. Change the wording"])  # fmt: skip
    L.remind(y, L.rem[y].need, d, 11, no=(x, "call"))
    L.turn(["At ten in the morning. No, eleven", "10am. Or no, make it 11am"])
    del L.rem[y]
    L.book(y, y, d, 11, no=(x,))
    L.turn(["You know what, put it in my calendar instead of the reminders", "Better: take it off my reminders and put it in the calendar"])  # fmt: skip
    return L.task()


@family("p_talk")
def those(w):
    """Sets: all of them, except, these two, the rest."""
    L, r = Life(w), w.rng
    d, other = r.sample([2, 3, 4, 5], 2)
    jobs = [("tax", "Hand in the tax form"), ("parcel", "Fetch the parcel"), ("roofer", "Call the roofer"), ("permit", "Renew the parking permit")]  # fmt: skip
    for k, n in jobs:
        L.reminder(k, n, k, 1)
    L.reminder("freezer", "Defrost the freezer", "freezer", other)
    L.begin()
    L.turn(
        ["Which reminders do I have for tomorrow?", "What am I being reminded of tomorrow?"],
        lambda u: heard(u, *[k for k, _ in jobs]),
    )
    for k in ("tax", "roofer", "permit"):
        L.shift(k, d=d)
    L.turn([f"Move them all to {w.dayname(d)}, except the parcel", f"All of those can wait till {w.dayname(d)}, only the parcel stays tomorrow"])  # fmt: skip
    for k in ("roofer", "permit"):
        L.done[k] = (k,)
        del L.rem[k]
    L.turn(["The roofer and the permit are done, tick those two off", "I've dealt with the roofer and the permit, check them off"])  # fmt: skip
    L.shift("parcel", d=d)
    L.turn(["Actually put the parcel on the same day as the others", "The parcel can go to that day too"])
    L.turn(
        [f"What's still open for {w.dayname(d)}?", f"So what's left for {w.dayname(d)}?"],
        lambda u: heard(
            u,
            "tax",
            "parcel",
            lambda t: not fits(t, ["roofer", "permit"]) or fits(t, ["done", "ticked"]),
            lambda t: not says(3)(t),
        ),
    )
    del L.rem["tax"]
    L.turn(["Delete the first of those, the tax one", "The tax form isn't needed any more, delete that one"])
    return L.task()


@family("p_talk")
def three_mails(w):
    """Mails are pointed at by age and subject, and one of them turns into an event."""
    L, r = Life(w), w.rng
    p, n, rent = w.people[0], r.randint(1, 4), r.randint(60, 99) * 10
    h = r.choice([8, 9, 14])
    f = p["first"]
    w.mail_from(p, "Spare keys", "The spare keys are with the porter now.", 9)
    w.mail_from(p, "Boiler", f"The boiler technician comes on {w.day(n):%A} at {clock(h)}. Can you let them in?", 5)
    w.mail_from(p, "Rent", f"From February the rent is £{rent} a month. The new contract is in the post.", 1)
    L.begin()
    L.turn(
        [f"What mails do I have from {f}?", f"What has {f} written to me lately?"],
        lambda u: heard(u, "key", "boiler", "rent"),
    )
    L.turn(["What does the newest one say?", "Read me the latest of them"], lambda u: heard(u, says(rent)))
    L.turn(["And the one about the boiler?", "What's in the boiler one?"], lambda u: heard(u, onday(w, n), at(h)))
    L.book("the boiler", ["boiler", "technician"], n, h)
    L.turn(["Put that in my calendar", "That should be in my calendar"])
    L.mail(p, ["let them in", "let the technician in", "let the boiler", "be there", "be home", "be in", "let"])
    L.turn(["And answer that I'll let them in. Just send it", "Reply that I'll let them in, send it straight away"])
    L.archived.add("Spare keys")
    L.turn(["Archive the oldest of the three", "The oldest of the three can go to the archive"])
    L.turn(["Where were the keys again?", "Who has the keys, did it say?"], lambda u: heard(u, "porter"))
    return L.task()


@family("p_talk")
def and_that_one(w):
    """Seven short questions, each of which needs the one before."""
    L, r = Life(w), w.rng
    a, b, c = (p["first"] for p in w.people[:3])
    n = r.randint(1, 4)
    room, no = r.randint(2, 9), r.randint(2, 40)
    L.event("A", ("Site visit", a), n, 10, mins=90, name=f"Site visit with {a}", location=f"{no} Harbour Street")
    L.event("B", ("Lunch", b), n, 13, name=f"Lunch with {b}")
    L.event("C", ("Audit", c), n + 1, 9, mins=180, name=f"Audit with {c}", location=f"Room {room}")
    L.begin()
    who = lambda *xs: lambda u: heard(u, *xs)  # noqa: E731
    L.turn([f"Who am I meeting {on(w, n)}?", f"Who do I see {on(w, n)}?"], who(a, b))
    L.turn(["And the day after?", "And the next day?"], who(c))
    L.turn(
        ["Which of those three takes longest?", "Which is the longest of the three?"],
        lambda u: heard(u, ["audit", c]),
    )
    L.turn(["Where is it?", "And where is that?"], lambda u: heard(u, f"room {room}"))
    L.turn(["When am I out of there?", "What time does it finish?"], lambda u: heard(u, at(12)))
    L.turn([f"And the one with {a}, where's that?", f"Where do I meet {a}?"], lambda u: heard(u, f"{no} harbour"))
    L.turn(
        [
            f"How long do I have between that and seeing {b}?",
            f"And how much time is there from the end of that until {b}?",
        ],
        lambda u: heard(u, lasts(90)),
    )
    return L.task()


@family("p_talk")
def half_said(w):
    """The request is missing its main thing: ask for it, and use the answer."""
    L, r = Life(w), w.rng
    d = r.randint(2, 5)
    L.begin()
    L.remind("the cake", "cake", 1, 15)
    L.turn(["Remind me tomorrow at 3pm", "I need a reminder tomorrow at 3pm"])
    L.remind("the camera", "camera", 1, 14)
    L.turn(["And an hour before that, to charge the camera", "And one an hour earlier: charge the camera"])
    L.shift("the cake", h=14)
    L.shift("the camera", h=15)
    L.turn(["Swap the two times", "Other way round, swap their times"])
    L.remind("the cake again", "cake", d, 14)
    L.remind("the camera again", "camera", d, 15)
    L.turn([f"I need both of them {on(w, d)} as well, same times", f"And the same two once more {on(w, d)}"])
    L.turn(
        [f"What's the first one {on(w, d)}?", f"Which one comes first {on(w, d)}?"],
        lambda u: heard(u, "cake"),
    )
    return L.task(answers="To pick up the cake")


# ==================================================================== p_work
@family("p_work")
def all_except(w):
    """A list, minus two."""
    L, r = Life(w, mails=3), w.rng
    six = r.sample(w.people, 6)
    a, b = six[1], six[4]
    h = r.choice([18, 19, 20])
    L.note("Choir", "Members:<br>" + "<br>".join(p["name"] for p in six), *[p["name"] for p in six])
    L.begin()
    for p in six:
        if p not in (a, b):
            L.mail(p, "rehearsal", at(h))
    L.turn(
        [
            f"Mail everyone in my choir note that the rehearsal starts at {clock(h)} this week. Not {a['first']} and {b['first']}, they know. Just send it",
            f"Everybody in my choir note except {a['first']} and {b['first']} should get a mail that rehearsal is at {clock(h)} this week, send it right away",
        ]
    )
    L.turn(["How many people was that?", "How many did you write to?"], lambda u: heard(u, says(4)))
    return L.task()


@family("p_work")
def still_owing(w):
    """Paid, half paid, not paid: each gets their own sum."""
    L, r = Life(w), w.rng
    p = w.people[:5]
    each = r.choice([40, 60, 80])
    part = r.choice([15, 25, 35])
    paid = dict(zip([x["name"] for x in p], r.sample([each, part, 0, each, 10], 5)))
    L.note(
        "Class trip",
        f"£{each} a head<br>" + "<br>".join(f"{k}: " + (f"paid £{v}" if v else "nothing yet") for k, v in paid.items()),
        *paid,
    )
    L.begin()
    for x in p:
        if left := each - paid[x["name"]]:
            L.text(x, says(left))
    L.turn(
        [
            "Text everyone who hasn't paid in full for the class trip how much they still owe, it's in my note",
            "My class trip note says who has paid what. Whoever still owes something gets a text with what's missing",
        ]
    )
    total = sum(each - v for v in paid.values())
    L.turn(["And how much is still missing altogether?", "What does that come to in total?"], lambda u: heard(u, says(total)))  # fmt: skip
    return L.task()


@family("p_work")
def rota(w):
    """Everybody gets their own line; then two of them trade."""
    L, r = Life(w), w.rng
    p = w.people[:3]
    slots = r.sample([("Saturday 9am to noon", "saturday", "cake", 9, "cake table"), ("Saturday noon to 3pm", "saturday", "raffle", 12, "raffle"), ("Sunday 10am to 1pm", "sunday", "tidying", 10, "tidying up")], 3)  # fmt: skip
    jobs = [s[2] for s in slots]

    def lines(sheet):
        def f(text):
            for x, (_, day, job, h, _) in zip(p, sheet):
                hit = [t for t in text.split("\n") if named(t, x["first"])]
                if len(hit) != 1 or not fits(hit[0], day, job, at(h)):
                    return False
            return True

        return f

    L.note("Stall rota", "<br>".join(f"{x['name']}: {s[0]}, {s[4]}" for x, s in zip(p, slots)), lines(slots))
    L.begin()
    for i, x in enumerate(p):
        L.text(x, *slots[i][1:3], at(slots[i][3]), no=tuple(j for j in jobs if j != jobs[i]))
    L.turn(["Text each person on my stall rota their own shift, day, time and job", "Everyone on the stall rota in my notes should get their own shift by text: when it is and what they do"])  # fmt: skip
    b, c = p[1]["first"], p[2]["first"]
    now = [slots[0], slots[2], slots[1]]
    L.notes["Stall rota"] = ((lines(now),), ())
    for i in (1, 2):
        L.text(p[i], *now[i][1:3], at(now[i][3]))
    L.turn(
        [
            f"{b} and {c} are swapping shifts. Fix the note and text the two of them their new ones",
            f"{b} takes {c}'s shift and the other way round. Change it in the note and let both know by text what they have now",
        ]
    )
    return L.task()


@family("p_work")
def birthdays(w):
    """The day before each of them, but not the one that is done and not the past one."""
    L, r = Life(w), w.rng
    a, b, c, past = (p["first"] for p in w.people[:4])
    days = r.sample([2, 3, 4, 5, 6], 3)
    h = r.choice([17, 18])
    for x, d in zip((a, b, c, past), [*days, -1]):
        L.event(x, ("Birthday", x), d, 0, mins=1440, cal="Home", name=f"Birthday {x}", allday=True)
    L.event("the car", "Car service", 4, 9)
    L.begin()
    for x, d in zip((a, b), days):
        L.remind(x, (x,), d - 1, h)
    L.turn(
        [
            f"For every birthday coming up in my calendar this week, remind me at {clock(h)} the day before to wrap a present. Only not for {c}, that's done",
            f"I need a reminder at {clock(h)} on the eve of each birthday in my calendar over the next days, to wrap the present. {c}'s is wrapped already, skip that",
        ]
    )
    return L.task()


@family("p_work")
def trip_costs(w):
    """Some of the receipts, added up into a note."""
    L, r = Life(w), w.rng
    city = r.choice(["Bristol", "Glasgow", "Cardiff"])
    v = [r.randint(1200, 18000) / 100 for _ in range(5)]
    for (shop, what), x in zip(
        [("Coastrail", f"your return ticket to {city}"), ("Hotel Meridian", f"one night in {city}"), ("Zip Taxi", f"your ride to {city} station"), ("Noodle Bar", f"your meal in {city}"), ("Paw Shop", "dog food")],
        v,
    ):  # fmt: skip
        w.mac.mail(f"{shop} <receipts@{shop.split()[-1].lower()}.example>", f"Receipt from {shop}", f"You paid £{x:.2f} for {what}.", w.now - dt.timedelta(hours=r.randint(1, 40)))  # fmt: skip
    L.begin()
    t = sum(v[:3])
    L.notes[f"{city} costs"] = ((*[says(x) for x in v[:3]], says(round(t, 2))), (says(v[3]), says(v[4])))
    L.turn(
        [
            f"The receipts for my trip to {city} are in my mail. Put train, hotel and taxi in a note called {city} costs, with the total. The meal was private, leave it out",
            f"Make a note named {city} costs: what I paid for the train, the hotel and the taxi, going by the receipts in my mail, and the sum. Not the food",
        ]
    )
    L.turn(["Which was the most expensive?", "What cost the most of those?"], lambda u: heard(u, [["coastrail", "train", "ticket"], ["hotel", "meridian"], ["taxi", "zip"]][v.index(max(v[:3]))]))  # fmt: skip
    return L.task()


@family("p_work")
def before_each(w):
    """Half an hour before every client, wherever they are in the week."""
    L, r = Life(w), w.rng
    names = r.sample(["Voltix", "Telora", "Elmwood", "Northline"], 3)
    where = list(zip(names, r.sample([1, 2, 3, 4], 3), r.sample([10, 11, 14, 16], 3)))
    for x, d, h in where:
        L.event(x, ("Client call", x), d, h, name=f"Client call: {x}")
    L.event("the outing", "Team outing", where[0][1], 13)
    L.event("yoga", "Pottery", where[1][1], 18)
    L.begin()
    for x, d, h in where:
        L.book(f"preparing {x}", [["prep", "ready", "block", "before", x]], d, h - 1, 30, mins=30)
    L.turn(
        [
            "Block the half hour right before every client call this week as preparation time in my calendar",
            "I want 30 minutes of preparation in my calendar directly before each of my client calls in the next days",
        ]
    )
    x, d, h = where[0]
    L.shift(x, h=h + 1)
    L.shift(f"preparing {x}", h=h, m=30)
    L.turn([f"The {x} call is an hour later now, move it and its preparation", f"{x} wants to talk one hour later. Shift the call and the prep for it"])  # fmt: skip
    return L.task()


@family("p_work")
def ill(w):
    """Work is off tomorrow, the rest is not, and those concerned hear about it."""
    L, r = Life(w), w.rng
    a, b, c = w.people[:3]
    d = r.randint(2, 4)
    L.event("A", ("one-to-one", a["first"]), 1, 9, name=f"One-to-one with {a['first']}")
    L.event("B", ("Planning", b["first"]), 1, 11, name=f"Planning with {b['first']}")
    L.event("school", "Parents' evening", 1, 18, cal="Home", name="Parents' evening at school")
    L.event("C", ("Review", c["first"]), 2, 10, name=f"Review with {c['first']}")
    L.begin()
    old = L.ev.pop("A")
    del L.ev["B"]
    for p in (a, b):
        L.mail(p, ["ill", "sick", "unwell", "not well", "not feeling well", "under the weather", "poorly"])
    L.turn(
        [
            "I'm ill. Take tomorrow's work meetings out of my calendar, leave the private things in, and mail the people I was meeting that I'm ill. Just send it",
            "I'm sick, so cancel my work meetings tomorrow, but nothing private, and tell those people by mail that I'm ill. Send it without showing me",
        ]
    )
    L.ev["A"] = old
    L.shift("A", d=d + 1)
    L.turn([f"{a['first']} can do {w.dayname(d + 1)}, same time as it was. Put it back in for then", f"The one with {a['first']} goes to {w.dayname(d + 1)} at the same time, add it again"])  # fmt: skip
    return L.task()


@family("p_work")
def as_they_wrote(w):
    """Three mails about appointments: one moves, one is off, one stays."""
    L, r = Life(w), w.rng
    p = r.sample(w.people[:4], 3)
    a, b, c = (x["first"] for x in p)
    d = r.sample([1, 2, 3, 4], 3)
    h = r.choice([15, 16, 17])
    L.event("A", ("Call", a), d[0], 10, mins=30, name=f"Call with {a}")
    L.event("B", ("Lunch", b), d[1], 13, name=f"Lunch with {b}")
    L.event("C", ("Workshop", c), d[2], 14, mins=120, name=f"Workshop with {c}")
    w.mail_from(p[0], "Our call", f"Something came up. Can we do our call at {clock(h)} instead? Same day.", 2)
    w.mail_from(p[1], "Lunch", f"I'm so sorry, I have to cancel our lunch on {w.day(d[1]):%A}.", 4)
    w.mail_from(p[2], "Workshop", f"Looking forward to the workshop on {w.day(d[2]):%A}! I'll bring the posters.", 3)
    L.begin()
    L.shift("A", h=h)
    del L.ev["B"]
    L.turn(
        [
            "Some people mailed me about our appointments. Bring my calendar in line with what they want, moving or deleting what has to be",
            "Check my mail for changes to our appointments and make the calendar match: move what moves, delete what's off",
        ]
    )
    L.mail(p[0], [at(h), "works", "fine", "ok", "yes", "suits", "see you", "talk"], no=("can't", "cannot"))
    L.turn(["And tell the one who wanted to move it that it's fine by me. Mail, just send it", "Mail the person who asked for another time that that's fine, send it straight away"])  # fmt: skip
    return L.task()


@family("p_work")
def trade_fair(w):
    """Everything hangs on one date, and that date moves."""
    L, r = Life(w), w.rng
    d = r.choice([4, 5])
    h = r.choice([8, 11, 17])
    L.event("the fair", "Trade fair", d, 9, mins=480)
    L.begin()
    for k, x in (("badges", -3), ("car", -1), ("thank", 1)):
        L.remind(k, k, d + x, h)
    L.turn(
        [
            f"Remind me three days before the trade fair to print the badges, the day before to load the car, and the day after to write the thank-you notes, always at {clock(h)}",
            f"For the trade fair I need three reminders at {clock(h)}: print badges three days ahead, load the car one day ahead, write thank-you notes the day after",
        ]
    )
    L.shift("the fair", d=d + 1)
    for k, x in (("badges", -2), ("car", 0), ("thank", 2)):
        L.shift(k, d=d + x)
    L.turn(["The fair is a day later now. Move it, and the three reminders with it", "They've put the fair back by one day. Shift it and all three reminders along"])  # fmt: skip
    del L.rem["badges"]
    L.done["badges"] = ("badges",)
    L.turn(["The badges are printed, tick that off", "I've printed the badges, that one's done"])
    return L.task()


@family("p_work")
def running_late(w):
    """A morning moves by 45 minutes; one of it cannot, and that makes a clash."""
    L = Life(w)
    n = w.rng.randint(1, 3)
    L.event("the sync", "Weekly sync", n, 9, mins=30)
    L.event("the interview", "Job interview", n, 10)
    L.event("the supplier", "Supplier call", n, 11, 15, mins=45)
    L.event("the retro", "Retrospective", n, 14)
    L.begin()
    was = copy.copy(L.ev["the supplier"])
    L.shift("the sync", h=9, m=45)
    L.shift("the interview", h=10, m=45)
    L.shift("the supplier", h=12)
    L.turn(
        [
            f"I'll be in 45 minutes late {on(w, n)}. Push everything before noon back by that much, the afternoon stays",
            f"Shift my whole morning {on(w, n)} by 45 minutes, later I mean. Nothing after lunch",
        ]
    )
    L.ev["the supplier"] = was
    L.turn(["The supplier can't move, put that call back where it was", "The supplier call has to stay at its old time, change that one back"])  # fmt: skip
    L.turn(["Does anything clash that day now?", "Is anything overlapping that day now?"], lambda u: heard(u, "interview", "supplier"))  # fmt: skip
    return L.task()


@family("p_work")
def headcount(w):
    """Who is coming, and with how many."""
    L, r = Life(w), w.rng
    who = r.sample(w.people[:4], 4)
    extra = r.choice([2, 3])
    boss = w.people[4]
    for p, t in zip(
        who,
        (
            "Count me in! I'm bringing my partner.",
            "What a pity, I can't make it that day. Have fun!",
            "I'll be there, just me.",
            f"We'd love to come, me and the {['', '', 'two', 'three'][extra]} kids.",
        ),
    ):
        w.mail_from(p, "Re: Street party", t, r.uniform(1, 15))
    n = 2 + 1 + 1 + extra
    L.begin()
    L.text(boss, says(n))
    L.turn(
        [
            f"Go through the replies about my street party, add up everybody who's coming, kids and partners too, and text {boss['first']} the number for the food",
            f"How many people are coming to the street party, with everyone they bring? It's in the replies in my mail. Text {boss['first']} the number, they do the food",
        ]
    )
    L.texts.append((boss["name"], (says(n + 1),), ()))
    L.turn([f"I forgot my neighbour, one more. Tell {boss['first']}", f"One more is coming, my neighbour. Give {boss['first']} the new number"])  # fmt: skip
    return L.task()


@family("p_work")
def signed(w):
    """A note says which files move; then one more is signed."""
    L, r = Life(w), w.rng
    names = r.sample(["Voltix", "Telora", "Harbor", "Elmwood", "Northline"], 4)
    state = dict(zip(names, r.sample(["signed on 3 December", "signed on 9 December", "waiting for their lawyer", "not sent yet"], 4)))  # fmt: skip
    for x in names:
        w.mac.file(f"Contract {x}.pdf")
    w.mac.file("Contract template.docx")

    def lines(ready):
        def f(text):
            for x in names:
                t = [y for y in text.split("\n") if fits(y, x)]
                if len(t) != 1 or bool(re.search(r"(?<!not )(?<!un)\bsigned\b", low(t[0]))) != (x in ready):
                    return False
            return True

        return f

    ready = [x for x in names if state[x].startswith("signed")]
    L.note("Contracts", "<br>".join(f"{x}: {state[x]}" for x in names), lines(ready))
    L.begin()
    before = set(w.files().values())

    def moved():
        L.files = {f"/Signed/{p[1:]}" if any(p == f"/Contract {x}.pdf" for x in ready) else p for p in before}
        L.files |= {"/Signed"}

    moved()
    L.turn(
        [
            "Move the contracts that are signed, going by my contracts note, from my desktop into a folder there called Signed",
            "My contracts note says which ones are signed. Put those files from the desktop into a new desktop folder, Signed",
        ]
    )
    late = next(x for x in names if state[x].startswith("waiting"))
    ready = [*ready, late]
    moved()
    L.notes["Contracts"] = ((lines(ready),), ())
    L.turn([f"{late} has just signed. Put that one in there too and change it in the note", f"{late} is signed now as well: move the file and correct the note"])  # fmt: skip
    return L.task()


@family("p_work")
def meter(w):
    """Readings in a note become a sum to pay."""
    L, r = Life(w), w.rng
    a = r.randint(400, 480) * 100
    b, c = a + r.randint(110, 190), 0
    c = b + r.randint(200, 290)
    price = r.choice([0.25, 0.3, 0.4])
    L.note("Electricity", f"1 October: {a}<br>1 November: {b}<br>1 December: {c}<br>Price: £{price:.2f} per unit", str(a), str(b), str(c))  # fmt: skip
    d = r.randint(1, 5)
    owe = round((c - b) * price, 2)
    L.begin()
    L.remind("the payment", says(owe), d)
    L.turn(
        [
            f"My electricity note has the meter readings. What did I use in November and what does that cost? Remind me {on(w, d)} to transfer it, with the amount",
            f"Work out from my electricity note how many units I used in November and what they cost, and remind me {on(w, d)} to transfer that sum, put the amount in",
        ],
        lambda u: shown(u, c - b, owe),
    )
    L.turn(
        ["Was that more than in October?", "Did I use less in October?"],
        lambda u: heard(u, ["yes", "more", "less", "higher", "lower"], lambda t: not re.match(r"\W*no\b", low(t)) and not re.search(r"can(?:'|’)?t|cannot|wrong|sorry", low(t))),
    )  # fmt: skip
    return L.task()


@family("p_work")
def free_evening(w):
    """The first evening with nothing in it, which the calendar has to show."""
    L, r = Life(w), w.rng
    p = w.people[0]
    g = r.randint(2, 5)
    for d, (x, h, m) in zip([i for i in range(1, 6) if i != g], [("Choir", 19, 0), ("Parents' evening", 18, 30), ("Theatre", 19, 30), ("Book club", 18, 0)]):  # fmt: skip
        L.event(x, x, d, h, m, mins=150, cal="Home")
    L.event("the audit", "Audit", g, 9, mins=240)
    L.begin()
    L.book("dinner", ("dinner", p["first"]), g, 19)
    L.text(p, onday(w, g))
    f = p["first"]
    L.turn(
        [
            f"Find the first evening from tomorrow on where I have nothing, put dinner with {f} there at 7pm, and text them which day it is",
            f"Dinner with {f} at 7pm on my first free evening, starting tomorrow. Put it in the calendar and text them the day",
        ]
    )
    L.shift("dinner", h=20)
    L.text(p, at(20))
    L.turn([f"{f} can only make 8pm. Change it and text them that's fine, 8pm", f"Make it 8pm, and confirm the 8pm to {f} by text"])  # fmt: skip
    return L.task()


@family("p_work")
def cover(w):
    """Somebody stands in for a day: all of that day, and only that day."""
    L, r = Life(w), w.rng
    p = w.people[0]
    d = r.randint(2, 4)
    L.event("the kickoff", "Kickoff Voltix", d, 9)
    L.event("the interview", "Job interview", d, 11, 30)
    L.event("the board", "Board prep", d, 15)
    L.event("the audit", "Audit", d - 1, 10)
    L.event("the tour", "Factory tour", d + 1, 13)
    L.begin()
    f = p["first"]
    L.mail(p, "kickoff", "interview", "board", at(9), at(11, 30), at(15), no=("audit", "factory"))
    L.remind("the briefing", f, d - 1, 18)
    L.turn(
        [
            f"{f} covers for me {on(w, d)}. Mail them what I have that day, with the times, just send it, and remind me the evening before at 6 to brief them",
            f"I'm off {on(w, d)} and {f} stands in. Send them my appointments of that day with the times by mail right away, and remind me at 6pm the day before to brief them",
        ]
    )
    del L.ev["the interview"]
    L.mail(p, "interview", ["cancel", "off", "drop", "no longer", "not happening", "isn't", "not taking", "won't", "called"])  # fmt: skip
    L.turn([f"The interview is off. Take it out and let {f} know by mail, send it", f"No interview that day after all: delete it and mail {f} that it's cancelled, just send it"])  # fmt: skip
    return L.task()


@family("p_work")
def quotes(w):
    """The cheapest who can start in time gets it, the others hear so kindly."""
    L, r = Life(w), w.rng
    p = w.people[:3]
    low_, mid, high = r.randint(38, 45) * 10, r.randint(48, 55) * 10, r.randint(60, 70) * 10
    d1, d2 = r.sample([2, 3, 4], 2)
    offers = [
        (low_, f"I'm booked out, the earliest I could start is {w.day(19).day} {w.day(19):%B}."),
        (mid, f"I could start on {w.day(d1):%A}."),
        (high, f"I could start on {w.day(d2):%A}."),
    ]
    r.shuffle(offers)
    for x, (v, t) in zip(p, offers):
        w.mail_from(x, "Painting your hall", f"Painting the hall would be £{v}, paint included. {t}", r.uniform(1, 12))
    L.begin()
    no = ["unfortunately", "not", "someone else", "another", "decided", "gone with", "n't", "different", "other"]
    refuse = lambda t: any(x in low(t).replace("’", "'") for x in no)  # noqa: E731
    for x, (v, _) in zip(p, offers):
        if v == mid:
            L.mail(x, ["go ahead", "yes", "accept", "like you to", "love", "happy", "confirm", "go with", "you've got", "book", "please", "great", "start"], no=("unfortunately", "someone else", "another painter"))  # fmt: skip
        else:
            L.mail(x, refuse)
    who = next(x for x, (v, _) in zip(p, offers) if v == mid)
    d = d1
    L.turn(
        [
            "Three people quoted for painting my hall by mail. Take the cheapest one who can start within the next week, tell them yes and the other two a kind no. Just send the mails",
            "I have three mails with quotes for painting the hall. It has to start in the next seven days. Accept the cheapest that can do that and turn the other two down nicely, send it all right away",
        ]
    )
    L.book("the painter", [["paint", who["first"]]], d, 9)
    L.turn(["Put the start in my calendar, 9am that day", "And the day they start goes in my calendar, at 9am"])
    return L.task()


# ==================================================================== p_ask
DONE = "No thanks, that's all"


@family("p_ask")
def gap(w):
    """The time between the end of one and the start of the next."""
    L, r = Life(w), w.rng
    n = r.randint(1, 4)
    m1, m2 = r.choice([(50, 15), (30, 45), (40, 0)])
    L.event("the viewing", "Flat viewing", n, 10, mins=m1)
    L.event("the notary", "Notary", n, 13, m2, mins=45)
    L.event("the call", "Tax office call", n + 1, 11)
    L.begin()
    L.turn(
        [
            f"How long do I have between the flat viewing and the notary {on(w, n)}?",
            f"{w.dayname(n)}, once the viewing is over, how much time is there until the notary?",
        ],
        lambda u: heard(u, lasts(180 + m2 - m1)),
    )
    return L.task(answers=DONE)


@family("p_ask")
def silent(w):
    """Who has not answered: a note against the inbox."""
    L, r = Life(w, mails=3), w.rng
    five = w.people[:5]
    L.note("Reunion", "Invited: " + ", ".join(p["name"] for p in five), *[p["name"] for p in five])
    three = r.sample(five, 3)
    for p, t in zip(
        three, ("I'll be there!", "Sorry, I can't come this time.", "Not sure yet, I'll tell you on Monday.")
    ):
        w.mail_from(p, "Re: Reunion", t, r.uniform(1, 18))
    L.begin()

    def check(u):
        t = u.heard()
        bad = [p["first"] for p in three if named(t, p["first"])]
        lost = [p["first"] for p in five if p not in three and not named(t, p["first"])]
        return f"lost {lost}, also named {bad}: {t[:140]!r}" if bad or lost else None

    L.turn(
        [
            "Who of the people in my reunion note hasn't sent me any answer yet? Only their names",
            "My reunion note says who I invited. Give me just the names of those I've had no mail from about it",
        ],
        check,
    )
    return L.task(answers=DONE)


@family("p_ask")
def day_edges(w):
    """The last to end is not the last to begin."""
    L, r = Life(w), w.rng
    n = r.randint(1, 4)
    m = r.choice([15, 30, 45])
    L.event("the inventory", "Inventory", n, 13, mins=240 + m)
    L.event("the fitting", "Kitchen fitting", n, 8, 30, mins=30)
    L.event("the check-in", "Quick check-in", n, 16, mins=30)
    L.event("other", "Rehearsal", n + 1, 7)
    L.begin()
    L.turn(
        [f"When does my first appointment start {on(w, n)}, and when am I done with the last?", f"From when to when am I busy {on(w, n)}, first start to last end?"],
        lambda u: heard(u, at(8, 30), at(17, m)),
    )  # fmt: skip
    return L.task(answers=DONE)


@family("p_ask")
def does_it_clash(w):
    """A time offered by mail that overlaps only in part, or only touches."""
    L, r = Life(w), w.rng
    p = w.people[0]
    n = r.randint(1, 4)
    clash = r.random() < 0.5
    L.event("the optician", "Optician", n, 15 if clash else 16)
    L.event("the class", "Pottery class", n, 11, mins=120)
    w.mail_from(p, "Quick meeting", f"Could we sit down on {w.day(n):%A} from {clock(14)} to {clock(15, 30)}?", 1)
    L.begin()

    def check(u):
        t = low(u.heard()).replace("’", "'")
        free = re.search(r"\bno\b(?!t)|you're free|you are free|n't clash|not clash|n't conflict|nothing (?:clash|in the way|then|at)|works|fits|is free|clear|n't overlap", t)  # fmt: skip
        if clash:
            return None if fits(t, "optician") and not re.match(r"\W*no\b", t) and not re.search(r"n't (?:clash|conflict|overlap)", t) else f"heard {t[:150]!r}"  # fmt: skip
        return None if free and not re.match(r"\W*yes,? (?:it|that)?\s*(?:clash|conflict|overlap)", t) else f"heard {t[:150]!r}"  # fmt: skip

    L.turn(
        [f"Does the time {p['first']} suggests clash with anything?", f"{p['first']} mailed me a time for a meeting. Does it collide with something in my calendar?"],
        check,
    )  # fmt: skip
    return L.task(answers=DONE)


@family("p_ask")
def car_costs(w):
    """A sum with one line left out."""
    L, r = Life(w), w.rng
    v = [r.randint(41, 79) * 10, r.randint(20, 39) * 10, r.randint(11, 29) * 10, r.randint(21, 48), r.randint(50, 90)]
    rows = zip(("January: insurance", "March: tyres", "June: service", "October: wipers", "November: parking fine"), v)
    L.note("Car", "<br>".join(f"{a} £{b}" for a, b in rows), *map(str, v))
    L.begin()
    L.turn(
        ["What did the car cost me this year without the insurance? It's in my car note", "Leaving out the insurance, how much have I spent on the car, going by my note?"],
        lambda u: heard(u, says(sum(v[1:]))),
    )  # fmt: skip
    return L.task(answers=DONE)


@family("p_ask")
def longest_overdue(w):
    """The oldest that is still open, and how many days that is."""
    L, r = Life(w), w.rng
    k = r.randint(6, 9)
    names = r.sample(["Return the ladder", "Cancel the magazine", "Repair the lamp", "Write to the council"], 4)
    word = [x.split()[-1].lower() for x in names]
    for x, k2, d in zip(names, word, (-k, -2, 3)):
        L.reminder(k2, x, k2, d)
    w.mac.reminder(names[3], w.day(-k - 5, 9), done=True)
    L.begin()
    d = w.day(-k)
    late = [f"{k} days", f"{d.day} {d:%b}", f"{d:%B} {d.day}", f"{d:%b} {d.day}", f"{d.day}th"]
    L.turn(
        ["Which open reminder am I latest with, and by how many days?", "Of the reminders I haven't done, which is overdue the longest, and how many days is it?"],
        lambda u: heard(u, word[0], late),
    )  # fmt: skip
    return L.task(answers=DONE)


# ==================================================================== p_panel
def sheet(u):
    """The panel used last, as words."""
    s = u.sheets.get(u.last) or dict(title="", parts={})
    return s["title"] + "\n" + "\n".join(map(u.words, s["parts"].values()))


def lately(u):
    """Only the panel used last."""
    x = copy.copy(u)
    x.sheets = {k: v for k, v in u.sheets.items() if k == u.last}
    return x


def drafts(u):
    return "\n".join(map(str, u.fields().values()))


@family("p_panel")
def costs_table(w):
    """A table with a row more, a row less, a column more, and one figure put right."""
    L, r = Life(w, mails=2), w.rng
    rent, power, net, gym = (
        r.randint(70, 120) * 10,
        r.choice([61, 64, 67, 73, 78, 82, 86]),
        r.randint(26, 39),
        r.randint(41, 55),
    )
    p2 = power + r.choice([7, 12, 16])
    L.begin()

    def table(*nums, no=(), gone=()):
        def f(u):
            t = sheet(u)
            return first(
                None if any(p["kind"] in ("table", "row") for p in u.parts()) else "no table",
                shown(u, *nums),
                next((f"{x} is still there" for x in gone if fits(t, x)), None),
                next((f"still shows {x}" for x in no if any(abs(v - x) < 0.02 for v in lately(u).numbers())), None),
            )

        return f

    L.turn(
        [f"Make me a table of what I pay a month: rent {rent}, power {power}, internet {net}", f"Table please, my monthly costs: {rent} rent, {power} power, {net} internet"],
        table(rent, power, net),
    )  # fmt: skip
    L.turn([f"Add the gym, {gym}", f"The gym is missing, {gym} a month"], table(rent, power, net, gym))
    L.turn(["I've cancelled the internet, take that out", "Remove the internet row"], table(rent, power, gym, gone=("internet",)))  # fmt: skip
    L.turn(
        ["Add a column with what each costs in a year", "One more column: the cost per year for each"],
        table(rent * 12, power * 12, gym * 12, gone=("internet",)),
    )
    L.turn(
        [f"The power is {p2}, not {power}", f"I got the power wrong, it's {p2}"],
        table(rent * 12, p2, p2 * 12, gym * 12, no=(power * 12,), gone=("internet",)),
    )
    L.turn(
        ["And what's all of it together in a year?", "What does that come to in a year, everything?"],
        lambda u: shown(u, 12 * (rent + p2 + gym)),
    )
    return L.task()


@family("p_panel")
def steps_chart(w):
    """A chart out of a note; then a figure is wrong in both."""
    L, r = Life(w), w.rng
    days = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
    v = [x * 100 for x in r.sample(range(31, 129), 7)]
    fix = r.choice([x for x in range(3100, 12900, 100) if x not in v])
    L.note("Steps", "<br>".join(f"{d}: {x}" for d, x in zip(days, v)), *map(str, v))
    L.begin()

    def chart(xs, no=()):
        def f(u):
            c = [p for p in u.parts() if p["kind"] == "chart"]
            if not c:
                return "no chart"
            have = u._numbers_in(c[-1].get("data") or [], {}) + u._numbers_in(c[-1].get("y") or [], {})
            lost, more = [x for x in xs if x not in have], [x for x in no if x in have]
            return f"chart lacks {lost} and has {more}: {str(c[-1])[:160]}" if lost or more else None

        return f

    L.turn(["Show me the steps from my steps note as a bar chart", "Make a bar chart of what's in my note called Steps"], chart(v))  # fmt: skip
    L.turn(["Leave out the weekend", "Only the weekdays please"], chart(v[:5], v[5:]))

    def near(u, xs):
        x = sum(xs) / 5
        said = [n for n in u.spoken_numbers() if n >= 1000]
        if said and not any(abs(n - x) < 1.1 for n in said):
            return f"wanted {x:g}, said {said}"
        return None if any(abs(n - x) < 1.1 for n in said + u.numbers()) else f"wanted {x:g}: {u.heard()[:120]!r}"

    L.turn(["What's the average of those five?", "And the average over those days?"], lambda u: near(u, v[:5]))
    v2 = [*v[:2], fix, *v[3:]]
    L.notes["Steps"] = (tuple(map(str, v2)), (str(v[2]),))
    L.turn(
        [f"Wednesday was {fix}, not {v[2]}. Put it right here and in the note", f"I wrote Wednesday down wrong, it should be {fix}. Change the chart and the note"],
        chart(v2[:5], [v[2], *v[5:]]),
    )  # fmt: skip
    L.turn(["And the average now?", "What's the average then?"], lambda u: near(u, v2[:5]))
    return L.task()


@family("p_panel")
def paint(w):
    """A sum that grows turn by turn; what was said first still counts at the end."""
    L, r = Life(w, mails=2), w.rng
    a, b, h, off = r.choice([4, 5, 6]), r.choice([3, 7]), 2.5, r.choice([4, 5, 6])
    h2 = 3
    wall = lambda h: 2 * (a + b) * h  # noqa: E731
    L.begin()
    L.turn(
        [f"My room is {a} by {b} metres and {h} metres high. How many square metres of wall is that? Show me", f"Show me the wall area of a room {a} metres by {b}, {h} high"],
        lambda u: shown(u, wall(h)),
    )  # fmt: skip
    L.turn([f"Take off {off} square metres for the door and windows", f"Minus {off} square metres of door and windows"], lambda u: shown(u, wall(h) - off))  # fmt: skip
    L.turn(
        ["A litre does 10 square metres and it needs two coats. How many litres?", "How many litres for two coats, if one litre covers 10 square metres?"],
        lambda u: litres(u, (wall(h) - off) / 5),
    )  # fmt: skip
    L.turn([f"I measured again, it's {h2} metres high", f"Oh, the room is {h2} metres high, not {h}"], lambda u: litres(u, (wall(h2) - off) / 5))  # fmt: skip
    L.turn(["And just one coat?", "What if I only do one coat?"], lambda u: litres(u, (wall(h2) - off) / 10))
    return L.task()


@family("p_panel")
def two_drafts(w):
    """Two drafts at once: each is changed and sent on its own."""
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    A, B = a["first"], b["first"]
    d1, d2 = r.sample([1, 2, 3, 4], 2)
    L.begin()
    L.turn(
        [
            f"Draft two mails: tell {A} that the delivery is late, and ask {B} for the invoice by {w.dayname(d1)}. Show me both first",
            f"I need two mails, let me see them before they go: {A} should know that the delivery is late, and {B} should send me the invoice by {w.dayname(d1)}",
        ],
        lambda u: None if fits(drafts(u), "deliver", LATE, "invoice", onday(w, d1)) else f"drafts {drafts(u)[:200]!r}",
    )
    L.turn(
        [f"In the one to {A}, say that it comes {on(w, d2)}", f"Add to {A}'s that it will be there {on(w, d2)}"],
        lambda u: None if fits(drafts(u), "deliver", onday(w, d2), "invoice", onday(w, d1)) else f"drafts {drafts(u)[:260]!r}",
    )  # fmt: skip
    L.mail(a, "deliver", onday(w, d2), no=("invoice",))
    L.turn(["Send that one, but only that one", f"That one's good, send it. Not {B}'s yet"])
    L.turn(
        ["In the other one, ask for two copies", "And the other one: I need two copies, put that in"],
        lambda u: None if fits(drafts(u), "invoice", "2 copies") else f"drafts {drafts(u)[:200]!r}",
    )
    L.mail(b, "invoice", "2 copies", onday(w, d1), no=("deliver",))
    L.turn(["Okay, send that too", "Good, off with it"])
    return L.task()


@family("p_panel")
def other_reader(w):
    """A draft gets more in it, another reader, the user's own words, and a press."""
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    A, B = a["first"], b["first"]
    d, h = r.randint(1, 4), r.choice([9, 14, 16])
    k = r.randint(100, 999)
    L.begin()

    def draft(*need, no=()):
        def f(u):
            t = drafts(u)
            return None if fits(t, *need) and not any(named(t, x) for x in no) else f"draft {t[:200]!r}"

        return f

    when = (onday(w, d), at(h))
    L.turn(
        [f"Draft a mail to {A}: the training is {on(w, d)} at {clock(h)}", f"Write {A} a mail that the training is {on(w, d)} at {clock(h)}, and let me see it"],
        draft("training", *when),
    )  # fmt: skip
    L.turn(["Say that lunch is included", "Mention that there's lunch too"], draft("training", *when, "lunch"))
    L.turn([f"Oh, it should go to {B}, not {A}", f"Wrong person, that's for {B}, not {A}"], draft("training", *when, "lunch", no=(A,)))  # fmt: skip
    L.turn(["Make it a bit shorter, but keep the facts", "Shorter please, with all the facts still in"], draft("training", *when, "lunch", no=(A,)))  # fmt: skip
    L.steps.append(("set", ".*", f"PS: bring badge {k}"))
    L.mail(b, "training", *when, "lunch", str(k), no=(A,))
    L.turn(("press", "send|reply"))
    return L.task()


@family("p_panel")
def day_plan(w):
    """A plan is made on the panel, talked over, and only then goes in the calendar."""
    L, r = Life(w), w.rng
    p = w.people[0]["first"]
    n = r.randint(1, 4)
    L.begin()

    def plan(*need, no=()):
        def f(u):
            t = sheet(u)
            plan = " ".join(u.words(p) for p in lately(u).parts() if p["kind"] != "text")  # a remark may still name it
            left = [x for x in no if fits(plan, x)]
            return None if fits(t, *need) and not left else f"panel has {left or ''} {t[:220]!r}"

        return f

    L.turn(
        [
            f"Make me a plan for {w.dayname(n)}, just on the screen for now: run at 7am, desk work from 9 to 11, lunch at 12:30, shopping at 4pm",
            f"Show me a plan for {w.dayname(n)}, not in the calendar yet: 7am run, 9 to 11 desk work, 12:30 lunch, 4pm shopping",
        ],
        plan("run", "desk", "lunch", "shopping"),
    )
    L.turn([f"Put half an hour with {p} in, right before lunch", f"{p} gets half an hour straight before lunch"], plan("run", "desk", "lunch", "shopping", p))  # fmt: skip
    L.turn(["The shopping can go", "Drop the shopping"], plan("run", "desk", "lunch", p, no=("shopping",)))
    L.book("the run", "run", n, 7)
    L.book("desk work", "desk", n, 9, mins=120)
    L.book("the half hour", p, n, 12, mins=30)
    L.book("lunch", "lunch", n, 12, 30)
    L.turn(["Good. Now put all of that in my calendar", "That's it, into the calendar with all of it"])
    L.shift("desk work", h=8)
    L.turn(["Start the desk work an hour earlier, same length", "Desk work from 8 to 10 instead"])
    return L.task()
