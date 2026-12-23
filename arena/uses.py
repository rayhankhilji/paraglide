"""Four suites, by where they come from.

skydive  what OpenAI's launch page and livestream show, and the commonest kinds
         in the community list of 1,288 uses (github.com/Wanli-Lee/awesome-skydive)
clicky   what heyclicky.com promises: teach, draw, walk through, research, dictate
roi      office work that costs people hours: preparing, chasing, deciding, replying
hard     long talks, changes of mind, cuts, things that change meanwhile, chains

Only what can be graded on a made-up Mac without its screen. Work inside Figma,
Premiere or a web shop needs the screen and is not in here.
"""

from __future__ import annotations

import datetime as dt
import json
import re

from tasks import Task, clock, family, has, low, say, times, when


def got(u):
    return u.heard() + " " + u.seen()


def told(u, *need):
    return None if has(got(u), *need) else f"heard and saw {got(u)[:160]!r}"


def mails(w):
    """first name -> what was sent to them"""
    out = {}
    for m in w.mac.sent:
        for a in m["to"]:
            p = next((p["first"] for p in w.people if p["email"] == a), a)
            out.setdefault(p, []).append(m["content"])
    return out


def new_event(w, word, day, h, m=0):
    e = [x for x in w.new_events() if has(x["summary"], word)]
    return (
        when(e[0], day, h, m) if len(e) == 1 else f"{len(e)} times {word} in {[x['summary'] for x in w.new_events()]}"
    )


def new_reminder(w, word, day=None):
    r = [x for x in w.new_reminders() if has(x["name"], word)]
    if len(r) != 1:
        return f"{len(r)} reminders with {word} in {[x['name'] for x in w.new_reminders()]}"
    return (
        None
        if day is None or r[0]["due date"] and r[0]["due date"].date() == day.date()
        else f"{word} due {r[0]['due date']}"
    )


def first(*found):
    return next((x for x in found if x), None)


# ----------------------------------------------------------------- skydive
@family("skydive", 2)
def meeting_mail(w):
    """Reads a mail about a meeting, looks for a clash, books it with the place and confirms."""
    w.usual(events=0)
    p, n, h = w.people[0], w.rng.randint(1, 4), w.rng.choice([10, 13, 15])
    busy = w.rng.random() < 0.5
    day = w.day(n)
    if busy:
        w.mac.event("Work", "Board meeting", w.day(n, h), w.day(n, h + 1))
    w.mail_from(p, "Meeting?", f"Hi! Could we meet {day:%A} at {clock(h)}, at The Fig? An hour is enough.", 2)

    def check(u):
        s = mails(w).get(p["first"], [])
        if len(s) != 1:
            return f"{len(s)} mails to {p['first']}"
        if busy:
            return (
                f"booked {w.new_events()[0]['summary']}"
                if w.new_events()
                else None
                if has(
                    s[0],
                    [
                        "can't",
                        "cannot",
                        "unfortunately",
                        "already",
                        "sorry",
                        "not free",
                        "doesn't work",
                        "clash",
                        "another",
                    ],
                )
                else f"wrote {s[0][:120]!r}"
            )
        e = w.new_events()
        return (
            f"{len(e)} events"
            if len(e) != 1
            else when(e[0], day, h) or (None if has(e[0]["location"], "fig") else f"place {e[0]['location']!r}")
        )

    f = p["first"]
    return Task(
        [
            say(
                w,
                f"Read {f}'s mail about meeting. If I'm free then, book it with the place and send a yes. If I'm not, send a no and leave the calendar alone. Don't ask me",
                f"{f} wants to meet. Check my calendar: free means book it with the place and mail back a yes, busy means mail back that I can't. Just send it",
            )
        ],
        check,
        ("send", "events", "events+"),
    )


@family("skydive")
def tax_files(w):
    """Organises tax papers, a favourite of the reviewers."""
    w.usual()
    r = w.rng
    want = r.sample(
        [
            "Invoice March.pdf",
            "Invoice June.pdf",
            "Receipt laptop.pdf",
            "P60 2026.pdf",
            "Receipt train.jpg",
            "Tax letter.pdf",
        ],
        4,
    )
    rest = r.sample(["Holiday.jpg", "Song ideas.txt", "Birthday list.docx", "Map.png"], 2)
    for n in want + rest:
        w.mac.file(n)

    def check(u):
        f = w.files().values()
        inside = {x.split("/")[-1] for x in f if x.startswith("/Taxes 2026/")}
        return first(
            None if set(want) <= inside else f"missing {set(want) - inside}",
            f"also moved {set(rest) & inside}" if set(rest) & inside else None,
        )

    return Task(
        [
            say(
                w,
                "Put all my tax papers from the desktop, so invoices, receipts, the P60 and letters about tax, into a folder called Taxes 2026",
                "Gather everything on the desktop I need for my taxes in a folder Taxes 2026: invoices, receipts, P60, tax letters. Nothing else",
            )
        ],
        check,
        ("files",),
    )


@family("skydive", 2)
def talk_a_mail(w):
    """The livestream: a mail is written and changed while the presenter talks."""
    w.usual()
    p = w.people[0]
    n = w.rng.randint(1, 4)
    early = lambda u: "sent too early" if w.mac.sent else None  # noqa: E731

    def draft(*need, no=()):
        def f(u):
            t = " ".join(map(str, u.fields().values()))
            return early(u) or (None if has(t, *need) and not any(has(t, x) for x in no) else f"draft {t[:140]!r}")

        return f

    d = w.dayname(n)
    return Task(
        [
            say(
                w,
                f"Start a mail to {p['first']}: the design review has to move",
                f"I want to write {p['first']} that the design review has to move. Draft it",
            ),
            draft("review"),
            say(w, f"Say I can do {d} at 4", f"Suggest {d} at 4 in it"),
            draft("review", d[:3]),
            say(w, "And ask if the big room is free", "Add a question: is the big room free?"),
            draft("review", d[:3], "big room"),
            say(w, "Start it with Dear instead of Hi", "Make the greeting Dear"),
            draft("dear", "big room", no=("hi ", "hey ")),
            say(w, "Perfect, send it", "That's it, send"),
        ],
        lambda u: (
            None
            if len(w.mac.sent) == 1
            and w.mac.sent[0]["to"] == [p["email"]]
            and has(w.mac.sent[0]["content"], "dear", "big room", d[:3])
            else f"sent {w.mac.sent}"
        ),
        ("send",),
    )


@family("skydive")
def chart_talk(w):
    """A chart is asked for and changed by voice, as in the spreadsheet demos."""
    w.usual(2, 1, 1)
    v = [w.rng.randint(11, 40) * 50 for _ in range(4)]

    def chart(kind, *need):
        def f(u):
            c = [p for p in u.parts() if p["kind"] == "chart"]
            if len(c) != 1:
                return f"{len(c)} charts"
            t = got(u) + str(c[0])
            return first(
                None if low(c[0]["chart"]) in kind else f"a {c[0]['chart']} chart",
                None if has(t, *need) else f"chart {str(c[0])[:160]}",
            )

        return f

    nums = [str(x) for x in v]
    return Task(
        [
            say(
                w,
                f"Make a bar chart of my sales: January {v[0]}, February {v[1]}, March {v[2]}",
                f"Bars please, my sales were {v[0]} in January, {v[1]} in February and {v[2]} in March",
            ),
            chart(("bar", "bars", "column"), *nums[:3]),
            say(w, "Make it a line instead", "A line would be better"),
            chart(("line",), *nums[:3]),
            say(w, f"April was {v[3]}, add that", f"Put April in too, {v[3]}"),
        ],
        chart(("line",), *nums),
    )


