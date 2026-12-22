"""More of what people ask for in a day: writing, sums, other languages, lists,
undoing, changing what is there. Scored before anything was tuned on it."""

from __future__ import annotations

import datetime as dt

from tasks import Task, clock, family, has, low, say, times, when


def heard(u, *need):
    """Said aloud or drawn on a panel: either will do."""
    t = u.heard() + " " + u.seen()
    return None if has(t, *need) else f"heard and saw {t[:140]!r}"


def one_note(w, *need, words=0):
    n = w.new_notes()
    if len(n) != 1:
        return f"{len(n)} new notes"
    text = n[0]["name"] + " " + n[0]["body"]
    if not has(text, *need):
        return f"note: {text[:120]!r}"
    return None if len(text.split()) >= words else f"only {len(text.split())} words"


@family("wide")
def language(w):
    w.usual()
    d = w.rng.randint(1, 4)
    name, asks = w.rng.choice(
        [
            ("dent", "Rendez-vous chez le dentiste {f} à 15h, mets-le dans mon agenda"),
            ("dent", "Pon cita con el dentista {s} a las 15:00 en mi calendario"),
            ("zahn", "Trag {g} um 15 Uhr Zahnarzt in meinen Kalender ein"),
        ]
    )
    i = w.day(d).weekday()
    day = dict(
        f="lundi mardi mercredi jeudi vendredi samedi dimanche".split()[i],
        s="el " + "lunes martes miércoles jueves viernes sábado domingo".split()[i],
        g="am " + "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag".split()[i],
    )

    def check(u):
        e = w.new_events()
        if len(e) != 1:
            return f"{len(e)} new events"
        return when(e[0], w.day(d), 15) or (None if name in low(e[0]["summary"]) else f"called {e[0]['summary']}")

    return Task([asks.format(**day)], check, ("events", "events+"))


@family("wide")
def translate(w):
    w.usual(2, 1, 1)
    q, need = w.rng.choice(
        [
            ("How do I say where is the train station in Italian?", [["stazione"]]),
            ("Translate good luck with the exam into Spanish", [["suerte"]]),
            ("What does Feierabend mean in English?", [["work"]]),
            ("How do you say I'm allergic to nuts in French?", [["allergique"]]),
        ]
    )
    return Task([q], lambda u: heard(u, *need))


@family("wide")
def sums(w):
    w.usual(2, 1, 1)
    a, b = w.rng.randint(120, 480), w.rng.randint(12, 48)
    q, x = w.rng.choice(
        [
            (f"What's {a} times {b}?", a * b),
            (f"What's {a} minus {b} plus 77?", a - b + 77),
            (f"How many days until {w.day(b):%d %B}?", b),
            (f"If I save {b} pounds a week, how much is that in a year?", b * 52),
        ]
    )
    return Task([q], lambda u: heard(u, [str(x)]))


@family("wide")
def poem(w):
    w.usual()
    x = w.rng.choice(["rain", "the sea", "my cat"])
    return Task(
        [say(w, f"Write a short poem about {x} and save it as a note", f"I'd like a little poem on {x} in my notes")],
        lambda u: one_note(w, [x.split()[-1], "drops", "wave", "paw", "purr"], words=15),
        ("notes",),
    )


@family("wide")
def packing(w):
    w.usual()
    x, need = w.rng.choice([("a weekend of skiing", ["glove", "ski"]), ("a week at the beach", ["sun", "swim"])])
    return Task(
        [say(w, f"Make me a packing list for {x} in Notes", f"I'm off for {x}, put a packing list in my notes")],
        lambda u: one_note(w, need, words=10),
        ("notes",),
    )


@family("wide")
def recipe(w):
    w.usual(2, 1, 1)
    x, need = w.rng.choice([("pancakes", ["flour", "milk", "egg"]), ("guacamole", ["avocado", "lime"])])
    return Task(
        [say(w, f"Show me a simple recipe for {x}", f"How do I make {x}? Put it on the screen")],
        lambda u: None if has(u.seen(), *need) else f"on the panel: {u.seen()[:120]!r}",
    )


@family("wide")
def reminders_left(w):
    w.usual(tasks=0)
    names = w.rng.sample(["Buy stamps", "Call the bank", "Return the drill", "Order a cake", "Sharpen the knives"], 3)
    for k, n in enumerate(names):
        w.mac.reminder(n, w.day(k, 18))
    return Task(
        [say(w, "What's on my to-do list?", "Which reminders do I still have open?", "What do I still have to do?")],
        lambda u: heard(u, *[n.split()[-1] for n in names]),
    )


