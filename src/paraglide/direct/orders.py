"""Typed orders: `event {"id":"e3","start":"2026-12-26 15:00"}` as what the apps take.

An order names things by their number and says what they should be. How long an
event was, which calendar it is in, what a file's ending is and how the app
wants to hear it is worked out here, once, instead of by a model each time.
Every order also says how to take it back.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
from dataclasses import dataclass, field

from ..scripting import quoted
from . import regular
from .dates import said_by
from .known import Item, Known, is_news, same_reach, stamp

VERBS = ("event", "reminder", "note", "mail", "text", "file", "folder", "music", "person", "mac", "every", "undo")
_NEW_ID = re.compile(r'\bid\s+(?:"((?:[^"\\]|\\.)*)"|(\S+))')
_ADDRESS = re.compile(r"[^@\s<>\"]+@[^@\s<>\"]+\.[^@\s<>\"]+$")
_PHONE = re.compile(r"\+?[\d\s()./-]{6,20}$")
FIELDS = {
    "event": {"id", "title", "start", "end", "minutes", "place", "calendar", "notes", "allday", "gone", "repeat"},
    "reminder": {"id", "text", "due", "notes", "list", "done", "gone"},
    "note": {"id", "title", "text", "add", "gone"},
    "mail": {"to", "cc", "subject", "text", "re", "fwd", "id", "move", "read", "flag"},
    "text": {"to", "text"},
    "file": {"id", "to", "copy", "name", "names", "gone"},
    "folder": {"name", "in"},
    "music": {"do", "volume", "play", "app"},
    "person": {"id", "name", "phone", "email", "also"},
    "mac": {"volume", "mute", "dark", "do", "quit"},
    "every": {"id", "at", "days", "day", "do", "say", "gone"},
    "undo": set(),
}


REPEATS = {
    "daily": "FREQ=DAILY",
    "weekdays": "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR",
    "weekly": "FREQ=WEEKLY",
    "monthly": "FREQ=MONTHLY",
    "yearly": "FREQ=YEARLY",
}


class Wrong(ValueError):
    """Why an order cannot be carried out, in words the planner can act on."""


class Which(ValueError):
    """Several people of that name: the user says which."""

    def __init__(self, name, people):
        super().__init__(name)
        self.name, self.people = name, people


@dataclass
class Plan:
    steps: list = field(default_factory=list)  # (app, statement) | command line
    says: str = ""  # what it did, for the conversation and for the user
    back: list = field(default_factory=list)  # steps that take it back
    after: object = None  # (answers) -> None: what is known now
    otherwise: dict = field(default_factory=dict)  # step -> another way when it fails
    made: str = ""  # how the later steps call what the first one makes; its id takes the place of this
    kind: str = "outgoing message"  # and what that is


# "[Your Name]": a gap a model leaves in a letter.
_BLANK = re.compile(r"\[(?:your|my|the|insert|name|date|time|sender|recipient)\b[^\]]{0,30}\]", re.I)


def parse(line: str):
    """(verb, dict) for an order, else None. Raises Wrong for a broken one."""
    verb, _, rest = line.strip().partition(" ")
    if verb not in VERBS:
        return None
    if verb == "undo":
        return verb, {}
    rest = rest.strip()
    if verb == "folder" and rest.startswith('"'):
        rest = '{"name":' + rest + "}"
    if not rest.startswith("{"):
        return None
    try:
        d = json.loads(rest, strict=False)
    except ValueError:
        fixed = re.sub(
            r'([{,]\s*")(\w+):(-?\d+(?:\.\d+)?|true|false)(?=\s*[,}])',
            r'\1\2":\3',
            re.sub(r"\}\s*[.;,]?\s*$", "}", rest),
        )  # "minutes:60
        try:
            d, end = json.JSONDecoder(strict=False).raw_decode(fixed)
        except ValueError as exc:
            raise Wrong(f"{verb} takes one line of JSON ({exc})") from None
    if not isinstance(d, dict):
        raise Wrong(f"{verb} takes a JSON object")
    if not set(d) & FIELDS[verb]:
        raise Wrong(f"{verb} takes {', '.join(sorted(FIELDS[verb]))}")
    d = {k: v for k, v in d.items() if k in FIELDS[verb]}
    if verb in ("mail", "text") and (blank := _BLANK.search(str(d.get("text") or ""))):
        raise Wrong(f"{blank[0]} is still to be filled in. Write what belongs there, or leave it out")
    return verb, d


def is_order(line: str) -> bool:
    verb, _, rest = line.strip().partition(" ")
    return verb in VERBS and (verb == "undo" or rest.lstrip().startswith("{") or verb == "folder")


def line(d: dict) -> str:
    """{"mail": {...}} on a button, as the line the planner writes."""
    if len(d) == 1 and (verb := next(iter(d))) in VERBS:
        return "undo" if verb == "undo" else f"{verb} {json.dumps(d[verb], ensure_ascii=False)}"
    raise Wrong('do is an order, like {"reminder":{"id":"r2","done":true}}')


def when(value, what="start") -> dt.datetime:
    try:
        v = dt.datetime.fromisoformat(str(value).strip().replace("Z", ""))
    except ValueError:
        raise Wrong(f'{what} is written like "2026-12-26 15:00", not {value!r}') from None
    return v.replace(tzinfo=None, second=0, microsecond=0)


def body_html(text: str) -> str:
    return html.escape(text, quote=False).replace("\n", "<br>")


class Orders:
    def __init__(self, known: Known):
        self.k = known
        known.archive = lambda: self._mailbox("archive")

    # ------------------------------------------------------------- helpers
    def thing(self, ref, kind) -> Item:
        i = self.k.items.get(str(ref))
        if i is None or i.kind != kind:
            raise Wrong(f"there is no {ref} among the {kind}")
        return i

    def things(self, refs, kind) -> list[Item]:
        refs = refs if isinstance(refs, list) else [refs]
        if kind == "mail":
            groups = {
                "newsletters": is_news,
                "newsletter": is_news,
                "unread": lambda m: not m["read"],
                "all": lambda m: True,
            }
            refs = [
                r
                for x in refs
                for r in ([i.ref for i in self.k.have("mail") if groups[x](i.data)] if x in groups else [x])
            ]
        if not refs:
            raise Wrong("no id given")
        return [self.thing(r, kind) for r in dict.fromkeys(map(str, refs))]

    @staticmethod
    def at(v: dt.datetime) -> str:
        return said_by(v, dt.date.today())

    async def plan(self, verb: str, d: dict) -> Plan:
        if verb == "undo":
            return self.undo()
        return await getattr(self, verb)(d)

    def undo(self) -> Plan:
        if not self.k.undo:
            raise Wrong("there is nothing to take back")
        # All of what the last request did, the latest first.
        turn, last = self.k.undo[-1][3:], []
        while self.k.undo and self.k.undo[-1][3:] == turn:
            last.append(self.k.undo.pop())
        stays = [u[0] for u in last if not u[1] and not getattr(u[2], "alone", False)]
        last = [u for u in last if u[1] or getattr(u[2], "alone", False)]
        if not last:
            raise Wrong(f"this cannot be taken back: {'; '.join(stays)}")

        def after(answers):
            for _, steps, known, *_ in last:
                mine, answers = answers[: len(steps)], answers[len(steps) :]
                if known:
                    known(mine)
            self.k.read_at.clear()  # the apps know best how it is now

        return Plan(
            [step for u in last for step in u[1]],
            f"took back: {'; '.join(u[0] for u in last)}"
            + (f" (what cannot be taken back: {'; '.join(stays)})" if stays else ""),
            [],
            after,
        )

    # ------------------------------------------------------------- at set times
    async def every(self, d) -> Plan:
        path = self.k.regular
        if not path:
            raise Wrong("nothing can be done at a set time here, only in the EcoGPT app")
        was = regular.load(path)
        old = next((r for r in was if r["id"] == str(d.get("id"))), None)
        if "id" in d and old is None:
            raise Wrong(f"there is no {d['id']} among what is done at set times")
        if d.get("gone") is True:
            if old is None:
                raise Wrong("no id given")
            rows, says = [r for r in was if r is not old], f"{old['id']} no longer done: {regular.told(old)}"
        else:
            try:
                row = regular.entry(d, old)
            except ValueError as exc:
                raise Wrong(str(exc)) from None
            row["id"] = old["id"] if old else f"s{max([int(r['id'][1:]) for r in was] or [0]) + 1}"
            rows = [row if r is old else r for r in was] if old else [*was, row]
            if len(rows) > regular.MOST:
                raise Wrong(f"there are {regular.MOST} of these already")
            says = f"{row['id']} from now on {regular.told(row)}" + (f" (was {regular.told(old)})" if old else "")
        p = Plan([], says, [], lambda _: regular.save(path, rows))
        p.gone = lambda _: regular.save(path, was)
        p.gone.alone = True
        return p

    # ------------------------------------------------------------- calendar
    def _event(self, i: Item) -> str:
        return f"(first event of calendar {quoted(i.data['calendar'])} whose uid is {quoted(i.id)})"

    def once_more(self, i: Item, ident: str, data: dict) -> None:
        """Deleted, and now wanted after all: the same thing under its new id."""
        self.k.undo[:] = [
            (u[0], [(app, st.replace(quoted(i.id), quoted(ident))) for app, st in u[1]], *u[2:]) for u in self.k.undo
        ]
        i.id, i.data = ident, data
        self.k.order[i.kind].append(i.ref)
        self.k.undo[:] = [u for u in self.k.undo if not re.match(rf"{i.ref} (?:taken out|deleted)", u[0])]

    async def event(self, d) -> Plan:
        gone = self.k.dropped(d["id"]) if "id" in d and d.get("gone") is not True else None
        if gone is not None and gone.kind == "calendar" and isinstance(gone.data.get("start"), dt.datetime):
            # "Clear my afternoon." And a breath later: "Move all of it to Thursday."
            was = gone.data
            start = when(d["start"]) if d.get("start") else was["start"]
            end = (
                when(d["end"], "end")
                if d.get("end")
                else start
                + (dt.timedelta(minutes=int(d["minutes"])) if d.get("minutes") else was["end"] - was["start"])
            )
            d = dict(
                title=was["title"],
                place=was.get("place") or "",
                calendar=was.get("calendar") or "",
                allday=bool(was.get("allday")),
            ) | {k: v for k, v in d.items() if k != "id"}
            d |= dict(start=f"{start:%Y-%m-%d %H:%M}", end=f"{end:%Y-%m-%d %H:%M}")
        else:
            gone = None
        if "id" in d and (d["id"] in self.k.items or not (d.get("title") and d.get("start"))):
            return self._change_event(d)
        if not d.get("title") or not d.get("start"):
            raise Wrong("a new event needs title and start")
        allday = d.get("allday") is True
        start = when(d["start"])
        if allday:
            start = start.replace(hour=0, minute=0)
        end = (
            when(d["end"], "end")
            if d.get("end")
            else start + (dt.timedelta(days=1) if allday else dt.timedelta(minutes=int(d.get("minutes") or 60)))
        )
        if end <= start:
            raise Wrong("the end is not after the start")
        names = [n for n, w in self.k.calendars if w]
        cal = next(
            (n for n in names if n.casefold() == str(d.get("calendar", "")).casefold()), names[0] if names else None
        )
        props = {"summary": quoted(str(d["title"])), "start date": self.at(start), "end date": self.at(end)}
        if allday:
            props["allday event"] = "true"
        if d.get("place"):
            props["location"] = quoted(str(d["place"]))
        if d.get("notes"):
            props["description"] = quoted(str(d["notes"]))
        if d.get("repeat"):
            if (often := str(d["repeat"]).strip().lower()) not in REPEATS:
                raise Wrong(f"repeat is one of {', '.join(REPEATS)}")
            props["recurrence"] = quoted(REPEATS[often])
        target = f"calendar {quoted(cal)}" if cal else "calendar 1"
        data = dict(
            title=str(d["title"]),
            start=start,
            end=end,
            allday=allday,
            place=str(d.get("place") or ""),
            calendar=cal or "",
        )
        p = Plan(
            [
                (
                    "Calendar",
                    f"make new event at end of events of {target} with properties {{"
                    + ", ".join(f"{k}:{v}" for k, v in props.items())
                    + "}",
                )
            ]
        )

        def after(answers):
            if gone is not None:
                self.once_more(i := gone, new_id(answers[0]), data)
            else:
                i = self.k.put("calendar", new_id(answers[0]), data)
            p.says = f"{i.ref} added: {brief(data)}"
            p.back = [("Calendar", f"delete {self._event(i)}")]
            p.gone = lambda _: self.k.drop(i.ref)

        p.after = after
        return p

    def _change_event(self, d) -> Plan:
        i = self.thing(d["id"], "calendar")
        old = dict(i.data)
        e = self._event(i)
        if d.get("gone") is True:
            props = {"summary": quoted(old["title"])}
            if isinstance(old["start"], dt.datetime):
                props |= {"start date": self.at(old["start"]), "end date": self.at(old["end"])}
            if old.get("place"):
                props["location"] = quoted(old["place"])
            back = [
                (
                    "Calendar",
                    f"make new event at end of events of calendar {quoted(old['calendar'])} with properties {{"
                    + ", ".join(f"{k}:{v}" for k, v in props.items())
                    + "}",
                )
            ]
            p = Plan(
                [("Calendar", f"delete {e}")],
                f"{i.ref} taken out of the calendar: {brief(old)}",
                back,
                lambda _: self.k.drop(i.ref),
            )
            p.gone = lambda answers: self.once_more(i, new_id(answers[0]), old)
            return p
        new = dict(old)
        steps, back = [], []

        def put(prop, value, was):
            steps.append(("Calendar", f"set {prop} of {e} to {value}"))
            back.insert(0, ("Calendar", f"set {prop} of {e} to {was}"))

        if d.get("title") and d["title"] != old["title"]:
            new["title"] = str(d["title"])
            put("summary", quoted(new["title"]), quoted(old["title"]))
        if "place" in d and str(d["place"] or "") != old.get("place"):
            new["place"] = str(d["place"] or "")
            put("location", quoted(new["place"]), quoted(old.get("place") or ""))
        if d.get("notes"):
            steps.append(("Calendar", f"set description of {e} to {quoted(str(d['notes']))}"))
        if d.get("start") or d.get("end") or d.get("minutes"):
            s0, e0 = old["start"], old["end"]
            if not isinstance(s0, dt.datetime) or not isinstance(e0, dt.datetime):
                raise Wrong("its times could not be read, so it cannot be moved")
            s1 = when(d["start"]) if d.get("start") else s0
            e1 = (
                when(d["end"], "end")
                if d.get("end")
                else s1 + (dt.timedelta(minutes=int(d["minutes"])) if d.get("minutes") else e0 - s0)
            )
            if e1 <= s1:
                e1 = s1 + (e0 - s0)
            new |= dict(start=s1, end=e1)
            a, b = ("start date", self.at(s1), self.at(s0)), ("end date", self.at(e1), self.at(e0))
            # An event never ends before it begins, not even for a moment.
            for prop, value, was in (b, a) if s1 >= e0 else (a, b):
                if value != was:
                    put(prop, value, was)
        if not steps:
            return Plan([], f"{i.ref} is that already: {brief(old)}")

        def after(_):
            i.data = new

        def restore(_):
            i.data = old

        p = Plan(steps, f"{i.ref} is now {brief(new)} (was {brief(old)})", back, after)
        p.gone = restore
        return p

    # ------------------------------------------------------------- reminders
    async def reminder(self, d) -> Plan:
        gone = self.k.dropped(d["id"]) if isinstance(d.get("id"), str) and d.get("gone") is not True else None
        if gone is not None and gone.kind == "reminders":
            was = gone.data
            due = was.get("due")
            d = (
                dict(text=was["text"], notes=was.get("notes") or "")
                | (dict(due=f"{due:%Y-%m-%d %H:%M}") if isinstance(due, dt.datetime) else {})
                | {k: v for k, v in d.items() if k != "id"}
            )
        else:
            gone = None
        due = when(d["due"], "due") if d.get("due") else None
        if "id" not in d:
            if not d.get("text"):
                raise Wrong("a new reminder needs text")
            props = {"name": quoted(str(d["text"]))}
            if due:
                props["due date"] = self.at(due)
            if d.get("notes"):
                props["body"] = quoted(str(d["notes"]))
            where = f" at end of reminders of list {quoted(str(d['list']))}" if d.get("list") else ""
            data = dict(text=str(d["text"]), due=due, notes=str(d.get("notes") or ""), done=False)
            p = Plan(
                [
                    (
                        "Reminders",
                        f"make new reminder{where} with properties {{"
                        + ", ".join(f"{k}:{v}" for k, v in props.items())
                        + "}",
                    )
                ]
            )
            if where:
                p.otherwise[0] = ("Reminders", p.steps[0][1].replace(where, ""))

            def after(answers):
                if gone is not None:
                    self.once_more(i := gone, new_id(answers[0]), data)
                else:
                    i = self.k.put("reminders", new_id(answers[0]), data)
                p.says = f"{i.ref} added: {data['text']!r}" + (f" due {due:%a %d %b %H:%M}" if due else "")
                p.back = [("Reminders", f"delete (first reminder whose id is {quoted(i.id)})")]
                p.gone = lambda _: self.k.drop(i.ref)

            p.after = after
            return p
        steps, back, says = [], [], []
        items = self.things(d["id"], "reminders")
        olds = {i.ref: dict(i.data) for i in items}
        for i in items:
            r = f"(first reminder whose id is {quoted(i.id)})"
            if d.get("gone") is True:
                steps.append(("Reminders", f"delete {r}"))
                props = f"name:{quoted(i.data['text'])}" + (
                    f", due date:{self.at(i.data['due'])}" if isinstance(i.data.get("due"), dt.datetime) else ""
                )
                back.append(("Reminders", f"make new reminder with properties {{{props}}}"))
                says.append(f"{i.ref} deleted: {i.data['text']!r}")
                continue
            if "done" in d:
                steps.append(("Reminders", f"set completed of {r} to {'true' if d['done'] else 'false'}"))
                back.append(("Reminders", f"set completed of {r} to {'false' if d['done'] else 'true'}"))
                says.append(f"{i.ref} {i.data['text']!r} ticked off" if d["done"] else f"{i.ref} is open again")
            if d.get("text"):
                steps.append(("Reminders", f"set name of {r} to {quoted(str(d['text']))}"))
                back.append(("Reminders", f"set name of {r} to {quoted(i.data['text'])}"))
                says.append(f"{i.ref} is now {d['text']!r}")
            if "due" in d:
                steps.append(("Reminders", f"set due date of {r} to {self.at(due) if due else 'missing value'}"))
                was = i.data.get("due")
                back.append(
                    (
                        "Reminders",
                        f"set due date of {r} to {self.at(was) if isinstance(was, dt.datetime) else 'missing value'}",
                    )
                )
                says.append(f"{i.ref} is due {due:%a %d %b %H:%M}" if due else f"{i.ref} has no date now")
        if not steps:
            raise Wrong("nothing to change was given")

        def after(_):
            for i in items:
                if d.get("gone") is True:
                    self.k.drop(i.ref)
                i.data |= {
                    k: v
                    for k, v in dict(text=d.get("text"), due=due, done=d.get("done")).items()
                    if k in d and v is not None
                }

        def restore(_):
            for i in items:
                i.data = olds[i.ref]

        p = Plan(steps, "; ".join(says), back, after)
        p.gone = restore
        return p

    # ------------------------------------------------------------- notes
    async def note(self, d) -> Plan:
        if "id" not in d:
            title, text = str(d.get("title") or "").strip(), str(d.get("text") or d.get("add") or "")
            if not title and not text:
                raise Wrong("a new note needs title and text")
            title = title or text.split("\n")[0][:60]
            data = dict(title=title, text=text)
            p = Plan(
                [
                    (
                        "Notes",
                        f"make new note with properties {{name:{quoted(title)}, body:{quoted(text and '<div>' + body_html(text) + '</div>')}}}",
                    )
                ]
            )

            def after(answers):
                i = self.k.put("notes", new_id(answers[0]), data)
                p.says = f"{i.ref} written: note {title!r}"
                p.back = [("Notes", f"delete note id {quoted(i.id)}")]
                p.gone = lambda _: self.k.drop(i.ref)

            p.after = after
            return p
        i = self.thing(d["id"], "notes")
        n = f"note id {quoted(i.id)}"
        if d.get("gone") is True:
            return Plan(
                [("Notes", f"delete {n}")],
                f"{i.ref} deleted: note {i.data['title']!r}",
                [],
                lambda _: self.k.drop(i.ref),
            )
        if d.get("add"):
            more = quoted("<div>" + body_html(str(d["add"])) + "</div>")
            p = Plan(
                [("Notes", f"set body of {n} to (body of {n}) & {more}")],
                f"{i.ref} {i.data['title']!r} has more: {str(d['add'])[:80]!r}",
            )
            if i.data.get("text") is not None:
                i.data["text"] = f"{i.data['text']}\n{d['add']}"
            return p
        if "text" not in d and not d.get("title"):
            raise Wrong("nothing to change was given: add, text or title")
        title = str(d.get("title") or i.data["title"])
        if "text" not in d and i.data.get("text") is None:
            await self.k.note_text(i)
        text = (
            str(d["text"])
            if "text" in d
            else re.sub(rf"^{re.escape(i.data['title'])}\n?", "", i.data.get("text") or "")
        )
        if text.split("\n")[0].strip() == title:
            text = text.partition("\n")[2]
        new = "<div><b>" + html.escape(title, quote=False) + "</b></div><div>" + body_html(text) + "</div>"
        now = set(text.split("\n"))
        old = [x.strip() for x in str(i.data.get("text") or "").split("\n")]
        if i.data.get("text") is not None and title == i.data["title"]:
            if [x for x in old if x and x != title] == [x.strip() for x in text.split("\n") if x.strip()]:
                raise Wrong(
                    f"{i.ref} says exactly that already: write its text with the change they asked for, or tell them why nothing changes"
                )
        was = " / ".join(x for x in old if x and x not in now and x != i.data["title"])
        p = Plan(
            [("Notes", f"set body of {n} to {quoted(new)}")],
            f"{i.ref} rewritten: note {title!r}" + (f" (it said before: {was[:160]})" if was else ""),
        )
        p.after = lambda _: i.data.update(title=title, text=f"{title}\n{text}")
        return p

    # ------------------------------------------------------------- people
    async def reach(self, who, by: str) -> tuple[str, str]:
        """(address or number, name) for whoever is meant. Never a made-up one,
        nor somebody whose name is only a little like the one they said."""
        at, name = await self._reach(who, by)
        if name in self.k.guessed:
            raise Wrong(f"nobody called {self.k.heard[name]!r} is in Contacts, only {name}: ask if they mean {name}")
        return at, name

    async def _reach(self, who, by: str) -> tuple[str, str]:
        who = str(who).strip()
        if i := self.k.items.get(who):
            if i.kind == "mail":
                if by == "emails":
                    return i.data["address"], i.data["sender"]
                who = i.data["sender"]
            elif i.kind == "people":
                if not i.data[by]:
                    raise Wrong(f"{i.data['name']} has no {'mail address' if by == 'emails' else 'number'} in Contacts")
                return i.data[by][0], i.data["name"]
        m = re.search(r"<([^>]+)>", who)
        plain = m[1] if m else who
        if by == "emails" and _ADDRESS.match(plain):
            seen = {i.data["address"].lower() for i in self.k.items.values() if i.kind == "mail"} | {
                a.lower() for i in self.k.items.values() if i.kind == "people" for a in i.data["emails"]
            }
            if plain.lower() in seen or plain.lower() in self.said:
                return plain, plain
            who = re.split(r"[@._]", plain)[0]
        if by == "phones" and _PHONE.match(plain):
            for i in self.k.items.values():
                if i.kind == "people" and any(same_reach(plain, p) for p in i.data["phones"]):
                    return re.sub(r"[^\d+]", "", plain), i.data["name"]
            return re.sub(r"[^\d+]", "", plain), plain
        try:
            found = [p for p in await self.k.person(who) if p.data[by]]
        except LookupError as exc:
            raise Wrong(f"Contacts could not be read: {exc}") from None
        if by == "emails" and not found:
            mails = {
                i.data["address"]: i.data["sender"]
                for i in self.k.items.values()
                if i.kind == "mail" and who.casefold() in i.data["sender"].casefold()
            }
            if len(mails) == 1:
                return next(iter(mails.items()))
        if not found:
            raise Wrong(
                f"nobody called {who!r} with {'a mail address' if by == 'emails' else 'a number'} is in Contacts: ask the user for it"
            )
        if len({p.data[by][0] for p in found}) > 1:
            raise Which(who, found)
        return found[0].data[by][0], found[0].data["name"]

    said = ""  # everything the user said, in lower case: an address they spelled out is theirs

    # ------------------------------------------------------------- mail
    async def mail(self, d) -> Plan:
        if "id" in d:
            return await self._sort_mail(d)
        if d.get("fwd"):
            return await self._forward(d)
        if not str(d.get("text") or "").strip():
            raise Wrong("a mail needs text")
        re_ = self.thing(d["re"], "mail") if d.get("re") else None
        if not d.get("to") and re_ is None:
            raise Wrong("a mail needs to, or re with the mail it answers")
        to = d.get("to") or re_.ref
        people = [await self.reach(w, "emails") for w in (to if isinstance(to, list) else [to])]
        cc = (
            [await self.reach(w, "emails") for w in (d["cc"] if isinstance(d.get("cc"), list) else [d["cc"]])]
            if d.get("cc")
            else []
        )
        subject = str(d.get("subject") or "").strip()
        if not subject:
            subject = (
                re.sub(r"^(?:re:\s*)*", "Re: ", re_.data["subject"], flags=re.I)
                if re_
                else str(d["text"]).strip().split("\n")[0][:60]
            )
        s = quoted(subject)
        first = f"(first outgoing message whose subject is {s})"
        steps = [
            (
                "Mail",
                f"make new outgoing message with properties {{subject:{s}, content:{quoted(str(d['text']))}, visible:false}}",
            )
        ]
        for kind, who in (("to", people), ("cc", cc)):
            steps += [
                (
                    "Mail",
                    f"make new {kind} recipient at end of {kind} recipients of {first} with properties {{address:{quoted(a)}}}",
                )
                for a, _ in who
            ]
        steps.append(("Mail", f"send {first}"))
        return Plan(steps, f"mail sent to {', '.join(n for _, n in people)}: {subject!r}", made=first)

    async def _forward(self, d) -> Plan:
        if not d.get("to"):
            raise Wrong("whom does it go to?")
        i = self.thing(d["fwd"], "mail")
        people = [await self.reach(w, "emails") for w in (d["to"] if isinstance(d["to"], list) else [d["to"]])]
        box = i.data.get("box") or "inbox"
        which = f"message id is {quoted(i.data['post'])}" if i.data.get("post") else f"id is {i.id}"
        new = "(the forwarded one)"
        steps = [("Mail", f"forward (first message of {box} whose {which}) without opening window")]
        if text := str(d.get("text") or "").strip():
            steps.append(("Mail", f"set content of {new} to {quoted(text)} & return & return & (content of {new})"))
        steps += [
            ("Mail", f"make new to recipient at end of to recipients of {new} with properties {{address:{quoted(a)}}}")
            for a, _ in people
        ]
        steps.append(("Mail", f"send {new}"))
        return Plan(steps, f"{i.ref} {i.data['subject']!r} forwarded to {', '.join(n for _, n in people)}", made=new)

    async def _sort_mail(self, d) -> Plan:
        items = self.things(d["id"], "mail")
        which = " or ".join(f"id is {i.id}" for i in items)
        # A mail that was moved has a new id; its message id stays.
        moved = " or ".join(f"message id is {quoted(i.data['post'])}" if i.data.get("post") else f"id is {i.id}" for i in items)  # fmt: skip
        boxes = {i.data.get("box") or "inbox" for i in items}  # where they are: in the inbox, or put away before
        if len(boxes) > 1:
            raise Wrong("some of these are in the inbox and some are not: one order for each")
        where = boxes.pop()
        what = f"(every message of {where} whose {which if where == 'inbox' else moved})"
        steps, back, says = [], [], []
        n = f"{len(items)} mails" if len(items) > 1 else f"the mail from {items[0].data['sender']}"
        for key, prop in (("read", "read status"), ("flag", "flagged status")):
            if key in d:
                steps.append(("Mail", f"set {prop} of {what} to {'true' if d[key] else 'false'}"))
                back.append(("Mail", f"set {prop} of {what} to {'false' if d[key] else 'true'}"))
                says.append(f"{n} marked {'' if d[key] else 'not '}{'read' if key == 'read' else 'flagged'}")
        if d.get("move"):
            to = str(d["move"]).strip()
            box = None
            if to.lower() == "trash":
                box = "trash mailbox"
                if box == where:
                    raise Wrong(f"{n} already in the trash")
                steps.append(("Mail", f"delete {what}"))
            else:
                box = "inbox" if to.lower() == "inbox" else await self._mailbox(to)
                if box == where:
                    raise Wrong(f"{n} already in {to}")
                steps.append(("Mail", f"move {what} to {box}"))
            back = [("Mail", f"move (every message of {box} whose {moved}) to {where}"), *back]
            says.append(f"{n} moved to {to}")
        if not steps:
            raise Wrong("nothing to do was given: move, read or flag")

        def after(_):
            for i in items:
                if d.get("move"):
                    self.k.drop(i.ref)
                    i.data["box"] = box
                    if box == "inbox":
                        self.k.read_at.pop("mail", None)
                if "read" in d:
                    i.data["read"] = bool(d["read"])

        p = Plan(steps, "; ".join(says), back, after)
        p.gone = lambda _: self.k.read_at.pop("mail", None)
        return p

    async def _mailbox(self, name: str) -> str:
        """`mailbox "Archive" of account "iCloud"`: what this Mac calls it."""
        try:
            got = await self.k._get("Mail", "get {name of every account, name of every mailbox of every account}")
        except LookupError as exc:
            raise Wrong(f"Mail could not be read: {exc}") from None
        accounts, boxes = (got[0], got[1]) if isinstance(got, list) and len(got) == 2 else ([], [])
        accounts = accounts if isinstance(accounts, list) else [accounts]
        want = [name.lower()] + (
            ["archive", "all mail", "[gmail]/all mail", "archiv", "archives"] if name.lower() == "archive" else []
        )
        for w in want:
            for account, names in zip(accounts, boxes):
                for b in names if isinstance(names, list) else [names]:
                    if str(b).lower() == w:
                        return f"mailbox {quoted(b)} of account {quoted(account)}"
        raise Wrong(f"Mail has no mailbox called {name}")

    # ------------------------------------------------------------- messages
    async def text(self, d) -> Plan:
        if not d.get("to") or not str(d.get("text") or "").strip():
            raise Wrong("text needs to and text")
        steps, names, other = [], [], {}
        for w in d["to"] if isinstance(d["to"], list) else [d["to"]]:
            number, name = await self.reach(w, "phones")
            line = f"send {quoted(str(d['text']))} to participant {quoted(number)} of (first account whose service type is "
            other[len(steps)] = ("Messages", line + "SMS)")
            steps.append(("Messages", line + "iMessage)"))
            names.append(name)
        return Plan(steps, f"message sent to {', '.join(names)}: {str(d['text'])[:120]!r}", [], None, other)

    # ------------------------------------------------------------- files
    def _within(self, inside: str) -> str:
        """A folder as Finder names it: one of theirs that was seen, else in the home folder."""
        if inside.lower() == "desktop":
            return "desktop"
        known = self.k.items.get(inside) or next(
            (i for i in self.k.items.values() if i.kind == "files" and i.data["name"].casefold() == inside.casefold()),
            None,
        )
        if inside.lower() not in HOME and known is not None and known.kind == "files":
            return f"folder {quoted(known.data['name'])} of {known.data['place']}"
        place = "home"
        for n in inside.split("/"):
            place = f"folder {quoted(n.capitalize() if n.lower() in HOME else n)} of {place}"
        return place

    async def folder(self, d) -> Plan:
        name = str(d.get("name") or "").strip()
        inside = str(d.get("in") or "").strip()
        if not inside and "/" in name:
            inside, _, name = name.strip("/").rpartition("/")
        inside = inside or "desktop"
        if not name or re.search(r"[:/]", name):
            raise Wrong("a folder needs a name without : and /")
        place = self._within(inside)
        i = self.k.item(
            "files",
            f"item {quoted(name)} of {place}",
            dict(name=name, place=place, where=inside, kind="Folder", moved=place != "desktop"),
        )
        return Plan(
            [("Finder", f"make new folder at {place} with properties {{name:{quoted(name)}}}")],
            f"{i.ref} folder {name!r} made in {inside}",
            [("Finder", f"delete folder {quoted(name)} of {place}")],
            lambda _: self.k.put("files", i.id, i.data) if place == "desktop" else None,
        )

    async def file(self, d) -> Plan:
        if isinstance(d.get("names"), dict) and d["names"]:
            mine = {self.thing(r, "files").ref: str(n) for r, n in d["names"].items()}
            bare = lambda n: re.sub(r"\.\w{1,5}$", "", n).casefold()  # noqa: E731
            kept = [bare(i.data["name"]) for i in self.k.have("files") if i.ref not in mine]
            new = [bare(n) for n in mine.values()]
            if twice := sorted({n for n in new if (kept + new).count(n) > 1}):
                raise Wrong(
                    f"two files would be called {', '.join(twice)}: every file gets a name of its own. Write all the names again"
                )
            plans = [self._rename(self.thing(r, "files"), n) for r, n in mine.items()]

            def after(a):
                for p in plans:
                    p.after(a)

            out = Plan(
                [s for p in plans for s in p.steps],
                f"{len(plans)} files renamed",
                [s for p in reversed(plans) for s in p.back],
                after,
            )
            out.gone = lambda _: self.k.read_at.pop("files", None)
            return out
        items = self.things(d.get("id"), "files")
        what = items[0].id if len(items) == 1 else "{" + ", ".join(i.id for i in items) + "}"
        if d.get("gone") is True:
            return Plan(
                [("Finder", f"delete {what}")],
                f"{len(items)} in the bin: {', '.join(i.data['name'] for i in items[:4])}",
                [],
                lambda _: [self.k.drop(i.ref) for i in items],
            )
        if d.get("name"):
            if len(items) > 1:
                raise Wrong('several files get their names with "names":{"f1":"...","f2":"..."}')
            return self._rename(items[0], str(d["name"]))
        if not d.get("to"):
            raise Wrong("nothing to do was given: to, name, names or gone")
        to = str(d["to"]).strip()
        f = self.k.items.get(to)
        inside = ""
        if f is None and "/" in to:  # "Documents/Taxes"
            inside, _, to = to.strip("/").rpartition("/")
            if inside.lower() == "desktop":
                inside = ""
        name = f.data["name"] if f and f.kind == "files" else to
        steps = []
        # On the desktop, or one that was made or seen elsewhere, the latest first.
        seen = [*self.k.have("files"), *(i for i in reversed([*self.k.items.values()]) if i.kind == "files")]
        at = ""
        if inside:
            at = self._within(inside)
            if all(i.data["place"] != at for i in seen):
                await self.k.look_in(inside)
                seen = [i for i in self.k.items.values() if i.kind == "files"]
            seen = [i for i in seen if i.data["place"] == at]
        there = f or next((i for i in seen if i.data["name"].casefold() == name.casefold()), None)
        if there is not None:
            name = there.data["name"]
        elif inside:
            steps.append(("Finder", f"make new folder at {at} with properties {{name:{quoted(name)}}}"))
        elif name.lower() == "desktop":
            target = "desktop"
        elif name.lower() in HOME:
            target = f"folder {quoted(name.capitalize())} of home"
        else:
            steps.append(("Finder", f"make new folder at desktop with properties {{name:{quoted(name)}}}"))
        if there is not None or steps:
            target = f"folder {quoted(name)} of {there.data['place'] if there else at or 'desktop'}"
        made = dict(name=name, place=at, where=inside, kind="Folder", moved=True) if steps and at else None

        def new_folder():
            if made:  # what is on the desktop is read again by itself
                self.k.item("files", f"item {quoted(name)} of {at}", made)

        items = [i for i in items if i.data["place"] != target]
        if not items:
            raise Wrong(f"already in {name}")
        what = items[0].id if len(items) == 1 else "{" + ", ".join(i.id for i in items) + "}"
        if d.get("copy") is True:
            return Plan(
                [*steps, ("Finder", f"duplicate {what} to {target}")],
                f"{len(items)} copied to {name}: {', '.join(i.data['name'] for i in items[:4])}",
                [("Finder", f"delete item {quoted(i.data['name'])} of {target}") for i in items],
                lambda _: [new_folder(), self.k.read_at.pop("files", None)],
            )
        steps.append(("Finder", f"move {what} to {target}"))
        was = [(i, i.id, i.data) for i in items]
        back = [
            (
                "Finder",
                f"move item {quoted(i.data['name'])} of {target} to {'desktop' if i.data['place'] == 'desktop' else i.data['place']}",
            )
            for i in items
        ]

        def after(_):
            new_folder()
            for i in items:
                self.k.drop(i.ref)
                i.id = f"item {quoted(i.data['name'])} of {target}"
                i.data = {**i.data, "place": target, "where": name, "moved": target != "desktop"}
            self.k.read_at.pop("files", None)

        def gone(_):
            for i, ident, data in was:
                i.id, i.data = ident, data
            self.k.read_at.pop("files", None)

        p = Plan(steps, f"{len(items)} moved to {name}", back, after)
        p.gone = gone
        return p

    def _rename(self, i: Item, name: str) -> Plan:
        old = i.data["name"]
        ending = re.search(r"\.\w{1,5}$", old)
        if ending and "older" not in str(i.data["kind"]) and not re.search(r"\.\w{1,5}$", name):
            name += ending[0]
        if re.search(r"[:/]", name):
            raise Wrong("a name has no : or /")
        place = i.data["place"]
        was, now = i.id, f"item {quoted(name)} of {place}"

        def inside(a: str, b: str) -> None:
            """What is in a folder is in it under its new name."""
            for x in self.k.items.values():
                if x.kind == "files" and x.data["place"] == f"folder {quoted(a)} of {place}":
                    to = f"folder {quoted(b)} of {place}"
                    x.id = f"item {quoted(x.data['name'])} of {to}"
                    x.data = {**x.data, "place": to, "where": b}

        def after(_):
            i.id, i.data = now, {**i.data, "name": name}
            inside(old, name)

        def restore(_):
            i.id, i.data = was, {**i.data, "name": old}
            inside(name, old)

        p = Plan(
            [("Finder", f"set name of {was} to {quoted(name)}")],
            f"{i.ref} {old!r} is now called {name!r}",
            [("Finder", f"set name of {now} to {quoted(old)}")],
            after,
        )
        p.gone = restore
        return p

    # ------------------------------------------------------------- music
    async def music(self, d) -> Plan:
        m = self.k.music or {}
        app = (
            {"spotify": "Spotify", "music": "Music", "apple music": "Music"}.get(str(d.get("app") or "").lower())
            or m.get("app")
            or "Spotify"
        )
        if d.get("play"):
            words = " ".join(str(d["play"]).split())
            if app == "Spotify":
                return Plan([f'play {json.dumps(words, ensure_ascii=False)} in "Spotify"'], "")
            return Plan(
                [("Music", f"play (first track of library playlist 1 whose name contains {quoted(words)})")],
                f"{app} plays {words}",
            )
        steps, back, says = [], [], []
        if "volume" in d:
            try:
                v = max(0, min(100, int(float(d["volume"]))))
            except (TypeError, ValueError):
                raise Wrong("volume is a number from 0 to 100") from None
            steps.append((app, f"set sound volume to {v}"))
            if "volume" in m:
                back.append((app, f"set sound volume to {m['volume']}"))
            says.append(f"volume {v}" + (f" (it was {m['volume']})" if m.get("app") == app else ""))
        if d.get("do"):
            verb = {
                "next": "next track",
                "skip": "next track",
                "previous": "previous track",
                "pause": "pause",
                "stop": "pause",
                "play": "play",
                "resume": "play",
            }.get(str(d["do"]).lower())
            if verb is None:
                raise Wrong("do is next, previous, pause or play")
            steps.append((app, verb))
            opposite = {
                "next track": "previous track",
                "previous track": "next track",
                "pause": "play",
                "play": "pause",
            }[verb]
            back.append((app, opposite))
            says.append(
                {"next track": "next song", "previous track": "the song before", "pause": "paused", "play": "playing"}[
                    verb
                ]
            )
        if not steps:
            raise Wrong("nothing to do was given: do, volume or play")

        def after(_):
            self.k.read_at.pop("music", None)

        p = Plan(steps, f"{app}: {', '.join(says)}", back, after)
        p.gone = after
        return p

    # ------------------------------------------------------------- contacts
    async def person(self, d) -> Plan:
        given = [(k, str(d[f]).strip()) for k, f in (("phone", "phone"), ("email", "email")) if d.get(f)]
        make = lambda k, v, who: (  # noqa: E731
            "Contacts",
            f'make new {k} at end of {k}s of {who} with properties {{label:"{"mobile" if k == "phone" else "home"}", value:{quoted(v)}}}',
        )
        save = ("Contacts", "save")
        name = " ".join(str(d.get("name") or "").split())
        if "id" not in d:
            if not name:
                raise Wrong("a new contact needs a name")
            if old := [i for i in await self.k.person(name) if i.data["name"].casefold() == name.casefold()]:
                raise Wrong(f'{old[0].ref} is {old[0].data["name"]} already: change that one, with "id"')
            first, _, last = name.partition(" ")
            who = f"(first person whose name is {quoted(name)})"
            props = f"first name:{quoted(first)}" + (f", last name:{quoted(last)}" if last else "")
            p = Plan(
                [
                    ("Contacts", f"make new person with properties {{{props}}}"),
                    *(make(k, v, who) for k, v in given),
                    save,
                ],
                made=who,
                kind="person",
            )

            def after(answers):
                data = {"name": name} | {f"{k}s": [v for g, v in given if g == k] for k in ("phone", "email")}
                i = self.k.put("people", new_id(answers[0]), data)
                self.k.names = [*(self.k.names or []), name]
                p.says = f"{i.ref} is new in Contacts: {name}" + "".join(f", {v}" for _, v in given)
                p.back = [("Contacts", f"delete (first person whose id is {quoted(i.id)})"), save]

                def gone(_):
                    self.k.drop(i.ref)
                    self.k.names = [n for n in self.k.names if n != name]

                p.gone = gone

            p.after = after
            return p
        i = self.thing(d["id"], "people")
        who, was = f"(first person whose id is {quoted(i.id)})", dict(i.data)
        steps, back, says, now = [], [], [], dict(i.data)
        if name and name != was["name"]:
            for part, new, old in zip(("first name", "last name"), _halves(name), _halves(was["name"])):
                if new != old:
                    steps.append(("Contacts", f"set {part} of {who} to {quoted(new)}"))
                    back.append(("Contacts", f"set {part} of {who} to {quoted(old)}"))
            now["name"] = name
            says.append(f"now called {name}")
        for k, v in given:
            have = was[f"{k}s"]
            if have and d.get("also") is not True:
                steps.append(("Contacts", f"set value of first {k} of {who} to {quoted(v)}"))
                back.append(("Contacts", f"set value of first {k} of {who} to {quoted(have[0])}"))
                now[f"{k}s"] = [v, *have[1:]]
                says.append(f"{k} {v} (it was {have[0]})")
            else:
                steps.append(make(k, v, who))
                back.append(("Contacts", f"delete (last {k} of {who})"))
                now[f"{k}s"] = [*have, v]
                says.append(f"{k} {v} added")
        if not steps:
            raise Wrong("nothing to change was given: name, phone or email")
        p = Plan([*steps, save], f"{i.ref} {was['name']}: {', '.join(says)}", [*back, save])

        def known(data):
            i.data = data
            self.k.names = [data["name"] if n in (was["name"], name) else n for n in self.k.names or []]

        p.after, p.gone = lambda _: known(now), lambda _: known(was)
        return p

    # ------------------------------------------------------------- the computer itself (desktop/main/mac.js)
    async def mac(self, d) -> Plan:
        if not self.k.mac:
            raise Wrong("only the desktop app can do that: write screen")
        if d.get("do"):
            what = str(d["do"]).strip().lower()
            if what == "empty bin":
                return Plan([("Finder", "empty trash")], "the bin was emptied")
            if what not in ("lock", "screenshot"):
                raise Wrong("do is lock, screenshot or empty bin")
            p = Plan([("Mac", what)])
            p.after = lambda a: setattr(
                p,
                "says",
                {"lock": "the screen is off, and locked if the Mac asks for its password then"}.get(what)
                or f"screenshot saved: {a[0]}",
            )
            return p
        if d.get("quit"):
            names = [str(n) for n in (d["quit"] if isinstance(d["quit"], list) else [d["quit"]])]
            return Plan([("Mac", f"quit {n}") for n in names], f"closed: {', '.join(names)}")
        if "volume" in d:
            if (self.k.music or {}).get("state") == "playing" and not _ITSELF.search(self.said):
                return await self.music({"volume": d["volume"]})
            try:
                what, v = "volume", str(max(0, min(100, int(float(d["volume"])))))
            except (TypeError, ValueError):
                raise Wrong("volume is a number from 0 to 100") from None
        else:
            what = "mute" if "mute" in d else "dark"
            v = "on" if d[what] is True else "off"
        name = {"volume": "the Mac's volume", "mute": "the Mac's sound off", "dark": "dark mode"}[what]
        p = Plan([("Mac", f"{what} {v}")])

        def after(answers):
            p.says = f"{name}: {v}" + (f" (it was {answers[0]})" if answers[0] else "")
            p.back = [("Mac", f"{what} {answers[0]}")] if answers[0] else []

        p.after = after
        return p


_ITSELF = re.compile(r"\b(?:mac|macbook|computer|laptop|system|machine)(?:['’]s)?\b", re.I)
HOME = ("documents", "downloads", "pictures", "movies", "music")


def _halves(name: str) -> tuple[str, str]:
    first, _, last = name.partition(" ")
    return first, last


def path_of(i: Item) -> str:
    """Where a file is, from the home folder on."""
    names = re.findall(r'folder "((?:[^"\\]|\\.)*)"', i.data["place"])[::-1]
    names = [re.sub(r"\\(.)", r"\1", n) for n in names]
    top = [] if i.data["place"].endswith("of home") else ["Desktop"]
    return "/".join([*top, *names, i.data["name"]])


def new_id(answer: str) -> str:
    m = _NEW_ID.search(answer or "")
    return re.sub(r"\\(.)", r"\1", m[1]) if m and m[1] is not None else m[2] if m else ""


def brief(d: dict) -> str:
    s, e = d["start"], d["end"]
    t = f"{s:%a %d %b %H:%M}-{e:%H:%M}" if isinstance(s, dt.datetime) and isinstance(e, dt.datetime) else stamp(s)
    if d.get("allday") and isinstance(s, dt.datetime):
        t = f"{s:%a %d %b} all day"
    return f"{d['title']!r} {t}" + (f" at {d['place']}" if d.get("place") else "")