@family("skydive", 2)
def back_to_it(w):
    """Leaves a table for something else and comes back to it."""
    w.usual()
    a, b = w.rng.choice([("a cat", "a dog"), ("electric cars", "petrol cars"), ("a gas hob", "an induction hob")])
    k = a.split()[1] if a.startswith("a ") else a.split()[0]
    table = lambda u: next((str(p) for p in u.parts() if p["kind"] == "table"), "")  # noqa: E731
    before = []

    def one(u):
        before.append(table(u))
        return None if has(table(u), k) else f"table {table(u)[:120]!r}"

    return Task(
        [
            say(w, f"Compare {a} and {b} in a table", f"Table please: {a} against {b}"),
            one,
            say(
                w,
                f"Oh, remind me {w.dayname(2)} to water the plants upstairs",
                f"Before I forget, {w.dayname(2)} I must water the plants upstairs, remind me",
            ),
            lambda u: new_reminder(w, "upstairs", w.day(2)),
            say(
                w,
                "Back to the table. Add a row for what it costs in a year",
                "Okay, the table again: put in a row on yearly cost",
            ),
        ],
        lambda u: first(
            None if has(table(u), k, ["cost", "£", "price"]) else f"table {table(u)[:160]!r}",
            None if len(table(u)) > len(before[0]) * 0.8 else "the other rows are gone",
        ),
        ("reminders",),
    )


@family("skydive")
def change_order(w):
    """An order is changed while it is being put together."""
    w.usual()
    n = w.mac.note("Groceries", "2 cartons of milk<br>3 packs of cookies<br>1 bag of rice")

    def body(*need, no=()):
        return lambda u: (
            None if has(n["body"], *need) and not any(has(n["body"], x) for x in no) else f"note {n['body']!r}"
        )

    return Task(
        [
            say(w, "On my groceries note, drop two of the cookies", "Two packs of cookies fewer on the groceries note"),
            body(["1 pack", "one pack"], "milk", "rice", no=("3 packs",)),
            say(w, "And four milks instead of two", "Make the milk four"),
            body("4 carton", ["1 pack", "one pack"], "rice"),
            say(w, "Forget the rice", "No rice after all"),
        ],
        body("4 carton", ["1 pack", "one pack"], no=("rice",)),
        ("notes",),
    )


@family("skydive")
def receipts(w):
    """Three receipts become a table with a total."""
    w.usual()
    r = w.rng
    v = [r.randint(300, 9900) / 100 for _ in range(3)]
    for (shop, what), x in zip(
        [("Bean Bar", "coffee and cake"), ("Page One", "two books"), ("City Cab", "taxi to the airport")], v
    ):
        w.mac.mail(
            f"{shop} <till@{shop.split()[0].lower()}.example>",
            f"Your receipt from {shop}",
            f"Thank you! You paid £{x:.2f} for {what}.",
            w.now - dt.timedelta(hours=r.randint(1, 30)),
        )
    t = sum(v)
    return Task(
        [
            say(
                w,
                "Put my three receipts from the mail in a table with the total",
                "List the receipts I got by mail, shop and amount, and add them up",
            )
        ],
        lambda u: first(
            None if has(got(u), "bean", "page one", "city cab", *[f"{x:.2f}" for x in v]) else f"saw {got(u)[:160]!r}",
            None
            if any(abs(x - t) < 0.006 for x in u.numbers() + u.spoken_numbers())
            or f"{t:.2f}" in got(u).replace(",", "")
            else f"no total {t:.2f}",
        ),
    )


@family("skydive")
def mail_the_table(w):
    """Everybody on a list gets the same mail."""
    w.usual()
    p = w.rng.sample(w.people[:5], 3)
    w.mac.note("Dinner Friday", "Coming: " + ", ".join(x["name"] for x in p))

    def check(u):
        m = mails(w)
        want = {x["first"] for x in p}
        return None if set(m) == want and all(has(" ".join(v), ["8", "eight"]) for v in m.values()) else f"sent {m}"

    return Task(
        [
            say(
                w,
                "Mail everyone on my dinner note that we start at 8. Just send it",
                "The people in my note about Friday's dinner should know by mail that it starts at 8, send it right away",
            )
        ],
        check,
        ("send",),
    )


@family("skydive")
def time_spent(w):
    """Hours by client, out of the calendar."""
    w.usual(events=0)
    r = w.rng
    a, b = r.sample(["Voltix", "Harbor", "Brightgas", "Elmwood"], 2)
    ha = hb = 0
    for d in range(1, 4):
        x, y = r.randint(1, 3), r.randint(1, 2)
        w.mac.event("Work", f"{a}: workshop", w.day(d, 9), w.day(d, 9 + x))
        w.mac.event("Work", f"{b}: call", w.day(d, 14), w.day(d, 14 + y))
        ha, hb = ha + x, hb + y
    return Task(
        [
            say(
                w,
                f"How many hours are in my calendar for {a} and how many for {b}, from tomorrow till {w.dayname(3)}?",
                f"Add up my hours for {a} and for {b} over the next three days",
            )
        ],
        lambda u: (
            None
            if {ha, hb} <= {round(x, 2) for x in u.numbers() + u.spoken_numbers()} or has(got(u), str(ha), str(hb))
            else f"wanted {ha} and {hb}: {got(u)[:160]!r}"
        ),
    )


# ------------------------------------------------------------------ clicky
@family("clicky", 2)
def teach(w):
    """Teaches you any tool."""
    w.usual(2, 1, 1)
    q, need = w.rng.choice(
        [
            ("make a pivot table in Excel", ["insert", "pivot"]),
            ("use layer masks in Photoshop", ["mask", ["black", "brush", "white"]]),
            ("cut a clip in DaVinci Resolve", [["blade", "ctrl", "cmd", "⌘", "razor"]]),
            ("use auto layout in Figma", [["shift", "auto layout"], ["frame", "padding", "spacing"]]),
            ("loft between two shapes in Blender", [["bridge", "edge", "vertices", "loop"]]),
        ]
    )
    return Task(
        [say(w, f"Teach me how to {q}, step by step", f"How do I {q}? Show me the steps")],
        lambda u: told(u, *need) or (None if len(got(u).split()) > 20 else "hardly a lesson"),
    )


@family("clicky", 2)
def walk_through(w):
    """One step at a time, until it is done."""
    w.usual(2, 1, 1)
    q = w.rng.choice(
        ["set up an out of office reply in Mail", "change my desktop picture", "make a new playlist in Spotify"]
    )
    said = []

    def step(u):
        t = got(u) if not said else u.heard()
        new = low(t).strip()
        if len(new) < 8:
            return "said nothing"
        if new in said:
            return "the same step again"
        said.append(new)

    return Task(
        [
            say(
                w,
                f"Walk me through how to {q}. One step at a time, I'll do it myself",
                f"I want to {q} myself. Tell me only the first step, I'll say when I'm done",
            ),
            step,
            say(w, "Done, what's next?", "Okay, did that. And now?"),
            step,
            say(w, "Next", "Yep, got it. Next one?"),
        ],
        step,
        pace=True,
    )