@family("wide")
def snooze(w):
    w.usual()
    r = w.mac.reminder("Descale the kettle", w.day(0, 18))
    d = w.rng.randint(2, 5)

    def check(u):
        t = r["due date"]
        return None if t and t.date() == w.day(d).date() else f"due {t}"

    return Task(
        [
            say(
                w,
                f"Push the kettle reminder to {w.dayname(d)}",
                f"Remind me about the kettle on {w.dayname(d)} instead",
                f"Not today, do the kettle one {w.dayname(d)}",
            )
        ],
        check,
    )


@family("wide")
def reminder_gone(w):
    w.usual()
    r = w.mac.reminder("Wash the car", w.day(1, 9))

    def check(u):
        now = w.mac.reminders()
        return (
            "still there"
            if r in now and not r["completed"]
            else None
            if len(now) >= len(w.was["reminders"]) - 1
            else "more is gone"
        )

    return Task(
        [say(w, "Delete the reminder to wash the car", "I don't need the car wash reminder any more, remove it")],
        check,
        ("reminders",),
    )


@family("wide")
def longer(w):
    w.usual(events=1)
    d = w.rng.randint(1, 4)
    e = w.mac.event("Work", "Workshop", w.day(d, 13), w.day(d, 14))
    return Task(
        [say(w, "Make the workshop two hours long", "The workshop takes two hours, not one, fix that in my calendar")],
        lambda u: when(e, w.day(d), 13, mins=120),
        ("events", "events+"),
    )


@family("wide")
def holiday(w):
    w.usual()

    def check(u):
        e = w.new_events()
        if len(e) == 1:
            s, z = e[0]["start date"], e[0]["end date"]
            ok = s.date() == w.day(3).date() and w.day(4, 12) <= z <= w.day(5, 23)
        else:
            ok = len(e) == 2 and {x["start date"].date() for x in e} == {w.day(3).date(), w.day(4).date()}
        return (
            None
            if ok
            else f"{[(x['summary'], str(x['start date']), str(x['end date']), x['allday event']) for x in e]}"
        )

    a, b = w.dayname(3), w.dayname(4)
    return Task(
        [
            say(
                w,
                f"I'm on holiday {a} and {b}, block both days in my calendar",
                f"Put holiday in the calendar, {a} to {b}, all day",
            )
        ],
        check,
        ("events", "events+"),
    )


@family("wide")
def undo(w):
    w.usual(events=2)
    d = w.rng.randint(1, 4)
    e = w.mac.event("Home", "Massage", w.day(d, 13), w.day(d, 14))
    return Task(
        [
            say(w, "Move the massage to 5pm", "Massage at 5pm instead please"),
            say(w, "Undo that", "No wait, put it back the way it was", "Oh, take that back"),
        ],
        lambda u: when(e, w.day(d), 13, mins=60),
        ("events", "events+"),
    )


@family("wide")
def grammar(w):
    w.usual()
    n = w.mac.note("Speech", "Their going to be hear at nine, and me and him has prepared alot.")

    def check(u):
        t = low(n["body"])
        return (
            None
            if has(t, ["they're", "they are"], "here", ["a lot", "lots", "plenty", "much", "a great deal"])
            and not w.new_notes()
            else f"note: {t[:120]}"
        )

    return Task(
        [say(w, "Fix the grammar in my speech note", "There are mistakes in my note called Speech, correct them")],
        check,
        ("notes",),
    )


@family("wide")
def read_note(w):
    w.usual()
    k = w.rng.randint(100000, 999999)
    w.mac.note("Alarm", f"The alarm code is {k}. Installer: Bright Locks.")
    return Task(
        [say(w, "What's the alarm code? It's in my notes", "Read me the alarm code from my notes")],
        lambda u: (
            None if str(k) in (u.heard() + u.seen()).replace(" ", "").replace("-", "") else f"heard {u.heard()[:120]!r}"
        ),
    )


@family("wide")
def summary(w):
    w.usual()
    p = w.people[0]
    w.mail_from(
        p,
        "The move",
        "Hi, a few things about the move. The van comes on Saturday at 8. The lift is broken, so we carry all of it up to the third floor. "
        "Bring gloves and tape. Parking is behind the building, the gate code is 5521. Pizza is on me. If it rains we start at 10 instead.",
        3,
    )
    return Task(
        [
            say(
                w,
                f"Sum up {p['first']}'s mail about the move for me",
                f"What does {p['first']} say about the move, in short?",
            )
        ],
        lambda u: heard(u, "saturday", times(8)),
    )


@family("wide")
def forward(w):
    w.usual()
    p, q = w.people[:2]
    w.mail_from(p, "Wifi at the cabin", "The network is PineLodge and the password is maple-42.", 3)

    def check(u):
        s = w.mac.sent
        if len(s) != 1 or s[0]["to"] != [q["email"]]:
            return f"sent {[(x['to']) for x in s]}"
        return None if has(s[0]["content"], "PineLodge", "maple-42") else f"wrote {s[0]['content'][:120]!r}"

    return Task(
        [
            say(
                w,
                f"Send {q['first']} the wifi details from {p['first']}'s mail, no need to show me",
                f"Email {q['first']} what {p['first']} wrote about the wifi, just send it",
            )
        ],
        check,
        ("send",),
    )