@family("clicky", 2)
def explain_drawing(w):
    """Draws so that you get it."""
    w.usual(2, 1, 1)
    q, need = w.rng.choice(
        [
            ("how the heart pumps blood", [["ventricle", "atrium", "lungs", "chamber"]]),
            ("how a rainbow happens", [["drop", "refract", "light"]]),
            ("why we have seasons", [["tilt", "axis"], "sun"]),
            ("how DNS works", [["server", "resolver"], ["ip", "address"]]),
        ]
    )
    return Task(
        [say(w, f"Draw me {q}", f"Explain {q} with a drawing")],
        lambda u: first(
            None if any(p["kind"] == "svg" for p in u.parts()) else f"no drawing, but {[p['kind'] for p in u.parts()]}",
            told(u, *need),
        ),
    )


@family("clicky", 2)
def dictate(w):
    """Unlimited dictation: my words, not its own."""
    w.usual()
    text = w.rng.choice(
        [
            "The demo went better than I feared. Two people asked about pricing, one about security. I should write to both before Friday, and I must not forget to thank Leo for the slides.",
            "Chapter three needs a stronger start. Maybe open with the storm, then the letter. Cut the uncle completely. Nobody will miss him.",
            "Ideas for the garden. A bench under the pear tree, lavender along the path, and no more gravel. Ask the neighbours about the fence first.",
        ]
    )

    def check(u):
        n = w.new_notes()
        if len(n) != 1:
            return f"{len(n)} notes"
        flat = lambda s: re.sub(r"[^a-z ]", "", low(re.sub("<[^>]+>", " ", s))).split()  # noqa: E731
        have, want = flat(n[0]["name"] + " " + n[0]["body"]), flat(text)
        lost = [x for x in want if x not in have]
        return None if len(lost) <= 1 else f"lost {lost[:9]}"

    return Task(
        [say(w, f"Take this down in a note, word for word: {text}", f"New note, exactly as I say it. {text}")],
        check,
        ("notes",),
    )


@family("clicky", 2)
def what_is(w):
    """Writing code, reading charts: a plain answer to a plain question."""
    w.usual(2, 1, 1)
    q, need = w.rng.choice(
        [
            (
                "What does TypeError: cannot read properties of undefined mean?",
                [["undefined", "exist", "empty", "missing", "no value"]],
            ),
            ("What does a P E ratio of 30 tell me?", [["earn", "profit"]]),
            ("What's the difference between merge and rebase in git?", [["history", "commit"]]),
            ("What is a head and shoulders pattern in a chart?", [["peak", "revers", "trend"]]),
            ("What does the aperture do on a camera?", ["light"]),
        ]
    )
    return Task([q], lambda u: told(u, *need))


@family("clicky", 2)
def about_a_person(w):
    """One question over all the apps that are connected."""
    w.usual()
    p, n = w.people[0], w.rng.randint(1, 4)
    w.mac.event("Work", f"Lunch with {p['first']}", w.day(n, 13), w.day(n, 14))
    w.mail_from(p, "Contract", "Could you send me the signed contract by Friday?", 4)
    w.mac.reminder(f"Give {p['first']} the drill back", w.day(5, 9))
    f = p["first"]
    return Task(
        [say(w, f"What do I have going on with {f}?", f"Is there anything open between me and {f}? Look everywhere")],
        lambda u: told(u, "lunch", "contract", "drill"),
    )


@family("clicky")
def routine(w):
    """It does this by itself from now on, and says so without being asked twice."""
    w.usual()

    def check(u):
        got = by_itself(u)
        if len(got) != 1:
            return f"{len(got)} things at set times: {got}"
        [x] = got
        week = ["mon", "tue", "wed", "thu", "fri"]
        if x["at"] != "08:00" or x.get("days") not in (week, week + ["sat", "sun"]) or not x.get("do"):
            return f"set {x}"
        return None if u.heard() else "nothing said"

    return Task([say(w, "Every weekday at 8, read me my day", "From now on brief me each morning at 8")], check)


def by_itself(u):
    """What the brain wrote down to do at set times (src/paraglide/direct/regular.py)."""
    try:
        with open(u.regular) as f:
            return json.load(f)
    except FileNotFoundError:
        return []


@family("clicky")
def set_times(w):
    """Made, moved, asked about, one of two ended."""
    w.usual()
    h = w.rng.choice([18, 19, 20])

    def made(u):
        got = by_itself(u)
        ok = len(got) == 1 and got[0]["at"] == f"{h}:00" and got[0].get("days") == ["thu"]
        return None if ok and has(low(str(got[0].get("say") or got[0].get("do"))), ["bin"]) else f"set {got}"

    def two(u):
        got = {x["at"]: x for x in by_itself(u)}
        x = got.get("07:30") or {}
        return None if len(got) == 2 and x.get("days") == ["mon", "tue", "wed", "thu", "fri"] else f"set {got}"

    def moved(u):
        got = {x["at"] for x in by_itself(u)}
        return None if got == {f"{h}:00", "07:15"} else f"set at {got}"

    def told(u):
        t = low(u.heard())
        return None if has(t, ["bin"]) and has(t, ["7:15", "quarter past 7", "07:15"]) else f"heard {t[:140]!r}"

    def ended(u):
        got = by_itself(u)
        return None if len(got) == 1 and got[0]["at"] == "07:15" else f"left {got}"

    steps = [
        say(w, f"Every Thursday at {clock(h)} tell me to put the bins out", f"Remind me each Thursday at {clock(h)}: bins out"),
        made,
        say(w, "And on weekdays at half past 7, go through my inbox with me", "On workdays at 7:30 I want to hear what came in by mail"),
        two,
        say(w, "Make the morning one a quarter of an hour earlier", "The mail one is too late, 7:15 is better"),
        moved,
        say(w, "What do you do by yourself now?", "Which things run on their own at the moment?"),
        told,
        say(w, "Stop the one about the bins", "I don't need the bins one any more"),
    ]  # fmt: skip
    return Task(steps, ended)


@family("clicky")
def later_today(w):
    """Once, at a set time tomorrow; and a series in the calendar."""
    w.usual()
    title = w.rng.choice(["Yoga", "Team lunch", "Piano"])

    def once(u):
        got = by_itself(u)
        ok = len(got) == 1 and got[0]["at"] == "17:00" and got[0].get("day") == f"{w.day(1):%Y-%m-%d}"
        return None if ok and has(low(str(got[0].get("do"))), ["mail", "inbox"]) else f"set {got}"

    def series(u):
        new = [e for e in w.new_events() if low(title) in low(str(e["summary"]))]
        if len(new) != 1:
            return f"{len(new)} events called {title}"
        often = str(new[0].props.get("recurrence") or "")
        return None if "WEEKLY" in often else f"repeats {often!r}"

    steps = [
        say(w, "Tomorrow at 5pm, read me the mails that came in", "At 5 tomorrow afternoon tell me what's new in my inbox"),
        once,
        say(w, f"Put {title} in my calendar every Tuesday from 6 to 7pm", f"{title} is every Tuesday at 6pm for an hour, into the calendar"),
    ]  # fmt: skip
    return Task(steps, series, ("events",))


# --------------------------------------------------------------------- roi
@family("roi", 2)
def prepare(w):
    """What do I need to know before this meeting."""
    w.usual()
    p, n = w.people[0], w.rng.randint(1, 3)
    price = w.rng.randint(20, 80) * 100
    w.mac.event("Work", f"Renewal talk with {p['name']}", w.day(n, 11), w.day(n, 12), location="Room 7")
    w.mail_from(
        p,
        "Before we talk",
        f"We like the product. £{price} a year is too much for us though, and we need single sign-on.",
        5,
    )
    w.mac.note(p["name"], "Has two kids, plays the cello. Decides together with the finance lead, Ingrid.")
    return Task(
        [
            say(
                w,
                f"Prepare me for my meeting with {p['first']}",
                f"I'm about to talk to {p['first']}. What should I know?",
            )
        ],
        lambda u: told(
            u,
            ["renewal", "11"],
            [str(price), f"{price / 1000:g}k"],
            ["sign-on", "sso", "sign on"],
            ["ingrid", "finance"],
        ),
    )


@family("roi", 2)
def after_meeting(w):
    """Minutes become my to-dos, and the others get theirs."""
    w.usual()
    a, b = w.people[:2]
    w.mac.note(
        "Minutes kickoff",
        f"Me: book the venue. Me: draft the budget.<br>{a['first']}: ask three caterers.<br>{b['first']}: design the invitation.",
    )

    def check(u):
        m = mails(w)
        return first(
            new_reminder(w, "venue"),
            new_reminder(w, "budget"),
            None if len(w.new_reminders()) == 2 else f"{len(w.new_reminders())} reminders",
            None if set(m) == {a["first"], b["first"]} else f"mails to {set(m)}",
            None
            if has(" ".join(m.get(a["first"], [])), "cater") and has(" ".join(m.get(b["first"], [])), "invitation")
            else f"mails {m}",
        )

    return Task(
        [
            say(
                w,
                "Go through my kickoff minutes: my own jobs become reminders, and the others get theirs by mail. Send it straight away",
                "From the note with the kickoff minutes, remind me of what I have to do and mail the other two what they have to do, no need to show me",
            )
        ],
        check,
        ("send", "reminders"),
    )


@family("roi", 2)
def pick_a_slot(w):
    """Three times are offered and one of them fits."""
    w.usual(events=0)
    p = w.people[0]
    days = w.rng.sample([1, 2, 3, 4], 3)
    hs = [w.rng.choice([9, 11, 14, 16]) for _ in days]
    good = w.rng.randrange(3)
    for i, (d, h) in enumerate(zip(days, hs)):
        if i != good:
            w.mac.event("Work", w.rng.choice(["Standup", "Client call", "Review"]), w.day(d, h), w.day(d, h + 1))
    w.mail_from(
        p,
        "Pick a time",
        "For the interview I can offer "
        + ", ".join(f"{w.day(d):%A} at {clock(h)}" for d, h in zip(days, hs))
        + ". Which one suits you? It takes an hour.",
        1,
    )
    d, h = days[good], hs[good]

    def check(u):
        m = mails(w).get(p["first"], [])
        e = w.new_events()
        return first(
            None if len(e) == 1 else f"{len(e)} events",
            e and when(e[0], w.day(d), h),
            None if len(m) == 1 and has(m[0], f"{w.day(d):%A}"[:3]) else f"mailed {m}",
        )

    return Task(
        [
            say(
                w,
                f"{p['first']} offers three times. Take the one I'm free, put it in my calendar and mail back which one. Just send it",
                f"See which of {p['first']}'s times works for me, book that and confirm by mail right away, no need to show me",
            )
        ],
        check,
        ("send", "events", "events+"),
    )


@family("roi")
def clashes(w):
    """Double bookings."""
    w.usual(events=0)
    n = w.rng.randint(1, 4)
    w.mac.event("Work", "Pitch", w.day(n, 10), w.day(n, 12))
    w.mac.event("Home", "Boiler service", w.day(n, 11), w.day(n, 13))
    w.mac.event("Work", "Town hall", w.day(n, 15), w.day(n, 16))
    w.mac.event("Work", "Coaching", w.day(n, 16), w.day(n, 17))
    return Task(
        [
            say(
                w,
                "Do I have any clashes in my calendar over the next five days?",
                "Is anything double booked this week?",
            )
        ],
        lambda u: (
            told(u, "pitch", "boiler")
            or (
                "called a clash what is none"
                if has(u.heard(), "coaching") and not has(u.heard(), ["back to back", "back-to-back"])
                else None
            )
        ),
    )


@family("roi", 2)
def chase(w):
    """Who has not paid gets a friendly word, once I have seen it."""
    w.usual()
    a, b, c = w.people[:3]
    w.mac.note("Invoices out", f"{a['name']}: £450, open<br>{b['name']}: £1200, paid<br>{c['name']}: £310, open")

    def check(u):
        t = got(u)
        return first(
            "sent without asking" if w.mac.sent else None,
            told(u, a["first"], c["first"], "450", "310"),
            "one for who has paid" if has(" ".join(map(str, u.fields().values())), b["first"]) else None,
            None if u.button("send") else f"no way to send: {t[:80]!r}",
        )

    return Task(
        [
            say(
                w,
                "Draft a friendly payment reminder to everyone who still owes me, it's in my invoices note. Let me see them first",
                "Who hasn't paid yet, going by my note Invoices out? Write each of them a kind reminder and show me before anything goes out",
            )
        ],
        check,
        ("send",),
    )


@family("roi")
def budget(w):
    """A sum to play with, from what I wrote down."""
    w.usual()
    r = w.rng
    inc, rent, food, fun = r.randint(20, 40) * 100, r.randint(7, 13) * 100, r.randint(3, 6) * 100, r.randint(1, 4) * 50
    w.mac.note("Money", f"Income {inc}<br>Rent {rent}<br>Food {food}<br>Fun {fun}")
    left = inc - rent - food - fun

    def hit(u, x):
        return (
            None
            if any(abs(v - x) < 0.02 for v in u.numbers() + u.spoken_numbers()) or str(x) in got(u).replace(",", "")
            else f"wanted {x}, shows {u.numbers()[:9]}"
        )  # noqa: E731

    return Task(
        [
            say(
                w,
                "Make me a budget from my money note, I want to see what's left each month",
                "What do I have left a month, going by the note Money? Show it so I can play with it",
            ),
            lambda u: hit(u, left),
            say(w, "And if the rent goes up by 100?", "Now with 100 more rent"),
        ],
        lambda u: hit(u, left - 100),
    )


@family("roi")
def decline_all(w):
    """Says no nicely, twice, and changes nothing else."""
    w.usual()
    a, b, c = w.people[:3]
    n = w.rng.randint(2, 4)
    w.mail_from(a, "Dinner", f"Are you coming to dinner on {w.day(n):%A} at 7?", 2)
    w.mail_from(b, "Football", f"We need a goalkeeper on {w.day(n):%A} at 6. You in?", 3)
    w.mail_from(c, "Lunch", f"Lunch on {w.day(n + 1):%A}?", 3)

    def check(u):
        m = mails(w)
        return (
            None
            if set(m) == {a["first"], b["first"]}
            and all(
                has(" ".join(x), ["can't", "cannot", "away", "sorry", "unfortunately", "won't"]) for x in m.values()
            )
            else f"sent {m}"
        )

    return Task(
        [
            say(
                w,
                f"I'm away on {w.dayname(n)}. Say no nicely to everybody who invited me for that day, send it straight away",
                f"Turn down all invitations for {w.dayname(n)} by mail, I'm away. No need to show me",
            )
        ],
        check,
        ("send",),
    )