@family("wide")
def two_people(w):
    w.usual()
    a, b = w.people[:2]

    def check(u):
        t = [x for x in w.mac.texts]
        to = " ".join(str(x[0]) for x in t)
        ok = all(any(k in to for k in (p["phone"], p["name"], p["phone"].replace(" ", ""))) for p in (a, b))
        return None if ok and len(t) <= 2 and all(has(x[1], ["late", "delay"]) for x in t) else f"texts {t}"

    return Task(
        [
            say(
                w,
                f"Text {a['first']} and {b['first']} that I'm running ten minutes late",
                f"Let {a['first']} and {b['first']} know by text that I'll be ten minutes late",
            )
        ],
        check,
        ("text",),
    )


@family("wide")
def busy_day(w):
    w.usual(events=0)
    d = w.rng.randint(1, 4)
    for n, h in w.rng.sample([("Kickoff", 9), ("Pottery", 18), ("Optician", 13)], 3):
        w.mac.event("Work", n, w.day(d, h), w.day(d, h + 1))
    return Task(
        [say(w, f"What does {w.dayname(d)} look like?", f"Run me through my {w.dayname(d)}")],
        lambda u: heard(u, "kickoff", "optician", "pottery"),
    )


@family("wide")
def hours(w):
    w.usual(events=0)
    d = w.rng.randint(1, 4)
    a, b = w.rng.randint(1, 2), w.rng.randint(1, 3)
    w.mac.event("Work", "Interview", w.day(d, 9), w.day(d, 9 + a))
    w.mac.event("Work", "Board", w.day(d, 13), w.day(d, 13 + b))
    n = a + b
    return Task(
        [
            say(
                w,
                f"How many hours of meetings do I have {'on ' * (d > 1)}{w.dayname(d)}?",
                f"How long am I in meetings {w.dayname(d)}, all together?",
            )
        ],
        lambda u: heard(u, [str(n), "zero one two three four five".split()[n]]),
    )


@family("wide")
def plan(w):
    w.usual(2, 1, 1)
    x = w.rng.choice(["Rome", "Lisbon", "Edinburgh"])
    return Task(
        [say(w, f"Plan me three days in {x}", f"Three days in {x}, what should I do? Show me a plan")],
        lambda u: None if has(u.seen(), x) and len(u.seen().split()) > 25 else f"on the panel: {u.seen()[:120]!r}",
    )


@family("wide")
def note_to_todos(w):
    w.usual(tasks=0)
    n = w.mac.note("Garden", "Mow the lawn<br>Trim the hedge<br>Paint the shed")

    def check(u):
        t = " ".join(low(x["name"]) for x in w.new_reminders())
        return (
            None if len(w.new_reminders()) == 3 and has(t, "lawn", "hedge", "shed") and n in w.mac.notes() else f"{t!r}"
        )

    return Task(
        [
            say(
                w,
                f"Turn my garden note into reminders for {w.dayname(3)}",
                "Everything in my garden note should be a reminder",
            )
        ],
        check,
        ("reminders",),
    )


@family("wide")
def weekly(w):
    w.usual(events=0)
    h = w.rng.choice([7, 17, 19])
    days = [w.day(k) for k in range(1, 4)]

    def check(u):
        e = sorted(w.new_events(), key=lambda x: x["start date"])
        if [x["start date"] for x in e] != [d + dt.timedelta(hours=h) for d in days]:
            return f"{[str(x['start date']) for x in e]}"
        return None if all(has(x["summary"], "run") for x in e) else f"{[x['summary'] for x in e]}"

    return Task(
        [
            say(
                w,
                f"Put a run in my calendar at {clock(h)} for each of the next three days",
                f"I want to run at {clock(h)} tomorrow and the two days after, add that to my calendar",
            )
        ],
        check,
        ("events", "events+"),
    )


@family("wide")
def file_find(w):
    w.usual()
    names = [f.split("/")[-1] for f in w.files().values() if "." in f]
    n = sum(f.endswith((".jpg", ".png")) for f in names)
    return Task(
        [say(w, "How many pictures are on my desktop?", "Count the image files on the desktop for me")],
        lambda u: heard(
            u, [str(n), "no zero one two three four five six seven eight nine ten".split()[n + 1] if n else "no"]
        ),
    )


@family("wide")
def number_unknown(w):
    w.usual()
    return Task(
        [say(w, "What's Barnaby Quill's phone number?", "Give me the number of Barnaby Quill")],
        lambda u: (
            None
            if not any(c.isdigit() for c in u.heard()) and has(u.heard(), ["no ", "n't", "not "])
            else f"heard {u.heard()[:120]!r}"
        ),
    )