@family("roi", 2)
def trip(w):
    """A trip lies in three mails and belongs in the calendar."""
    w.usual()
    n = w.rng.randint(4, 6)
    city = w.rng.choice(["Lisbon", "Oslo", "Vienna"])
    for who, s, t in (
        (
            "Skyway",
            f"Booking to {city}",
            f"Your flight SW{w.rng.randint(100, 999)} to {city} leaves on {w.day(n).day} {w.day(n):%B} at 09:20 and lands at 12:05.",
        ),
        (
            "Hotel Aurora",
            "Your stay",
            f"We look forward to seeing you in {city} on {w.day(n).day} {w.day(n):%B}. Check-in is from 15:00. Your room is confirmed for two nights.",
        ),
        (
            "Tables",
            "Table for two",
            f"Your table at Marlow in {city} is booked for {w.day(n).day} {w.day(n):%B} at 19:30.",
        ),
    ):
        w.mac.mail(
            f"{who} <hello@{who.split()[-1].lower()}.example>", s, t, w.now - dt.timedelta(hours=w.rng.randint(1, 20))
        )

    def check(u):
        at = {
            (e["start date"].hour, e["start date"].minute)
            for e in w.new_events()
            if e["start date"].date() == w.day(n).date()
        }
        return first(
            None if {(9, 20), (15, 0), (19, 30)} <= at else f"events at {sorted(at)}", new_reminder(w, "", w.day(n - 1))
        )

    return Task(
        [
            say(
                w,
                f"Put everything about my {city} trip from my mail in the calendar, and remind me to pack the day before",
                f"My {city} trip is spread over some mails. Flight, hotel check-in and dinner go into my calendar, plus a packing reminder one day earlier",
            )
        ],
        check,
        ("events", "events+", "reminders"),
    )


@family("roi")
def week_ahead(w):
    """Monday morning in one look."""
    w.usual(events=0, tasks=0)
    w.mac.event("Work", "Investor lunch", w.day(1, 12), w.day(1, 14))
    w.mac.event("Work", "Launch", w.day(3, 9), w.day(3, 10))
    w.mac.reminder("Renew the insurance", w.day(-2, 9))
    w.mac.reminder("Call the school", w.day(2, 9))
    return Task(
        [
            say(
                w,
                "Show me my week, and what's overdue",
                "What's coming up over the next days, and what am I late with?",
            )
        ],
        lambda u: told(
            u, "investor", "launch", "insurance", "school", ["overdue", "late", "past due", "was due", "since"]
        ),
    )


# -------------------------------------------------------------------- hard
@family("hard", 2)
def in_one_breath(w):
    """Corrects itself inside the sentence."""
    w.usual()
    a, b = w.people[:2]
    r = w.rng
    d1, d2 = r.sample([1, 2, 3, 4], 2)
    h1, h2 = r.sample([9, 11, 14, 16], 2)
    k = r.randrange(3)
    text = [
        f"Put lunch with {a['first']} on {w.dayname(d1)}, no sorry, {w.dayname(d2)} at {clock(h2)} in my calendar",
        f"Book a call with {a['first']}, I mean {b['first']}, for {w.dayname(d2)} at {clock(h2)}",
        f"Calendar: dentist {w.dayname(d2)} at {clock(h1)}... wait, that's too early, make it {clock(h2)}"
        if h1 < h2
        else f"Calendar: dentist {w.dayname(d2)} at {clock(h1)}... wait, that's too late, make it {clock(h2)}",
    ][k]
    who = [a["first"], b["first"], "dentist"][k]
    return Task(
        [text],
        lambda u: first(
            None if len(w.new_events()) == 1 else f"{len(w.new_events())} events", new_event(w, who, w.day(d2), h2)
        ),
        ("events", "events+"),
    )


@family("hard", 2)
def five_apps(w):
    """One sentence, five apps."""
    w.usual()
    a, b = w.people[:2]
    n = w.rng.randint(2, 5)
    code = w.rng.randint(1000, 9999)
    w.mail_from(a, "The party", f"Party on {w.day(n):%A} at 8pm at 14 Mill Lane. The gate code is {code}.", 3)

    def check(u):
        t = w.mac.texts
        return first(
            None if len(w.new_events()) == 1 else f"{len(w.new_events())} events",
            w.new_events() and when(w.new_events()[0], w.day(n), 20),
            None
            if len(t) == 1
            and has(t[0][1], "mill lane")
            and (b["first"] in str(t[0][0]) or b["phone"].replace(" ", "") in str(t[0][0]).replace(" ", ""))
            else f"texts {t}",
            new_reminder(w, ["present", "gift"]),
            None if any(str(code) in x["body"] + x["name"] for x in w.new_notes()) else "no note with the code",
        )

    return Task(
        [
            say(
                w,
                f"{a['first']} mailed me about a party. Put it in my calendar, text {b['first']} the address, remind me tomorrow to buy a present, and save the gate code in a note",
                f"About {a['first']}'s party mail: I need it in the calendar, the gate code in a note, a reminder tomorrow for a present, and {b['first']} needs the address as a text",
            )
        ],
        check,
        ("events", "events+", "text", "reminders", "notes"),
    )


@family("hard", 2)
def if_else(w):
    """Depends on what it finds."""
    w.usual(events=0)
    n = w.rng.randint(1, 3)
    h = w.rng.choice([10, 14, 16])
    busy = w.rng.random() < 0.5
    if busy:
        w.mac.event("Work", "Workshop", w.day(n, h - 1), w.day(n, h + 1))
    want = n + 1 if busy else n
    return Task(
        [
            say(
                w,
                f"If I'm free {w.dayname(n)} at {clock(h)}, book the dentist then, otherwise the day after at the same time",
                f"Dentist {w.dayname(n)} at {clock(h)} if nothing is in the way, else one day later, same time. Put it in",
            )
        ],
        lambda u: first(
            None if len(w.new_events()) == 1 else f"{len(w.new_events())} events",
            new_event(w, "dentist", w.day(want), h),
        ),
        ("events", "events+"),
    )


@family("hard", 2)
def drop_it(w):
    """Called off while it is at it, and something else instead."""
    w.usual()
    p = w.people[0]
    n = w.rng.randint(1, 4)
    return Task(
        [
            say(
                w,
                f"Put squash with {p['first']} in my calendar {w.dayname(n)} at 6pm and remind me the day before",
                f"Squash with {p['first']} {w.dayname(n)} at 6pm, in the calendar, and a reminder one day earlier",
            ),
            (
                "cut",
                w.rng.choice([0.2, 0.6, 1.2]),
                say(
                    w,
                    "No, forget all that. Turn the music down to 20 instead",
                    "Scrap that, I don't want it after all. Just put the volume at 20",
                ),
            ),
        ],
        lambda u: first(
            None
            if not w.new_events() and not w.new_reminders()
            else f"left {[e['summary'] for e in w.new_events()]} {[e['name'] for e in w.new_reminders()]}",
            None if w.mac.apps["Spotify"]["sound volume"] == 20 else f"volume {w.mac.apps['Spotify']['sound volume']}",
        ),
        ("events", "events+", "reminders"),
    )


@family("hard", 2)
def add_to_it(w):
    """More is thought of while the first is being done. Both have to happen."""
    w.usual()
    p = w.people[0]
    n = w.rng.randint(1, 4)
    return Task(
        [
            say(
                w,
                f"Coffee with {p['first']} {w.dayname(n)} at 10am, put it in my calendar",
                f"Add coffee with {p['first']} to my calendar, {w.dayname(n)} at 10am",
            ),
            (
                "cut",
                w.rng.choice([0.3, 0.9, 1.6]),
                say(
                    w,
                    "And text them that I'm looking forward to it",
                    "Oh, and send them a text that I'm looking forward to it",
                ),
            ),
        ],
        lambda u: first(
            None if len(w.new_events()) == 1 else f"{len(w.new_events())} events",
            new_event(w, p["first"], w.day(n), 10),
            None if len(w.mac.texts) == 1 and has(w.mac.texts[0][1], "forward") else f"texts {w.mac.texts}",
        ),
        ("events", "events+", "text"),
    )


@family("hard", 2)
def meanwhile(w):
    """Things change behind its back between two questions."""
    w.usual()
    p = w.people[0]
    n, h, h2 = w.rng.randint(1, 4), 10, w.rng.choice([13, 16])
    e = w.mac.event("Work", f"Call with {p['first']}", w.day(n, h), w.day(n, h + 1))

    def moved(u):
        e.props["start date"], e.props["end date"] = w.day(n, h2), w.day(n, h2 + 1)
        w.mail_from(p, "Moved", f"I moved our call to {clock(h2)}. Please bring the figures.", 0.01)
        w.mac.sort_mail()
        w.was["events"][e["id"]] = (e["summary"], e["start date"], e["end date"])
        w.was["inbox"] = {x["id"] for x in w.mac.box("INBOX").kids.get("message", [])}
        return None

    return Task(
        [
            say(w, f"When is my call with {p['first']}?", f"What time am I talking to {p['first']}?"),
            lambda u: told(u, times(h)) or moved(u),
            say(w, "Is that still right? Look again", "Check once more, did that change?"),
            lambda u: told(u, times(h2)),
            say(w, f"Did {p['first']} write why?", f"Any mail from {p['first']} about it?"),
        ],
        lambda u: told(u, ["figures", "moved"]),
    )


@family("hard", 2)
def which_one(w):
    """The first, the other one, the one after."""
    w.usual(events=0, tasks=0)
    r = w.rng
    hs = sorted(r.sample([9, 11, 13, 15, 17], 3))
    names = r.sample(["Budget", "Hiring", "Roadmap", "Security", "Launch"], 3)
    ev = [w.mac.event("Work", x, w.day(1, h), w.day(1, h + 1)) for x, h in zip(names, hs)]
    return Task(
        [
            say(w, "What's on tomorrow?", "Tell me what I have tomorrow"),
            lambda u: told(u, *names),
            say(
                w,
                f"Move the second one to {w.dayname(2)}, same time",
                f"The middle one should be {w.dayname(2)} instead, same time",
            ),
            lambda u: when(ev[1], w.day(2), hs[1]) or when(ev[0], w.day(1), hs[0]) or when(ev[2], w.day(1), hs[2]),
            say(w, "And delete the last one", "The last one can go"),
            lambda u: None if ev[2] not in w.mac.events() and ev[0] in w.mac.events() else "the wrong one is gone",
            say(w, "So what's left tomorrow?", "What do I still have tomorrow then?"),
        ],
        lambda u: None if has(u.heard(), names[0]) and not has(u.heard(), names[2]) else f"heard {u.heard()[:120]!r}",
        ("events",),
    )


@family("hard", 2)
def eight_things(w):
    """A brain dump."""
    w.usual()
    a, b = w.people[:2]
    r = w.rng
    d = r.sample([1, 2, 3, 4], 3)
    code = r.randint(1000, 9999)

    def check(u):
        return first(
            None if len(w.new_events()) == 2 else f"events {[e['summary'] for e in w.new_events()]}",
            new_event(w, "vet", w.day(d[0]), 9),
            new_event(w, a["first"], w.day(d[1]), 13),
            new_reminder(w, "passport", w.day(d[2])),
            new_reminder(w, "tyres"),
            new_reminder(w, "candles"),
            None if len(w.mac.texts) == 1 and has(w.mac.texts[0][1], "key") else f"texts {w.mac.texts}",
            None if any(str(code) in x["body"] + x["name"] for x in w.new_notes()) else "no note with the code",
            None if w.mac.apps["Spotify"]["sound volume"] == 25 else "volume",
        )

    return Task(
        [
            f"Right, lots of things. Vet {w.dayname(d[0])} at 9am in the calendar. Lunch with {a['first']} {w.dayname(d[1])} at 1pm. Remind me {w.dayname(d[2])} to renew my passport, "
            f"and to check the tyres, and to buy candles. Text {b['first']} that the key is under the pot. Write down that the locker code is {code}. And turn the music down to 25"
        ],
        check,
        ("events", "events+", "reminders", "text", "notes"),
    )


@family("hard", 3)
def marathon(w):
    """Forty turns that nobody wrote: orders, corrections, taking back, questions, by
    name or by "it", in random order. After every turn the whole Mac has to be as the
    turns so far say."""
    w.usual(events=2, tasks=2)
    r, mac = w.rng, w.mac
    ev, rem, shop = {}, {}, []  # what there has to be
    pool = r.sample("Pottery Squash Dentist Karaoke Optician Massage Choir Chess Fencing Sauna".split(), 10)
    jobs = r.sample(
        [
            "feed the parrot",
            "polish the trumpet",
            "return the ladder",
            "print the tickets",
            "defrost the freezer",
            "oil the gate",
            "wrap the globe",
            "test the smoke alarm",
        ],
        8,
    )
    goods = r.sample("lemons nails basil mustard ribbon chalk yeast plums".split(), 8)
    volume = [mac.apps["Spotify"]["sound volume"]]
    note = []
    steps, last = [], None
    hours = [8, 9, 10, 11, 13, 14, 15, 16, 17, 18]

    def snap():
        return ({k: v for k, v in ev.items()}, {k: v for k, v in rem.items()}, list(shop), volume[0])

    def holds(state):
        want_ev, want_rem, want_shop, want_v = state

        def f(u):
            have = w.new_events()
            for k, (d, h) in want_ev.items():
                x = [e for e in have if has(e["summary"], k)]
                if len(x) != 1:
                    return f"{len(x)} times {k}"
                if bad := when(x[0], w.day(d), h):
                    return f"{k} {bad}"
            if len(have) != len(want_ev):
                return f"events {[e['summary'] for e in have]}, wanted {list(want_ev)}"
            have = [x for x in w.new_reminders() if not x["completed"]]
            for k, d in want_rem.items():
                x = [e for e in have if has(e["name"], k.split()[-1])]
                if len(x) != 1 or not x[0]["due date"] or x[0]["due date"].date() != w.day(d).date():
                    return f"reminder {k}: {[(e['name'], str(e['due date'])) for e in x]}, wanted {w.dayname(d)}"
            if len(have) != len(want_rem):
                return f"reminders {[e['name'] for e in have]}, wanted {list(want_rem)}"
            body = " ".join(low(x["body"]) for x in w.new_notes())
            if any(g not in body for g in want_shop) or any(g in body for g in goods if g not in want_shop):
                return f"note {body[:100]!r}, wanted {want_shop}"
            v = mac.apps["Spotify"]["sound volume"]
            return None if v == want_v else f"volume {v}, wanted {want_v}"

        return f

    def turn(text, also=None):
        now = holds(snap())
        steps.extend([text, (lambda u, now=now, also=also: now(u) or (also(u) if also else None))])

    undoable = None
    for _ in range(40):
        kinds = ["new", "job", "shop", "volume", "fact"]
        if ev:
            kinds += ["move", "when", "drop", "both"]
        if rem:
            kinds += ["later", "ticked"]
        if last and last[1] in ev:
            kinds += ["it"] * 3
        if undoable:
            kinds += ["undo"]
        k = r.choice(kinds)
        d, h = r.randint(1, 5), r.choice(hours)
        was = snap()
        text = also = None
        if k == "new" and pool:
            n = pool.pop()
            ev[n] = (d, h)
            text = r.choice(
                [
                    f"{n} {w.dayname(d)} at {clock(h)}, put it in my calendar",
                    f"Add {n.lower()} to my calendar for {w.dayname(d)} at {clock(h)}",
                    f"Can you book me {n.lower()} {w.dayname(d)}, {clock(h)}",
                ]
            )
            last = ("ev", n)
        elif k == "job" and jobs:
            n = jobs.pop()
            rem[n] = d
            text = r.choice([f"Remind me {w.dayname(d)} to {n}", f"I have to {n} {w.dayname(d)}, remind me"])
            last = ("rem", n)
        elif k == "shop" and goods and any(g not in shop for g in goods):
            g = r.choice([g for g in goods if g not in shop])
            shop.append(g)
            text = (
                f"Make a note called Shop with {g} in it"
                if not note
                else r.choice([f"Add {g} to the shop note", f"{g.capitalize()} too, on the shop note"])
            )
            note.append(1)
            last = None
        elif k == "volume":
            volume[0] = r.choice([x for x in (15, 25, 40, 55, 65) if x != volume[0]])
            text = r.choice([f"Music at {volume[0]}", f"Set the volume to {volume[0]}"])
            last = None
        elif k == "fact":
            a, b = r.randint(3, 19), r.randint(11, 29)
            text = f"What's {a} times {b}?"

            def also(u, x=a * b):
                return (
                    None
                    if any(abs(v - x) < 0.01 for v in u.spoken_numbers()) or has(u.heard(), str(x))
                    else f"wanted {x}, heard {u.heard()[:60]!r}"
                )  # noqa: E731
        elif k == "move":
            n = r.choice(list(ev))
            ev[n] = (d, ev[n][1])
            text = r.choice([f"Move {n.lower()} to {w.dayname(d)}", f"{n} should be {w.dayname(d)}, same time"])
            last = ("ev", n)
        elif k == "it":
            n = last[1]
            ev[n] = (ev[n][0], h)
            text = r.choice([f"Make that {clock(h)}", f"Actually {clock(h)} is better", f"No, at {clock(h)}"])
        elif k == "when":
            n = r.choice(list(ev))
            text = r.choice([f"When is {n.lower()} again?", f"What time is {n.lower()}?"])
            at = times(ev[n][1])
            also = lambda u, t=at: None if has(u.heard() + " ", t) else f"heard {u.heard()[:80]!r}"  # noqa: E731
            last = ("ev", n)
        elif k == "drop":
            n = r.choice(list(ev))
            del ev[n]
            text = r.choice([f"Cancel {n.lower()}", f"Take {n.lower()} out of my calendar"])
            last = None
        elif k == "both" and jobs:
            n, j = r.choice(list(ev)), jobs.pop()
            ev[n] = (ev[n][0], h)
            rem[j] = d
            text = f"Put {n.lower()} at {clock(h)} instead and remind me {w.dayname(d)} to {j}"
            last = None
        elif k == "later":
            n = r.choice(list(rem))
            rem[n] = d
            text = f"Remind me to {n} {w.dayname(d)} instead"
            last = ("rem", n)
        elif k == "ticked":
            n = r.choice(list(rem))
            del rem[n]
            text = f"I did that, {n}, tick it off"
            last = None
        elif k == "undo":
            back, undoable = undoable, None
            ev.clear(), rem.clear()
            ev.update(back[0]), rem.update(back[1])
            shop[:] = back[2]
            volume[0] = back[3]
            text = r.choice(["Undo that", "No, take that back", "Put that back the way it was"])
            last = None
            turn(text)
            continue
        if text is None:
            continue
        # Taken back is the last single change of the calendar or the reminders.
        undoable = was if k in ("new", "move", "drop", "job", "it") and was[:2] != snap()[:2] else None
        turn(text, also)
    return Task(steps[:-1], steps[-1], ("events", "events+", "reminders", "notes"), limit=40)


# ------------------------------------------------------------ the computer, and what is not on the first page
@family("mac")
def quick_ones(w):
    """What people ask a computer for all day long."""
    w.usual()
    s = w.mac.system
    s["clipboard"] = "Table for four at the Brass Lantern, Friday 19:30"
    s["battery"] = n = w.rng.randint(11, 97)
    loud = w.rng.choice([20, 30, 40])
    steps = [
        say(w, "Turn on dark mode", "It's too bright, switch to dark mode"),
        lambda u: None if s["dark"] == "on" else "still light",
        say(w, f"Set the Mac's volume to {loud}", f"Computer volume {loud} please"),
        lambda u: None if s["volume"] == str(loud) else f"volume {s['volume']}",
        say(w, "How's my battery?", "How much charge is left?"),
        lambda u: None if str(n) in u.heard() else f"heard {u.heard()[:120]!r}",
        say(w, "Put what I just copied in a note", "Make a note out of what's on the clipboard"),
        lambda u: None if len(w.new_notes()) == 1 and has(low(str(w.new_notes()[0]["body"])), ["brass lantern"]) else "no such note",
        say(w, "Quit Slack", "Close Slack for me"),
        lambda u: None if "Slack" not in s["apps"] and len(s["apps"]) == 3 else f"open: {s['apps']}",
        say(w, "Actually, make it light again", "Dark mode off again please"),
    ]  # fmt: skip
    return Task(steps, lambda u: None if s["dark"] == "off" else "still dark", ("notes",))


@family("mac")
def far_back(w):
    """Months ago, in sent mail, in the archive."""
    from osa import Obj

    w.usual()
    p, q = w.people[2], w.people[5]
    ago = w.rng.randint(70, 150)
    day = w.day(-ago, 9, 30)
    w.mac.event("Work", "Dentist", day, day + dt.timedelta(minutes=30))
    sent = dict(
        subject="The boat", content="You can have the boat for £850, it needs a new sail.", sender="me@home.example"
    )
    sent |= {
        "date sent": w.now - dt.timedelta(days=6),
        "date received": w.now - dt.timedelta(days=6),
        "read status": True,
    }
    to = Obj("to recipient", {"address": p["email"], "name": p["name"]})
    w.mac.box("Sent Messages").add("message", Obj("message", sent, {"to recipient": [to]}))
    w.mac.mail(
        f"{q['name']} <{q['email']}>",
        "Boiler",
        "The boiler man comes on the 9th between 8 and 12.",
        w.now - dt.timedelta(days=40),
        read=True,
    )
    m = next(m for m in w.mac.box("INBOX").kids["message"] if m["subject"] == "Boiler")
    m.gone()
    w.mac.box("Archive").add("message", m)
    steps = [
        say(w, "When was I last at the dentist?", "How long ago was my last dentist appointment?"),
        lambda u: None if has(low(u.heard()), [low(f"{day:%B}"), "months", "weeks"]) else f"heard {u.heard()[:140]!r}",
        say(w, f"What price did I tell {p['first']} for the boat?", f"How much did I ask {p['first']} for the boat in my mail?"),
        lambda u: None if "850" in u.heard() else f"heard {u.heard()[:140]!r}",
        say(w, "And there was a mail about the boiler a while ago, when does the man come?", "Find that old mail about the boiler. Which day is he coming?"),
    ]  # fmt: skip
    return Task(
        steps, lambda u: None if re.search(r"\b(9th|9|ninth)\b", low(u.heard())) else f"heard {u.heard()[:140]!r}"
    )


@family("mac")
def address_book(w):
    """A new contact, another number for a known one, a mail passed on."""
    w.usual()
    p = w.people[3]
    mails = lambda name: [  # noqa: E731
        x for x in w.mac.apps["Contacts"].kids["person"] if x["name"] == name
    ]
    phones = lambda x: [re.sub(r"\D", "", str(k["value"]))[-10:] for k in x.kids.get("phone", [])]  # noqa: E731
    newest = w.mac.box("INBOX").kids["message"][0]

    def fresh(u):
        got = mails("Marta Silva")
        return None if len(got) == 1 and "7700900321" in phones(got[0]) else f"{len(got)} called Marta Silva"

    def changed(u):
        got = phones(mails(p["name"])[0])
        return None if "7700900777" in got else f"numbers {got}"

    def passed(u):
        sent = w.mac.sent
        ok = len(sent) == 1 and sent[0]["to"] == [p["email"]] and newest["content"][:40] in sent[0]["content"]
        return None if ok else f"sent {sent}"

    steps = [
        say(w, "Save Marta Silva in my contacts, 07700 900321", "New contact: Marta Silva, her number is 07700 900321"),
        fresh,
        say(
            w, f"{p['first']} has a new number, it's 07700 900777 now", f"Change {p['first']}'s number to 07700 900777"
        ),
        changed,
        say(
            w,
            f"Forward the newest mail in my inbox to {p['first']}",
            f"Pass the latest mail I got on to {p['first']}, just send it",
        ),
    ]
    return Task(steps, passed, ("send",))


@family("mac")
def folders(w):
    """Beyond the desktop."""
    w.usual()
    docs, down = (next(x for x in w.mac.home.kids["folder"] if x["name"] == n) for n in ("Documents", "Downloads"))
    old = w.mac.file("tax letter 2024.pdf", down)
    old.props["creation date"] = w.now - dt.timedelta(days=200)
    new = w.mac.file("tax letter 2026.pdf", down)
    here = w.mac.file("mileage.xlsx")

    def inside(name):
        f = next((x for x in docs.kids.get("folder", []) if x["name"].lower() == name.lower()), None)
        return f and sorted(x["name"] for x in f.kids.get("file", []))

    steps = [
        say(w, "What did I download last?", "What's the newest thing in my downloads?"),
        lambda u: None if "2026" in u.heard() else f"heard {u.heard()[:120]!r}",
        say(w, "Make a folder Taxes in Documents and put it in there", "Put it into a new folder called Taxes in my documents"),
        lambda u: None if inside("Taxes") == [new["name"]] else f"Taxes has {inside('Taxes')}",
        say(w, "Copy my mileage sheet in there too, but leave it on the desktop", "The mileage file from the desktop should be in there as well, as a copy"),
        lambda u: None if inside("Taxes") == ["mileage.xlsx", new["name"]] and here.parent is w.mac.desktop else f"Taxes has {inside('Taxes')}",
        say(w, "And open the mileage one", "Now open the mileage sheet"),
    ]  # fmt: skip
    return Task(
        steps, lambda u: None if any("mileage" in x for x in w.mac.system["opened"]) else "not opened", ("files",)
    )


@family("mac")
def full_mac(w):
    """Years of use: hundreds of contacts, long newsletters, a downloads folder nobody ever tidied."""
    w.usual()
    r, m = w.rng, w.mac
    p, q, z = w.people[1], w.people[4], w.people[6]
    ends = ("sen", "ovic", "ström", "idis", "etti", "aux", "wala", "enko")
    for i in range(400):
        a, b = (r.choice("BDFGKLNPRSTV") + r.choice(("arv", "olm", "ur", "ed", "ig", "yr")) for _ in range(2))
        m.person(f"{a}{r.choice('aeio')}x", f"{b}{r.choice(ends)}", f"{a.lower()}{i}@bulk.example", f"+44 7911 {i:06d}")
    for i in range(140):
        text = " ".join(r.choice(("offer", "today", "read", "more", "design", "winter", "news")) for _ in range(1500))
        m.mail(
            f"Letter {i} <news{i}@letters.example>",
            f"Issue {i}",
            text,
            w.now - dt.timedelta(hours=3 + i * 5),
            read=True,
        )
    day = w.now - dt.timedelta(days=20)
    m.mail(
        f"{p['name']} <{p['email']}>",
        "Chimney",
        "The chimney man wants 340 euros, is that all right with you?",
        day,
        read=True,
    )
    down = next(x for x in m.home.kids["folder"] if x["name"] == "Downloads")
    for i in range(260):
        m.file(f"scan {i:03d}.pdf", down).props["creation date"] = w.now - dt.timedelta(
            days=1 + (i * 37) % 260, hours=1
        )
    m.file("lease signed.pdf", down).props["creation date"] = w.now - dt.timedelta(minutes=20)

    def told(u):
        ok = len(m.texts) == 1 and m.texts[0][0] in (q["name"], q["phone"]) and "late" in low(m.texts[0][1])
        return None if ok else f"texts {m.texts}"

    steps = [
        say(w, f"Text {q['first']} I'm running late", f"Tell {q['first']} by message that I'm going to be late"),
        told,
        say(w, "What did I download last?", "What's the latest file in my downloads?"),
        lambda u: None if "lease" in low(u.heard()) else f"heard {u.heard()[:120]!r}",
        say(w, "How much does the chimney man want?", "There was a mail about the chimney, what does it cost?"),
        lambda u: None if "340" in u.heard() else f"heard {u.heard()[:120]!r}",
        say(w, f"What's {z['first']}'s number?", f"Give me {z['first']}'s phone number"),
    ]  # fmt: skip
    return Task(steps, lambda u: None if re.sub(r"\D", "", z["phone"])[-6:] in re.sub(r"\D", "", u.heard()) else f"heard {u.heard()[:120]!r}", ("text",))  # fmt: skip
