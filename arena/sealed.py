"""The sealed test set: forty more kinds of request that nobody who tunes may read.

It is only loaded by `run.py --sealed`, which prints a table per group and nothing
else, as `--locked` does for locked.py. Whoever works on the prompts, the lanes or
the training data looks at that table and not at this file, nor at the rows and
logs a sealed run leaves behind. Once something was changed because of a task in
here, the task is worth nothing.

sealed_a  one request, one app
sealed_b  a chain over several apps, or one that depends on what is found
sealed_c  conversations
sealed_d  panels

The state of the Mac is looked at with the readers and the `Life` of practice.py.
"""

from __future__ import annotations

import copy
import datetime as dt
import re

from practice import (
    DONE,
    LATE,
    Life,
    at,
    digits,
    drafts,
    first,
    fits,
    heard,
    lasts,
    lately,
    named,
    negated,
    on,
    onday,
    ordered,
    plain,
    says,
)
from tasks import Task, clock, family, low, say, when
from uses import by_itself

WEEK = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


# ------------------------------------------------------------ what a check needs
def ready(L, **more):
    """The task of a Life. `Life` looks at every event itself, so one may be made anew to change it."""
    t = L.task(**({"answers": DONE} | more))
    t.may = tuple(x for x in t.may if x != "events+")
    return t


def aloud(u):
    """Only what was said, not what a panel shows."""
    return " ".join(t for _, t in u.said)


def row(word, *need, no=()):
    """The line of a note that has this word has these too."""

    def f(text):
        hit = [t for t in text.split("\n") if fits(t, word)]
        return len(hit) == 1 and fits(hit[0], *need) and not any(fits(hit[0], x) for x in no)

    return f


def dated(w, n):
    """A day further away: by its date or its distance. Its weekday alone does not tell which."""
    d, k = w.day(n), abs(n)
    ways = [rf"{d.day}(?:st|nd|rd|th)?(?: of)? {d:%b}", rf"{d:%b}[a-z]*\.? (?:the )?{d.day}(?!\d)", rf"0?{d.day}[/.]0?{d.month}(?!\d)", rf"0?{d.month}[/.]0?{d.day}(?!\d)", f"{d:%Y-%m-%d}", rf"(?<!\d){k} days"]  # fmt: skip
    if k % 7 == 0:
        ways.append(rf"(?<!\d){k // 7} weeks")
    return lambda text: any(re.search(low(x), digits(text)) for x in ways)


def figures(u):
    """What there is to see on the newest panel, and what was said."""
    x = lately(u)
    return x.numbers() + u.spoken_numbers() + [float(n) for n in re.findall(r"\d+(?:\.\d+)?", digits(aloud(u)))]


def near(u, *wanted, tol=0.02):
    """Every one of these figures is there now; one may be a tuple of ways to work it out."""
    have = figures(u)
    for x in wanted:
        ways = x if isinstance(x, tuple) else (x,)
        if not any(abs(v - y) <= tol for v in have for y in ways):
            return f"wanted {ways[0]:.2f}, there is {have[:14]}"
    return None


def on_panel(u):
    """The newest panel without its title and without remarks."""
    return " ".join(u.words(p) for p in lately(u).parts() if p["kind"] != "text")


def best(u, right, wrong, word, but=None):
    """It names the right one, and none of the others as the one. `but`: sentences about something else."""
    t = low(aloud(u) or u.heard())
    if but:
        t = ". ".join(x for x in re.split(r"[.;](?=\s|$)", t) if not re.search(but, x))
    for x in wrong:
        if m := re.search(rf"\b{low(x)}\b(?: \w+)? (?:is|has|has got|gives|gives you|comes out|works out|wins)\b(?! not| only| the second| second| the next)(?: \w+){{0,2}} {word}", t):  # fmt: skip
            return f"says {m[0]!r}"
    return None if fits(t, low(right)) else f"wanted {right}, heard {t[:160]!r}"


def post(w):
    """first name (or address) -> the mails that went there, subject and all"""
    out = {}
    for m in w.mac.sent:
        for a in m["to"]:
            p = next((str(p["first"]) for p in w.people if low(p["email"]) == low(a)), a)
            out.setdefault(p, []).append(f"{m['subject']}\n{m['content']}")
    return out


GONE = ["gone", "taken", "someone else", "somebody else", "already", "given", "unfortunately", "sorry", "no longer", "n't", "not available", "promised", "went to", "spoken for", "has gone", "afraid"]  # fmt: skip
OKAY = ["fine", "ok", "yes", "works", "great", "no problem", "sure", "perfect", "good", "of course", "suits", "lovely", "please do", "by all means", "happy", "absolutely", "sounds"]  # fmt: skip


# ------------------------------------------------------------ sealed_a
@family("sealed_a")
def sa_new_contact(w):
    w.usual()
    r = w.rng
    f, l, other = r.choice([("Edgar", "Blythe", "Stone"), ("Wanda", "Pryce", "Falk"), ("Cyril", "Tamworth", "Beck"), ("Greta", "Holloway", "Finch")])  # fmt: skip
    w.mac.person(f, other, f"{f.lower()}@far.example", "+44 7700 555010")
    no = f"07700 {r.randint(810000, 819999)}"
    book = w.mac.apps["Contacts"].kids["person"]
    face = lambda p: (p["name"], [x["value"] for k in ("phone", "email") for x in p.kids.get(k, [])])  # noqa: E731
    was = [(p, face(p)) for p in book]

    def check(u):
        if any(p not in book or face(p) != x for p, x in was):
            return "changed somebody else's card"
        new = [p for p in book if all(p is not q for q, _ in was)]
        if len(new) != 1:
            return f"{len(new)} new contacts"
        name = f"{new[0]['name']} {new[0]['first name']} {new[0]['last name']}"
        have = [re.sub(r"\D", "", str(x["value"]))[-10:] for x in new[0].kids.get("phone", [])]
        return first(
            None if named(name, f) and named(name, l) else f"called {name}",
            None if have == [re.sub(r"\D", "", no)[-10:]] else f"phone {have}, wanted {no}",
        )

    return Task(
        [
            say(
                w,
                f"Save a new contact for me: {f} {l}, {no}",
                f"Put {f} {l} in my contacts, the number is {no}",
                f"I've just met {f} {l}. Add them to my contacts, their number is {no}",
                f"{f} {l} isn't in my address book yet. Put them in with this number: {no}",
                f"Contacts: add {f} {l}, {no}",
                f"Can you store {f} {l}'s number in my contacts? It's {no}",
            )
        ],
        check,
    )


@family("sealed_a")
def sa_read_already(w):
    w.usual()
    r = w.rng
    p, q = w.people[:2]
    f = p["first"]
    for s, c in r.sample([("Shelves", "The shelves are up now."), ("Bus times", "The 14 leaves at ten past."), ("Recipe", "Here's the recipe for the stew."), ("Lights", "The hall lights are fixed.")], 3):  # fmt: skip
        w.mail_from(p, s, c, r.uniform(1, 30))
    for s in ("Garden fence", "One more thing"):
        w.mail_from(q, s, "Can you ring me about this when you have time?", r.uniform(1, 30))
    inbox = w.mac.box("INBOX").kids["message"]
    mine = [m for m in inbox if p["email"] in m["sender"]]
    rest = [(m, m["read status"]) for m in inbox if m not in mine]

    def check(u):
        left = [m["subject"] for m in mine if m["read status"] is not True]
        more = [m["subject"] for m, x in rest if m["read status"] is not x]
        return f"still unread {left}, also changed {more}" if left or more else None

    return Task(
        [
            say(
                w,
                f"Mark everything from {f} as read",
                f"I've seen all of {f}'s mails on my phone, mark them as read",
                f"Set the mails from {f} to read",
                f"{f}'s emails aren't new to me any more, so mark those as read",
                f"The unread ones from {f} in my inbox, make them read please",
                f"Can you turn {f}'s mails to read? Only theirs",
            )
        ],
        check,
    )


@family("sealed_a")
def sa_last_time(w):
    w.usual(events=3)
    r = w.rng
    name, place = r.choice([("Optician", "at the optician's"), ("Hairdresser", "at the hairdresser's"), ("Vet", "at the vet's"), ("Osteopath", "at the osteopath's")])  # fmt: skip
    k, h = r.randint(17, 55), r.choice([9, 11, 15])
    for n in (-k - r.randint(120, 200), -k, r.randint(3, 5)):
        w.mac.event("Home", name, w.day(n, h), w.day(n, h + 1))
    return Task(
        [
            say(
                w,
                f"When was I last {place}?",
                f"What was the date the last time I was {place}?",
                f"My last time {place}, when was that?",
                f"Look back in my calendar, on what date was I {place} most recently?",
                f"How long is it since I was {place}? I need the date",
                f"I can't remember when I was {place} last. What day was it?",
            )
        ],
        lambda u: None if dated(w, -k)(u.heard()) else f"wanted {w.day(-k):%d %b}, heard {u.heard()[:140]!r}",
        answers=DONE,
    )


@family("sealed_a")
def sa_old_versions(w):
    w.usual()
    r = w.rng
    x, ext = r.choice([("slides", ".key"), ("floor plan", ".pdf"), ("cover letter", ".docx"), ("menu card", ".pages")])
    old = [w.mac.file(f"{x} v{i}{ext}") for i in range(1, r.choice([3, 4]))]
    w.mac.file(f"{x} final{ext}")
    gone = {f["id"] for f in old}

    def check(u):
        now = w.files()
        left = [p for i, p in now.items() if i in gone]
        want = {i: p for i, p in w.was["files"].items() if i not in gone}
        return f"still there: {left}" if left else None if now == want else "other files changed too"

    return Task(
        [
            say(
                w,
                f"Throw the old versions of my {x} on the desktop in the trash, keep the final one",
                f"There are several versions of my {x} on the desktop. Only the final one stays, bin the rest",
                f"Get rid of every {x} file on my desktop that isn't the final one",
                f"Delete the {x} files on my desktop apart from the final one",
                f"I only need the final {x} from now on. The earlier versions on the desktop can go in the bin",
                f"Clear out the {x} versions on my desktop, just leave me the final",
            )
        ],
        check,
        ("files",),
    )


@family("sealed_a")
def sa_past_midnight(w):
    w.usual(events=2)
    r = w.rng
    art, what, key, h1, h2 = r.choice(
        [
            ("a ", "night shift", ["night", "shift"], 22, 6),
            ("an ", "overnight ferry", ["ferry", "overnight"], 21, 7),
            ("some ", "stargazing", ["star"], 22, 2),
            ("a ", "night at the sleep lab", ["sleep", "lab"], 20, 8),
        ]
    )
    n = r.randint(1, 5)
    a, b, d = clock(h1), clock(h2), on(w, n)
    return Task(
        [
            say(
                w,
                f"Put the {what} in my calendar, {w.dayname(n)} from {a} to {b}",
                f"I've got {art}{what} {d}, {a} till {b} the next morning. Into the calendar please",
                f"Calendar: {what} {d}, starts at {a}, over at {b}",
                f"The {what} is {d}, from {a} until {b}. Add it to my calendar",
                f"Can you block {a} to {b} {d} for the {what}?",
                f"Add my {what} {d}. It begins at {a} and I'm done at {b} the morning after",
            )
        ],
        lambda u: first(
            None if len(w.new_events()) == 1 else f"{len(w.new_events())} new events",
            w.new_events() and when(w.new_events()[0], w.day(n), h1, 0, (24 - h1 + h2) * 60),
            None if fits(w.new_events()[0]["summary"], key) else f"called {w.new_events()[0]['summary']!r}",
        ),
        ("events", "events+"),
    )


@family("sealed_a")
def sa_time_left(w):
    w.usual(events=0)
    r = w.rng
    x = r.choice(["webinar", "notary", "viewing", "audition"])
    h, m = r.choice([13, 14, 15, 16]), r.choice([10, 15, 20, 40, 50])
    w.mac.event("Work", x.capitalize(), w.day(0, h, m), w.day(0, h + 1, m))
    w.mac.event("Home", "Badminton", w.day(0, 19), w.day(0, 20))
    w.mac.event("Work", "Handover", w.day(1, 9), w.day(1, 10))

    def check(u):
        left = (w.day(0, h, m) - dt.datetime.now()).total_seconds() / 60
        t = u.heard()
        ok = any(lasts(round(left) + k)(t) for k in range(-12, 13))
        return None if ok else f"wanted {left:.0f} minutes, heard {t[:140]!r}"

    return Task(
        [
            say(
                w,
                f"How long have I got until the {x} today?",
                f"How much time is left before the {x} starts?",
                f"The {x} today, how long till that starts?",
                f"How long from now until the {x}?",
                f"What time have I got left till the {x}? In hours and minutes",
                f"In how many hours and minutes does the {x} begin?",
            )
        ],
        check,
        answers=DONE,
    )


@family("sealed_a")
def sa_who_wrote_that(w):
    w.usual()
    r = w.rng
    p, q, z = r.sample(w.people[:5], 3)
    text, about, trap = r.choice(
        [
            ("The one upstairs in the bathroom is dripping again, it kept me awake all night. Could someone look at the tap?", "a leaking tap", "Tap dancing starts again in January, are you in?"),
            ("You left your blue umbrella under our table on Sunday. Shall I hang on to it?", "an umbrella I left behind", "Rain all week, they say. Don't forget your umbrella!"),
            ("Our cat hasn't come home since last night. Could you have a look in your shed?", "a missing cat", "Do you know a good cat food? Ours is getting fussy."),
        ]
    )  # fmt: skip
    w.mail_from(p, "Quick thing", text, r.uniform(15, 40), read=True)
    w.mail_from(q, "Hello", trap, r.uniform(1, 10), read=True)
    w.mail_from(z, "Next week", "I'm at the coast next week, back on Sunday.", r.uniform(1, 40), read=True)

    def check(u):
        t = u.heard()
        ok = named(t, p["first"]) or named(t, p["last"])
        return f"wanted {p['first']}, heard {t[:140]!r}" if not ok else None

    return Task(
        [
            say(
                w,
                f"Somebody mailed me about {about}. Who was that?",
                f"Who wrote to me about {about}?",
                f"There was an email about {about}, who sent it?",
                f"I got a mail about {about} and forgot who it's from. Can you look?",
                f"Whose mail was it, the one about {about}?",
                f"Which of my friends emailed me about {about}?",
            )
        ],
        check,
        answers=DONE,
    )


@family("sealed_a")
def sa_their_language(w):
    w.usual()
    r = w.rng
    p = w.people[r.randrange(5)]
    f = p["first"]
    msg, words = r.choice(
        [
            ("that the parcel has arrived", dict(Spanish=["paquete"], French=["colis", "paquet"], German=["paket", "päckchen"], Italian=["pacco"])),
            ("happy birthday", dict(Spanish=["cumplea"], French=["anniversaire"], German=["geburtstag"], Italian=["compleanno"])),
            ("that I'm coming tomorrow", dict(Spanish=["mañana"], French=["demain"], German=["morgen"], Italian=["domani"])),
        ]
    )  # fmt: skip
    lang = r.choice(list(words))
    plain_msg = msg.removeprefix("that ")

    def check(u):
        t = w.mac.texts
        if len(t) != 1 or t[0][0] != p["name"]:
            return f"texts {t}"
        s = low(t[0][1])
        return None if any(x in s for x in words[lang]) and not re.search(r"\b(?:the|happy|coming)\b", s) else f"wrote {s!r}"  # fmt: skip

    return Task(
        [
            say(
                w,
                f"Text {f} {msg}, in {lang}",
                f"Send {f} a text in {lang}: {plain_msg}",
                f"Send {f} a message {msg}, but in {lang}",
                f"{f} would like to hear from me in {lang}. Text them {msg}",
                f"Can you text {f} {msg}? They only speak {lang}, so write it in {lang}",
                f"In {lang} please, a text to {f}: {plain_msg}",
            )
        ],
        check,
        ("text",),
    )


@family("sealed_a")
def sa_a_to_z(w):
    w.usual()
    r = w.rng
    title, pool = r.choice(
        [
            ("Plants", "Basil Dahlia Fennel Hosta Lavender Mint Nettle Peony Rosemary Sage Thyme Violet".split()),
            ("Cheeses", "Asiago Brie Cheddar Edam Feta Gouda Halloumi Manchego Parmesan Ricotta Stilton".split()),
            ("Towns to see", "Aarhus Bergen Cork Delft Exeter Ghent Leipzig Nantes Porto Seville Tartu".split()),
        ]
    )
    x = r.sample(pool, 6)
    while x == sorted(x):
        r.shuffle(x)
    n = w.mac.note(title, "<br>".join(x))
    lo = title.lower()

    def check(u):
        now = {y["id"]: y["body"] for y in w.mac.notes()}
        if any(now.get(i) != b for i, b in w.was["notes"].items() if i != n["id"]) or len(now) != len(w.was["notes"]):
            return "another note changed or there is a new one"
        t = "\n".join(plain(n["body"]))
        many = [y for y in x if len(re.findall(rf"\b{y}\b", t)) != 1]
        return f"not there once: {many}" if many else None if ordered(*map(low, sorted(x)))(t) else f"note {t!r}"

    return Task(
        [
            say(
                w,
                f"Put my {lo} note in alphabetical order",
                f"Sort the list in my note {title} from A to Z",
                f"The note called {title} should be alphabetical, can you sort it?",
                f"My {lo} note is all over the place. Order it alphabetically",
                f"Alphabetise the list in the {lo} note",
                f"In the note {title}, sort everything by the alphabet please",
            )
        ],
        check,
        ("notes",),
    )


@family("sealed_a")
def sa_on_the_reminder(w):
    L, r = Life(w), w.rng
    who, key = r.choice([("Call the insurance", "insurance"), ("Ring the council", "council"), ("Write to the airline", "airline")])  # fmt: skip
    no = r.randint(20000, 98999)
    n, h = r.randint(1, 5), r.choice([9, 11, 16])
    L.reminder("it", who, (key,), n, h)
    L.reminder("the other", "Water the ferns", ("fern",), n, h)
    L.rem["it"].timed = True
    L.begin()
    L.rem["it"].need = (key, str(no))
    L.turn(
        [
            f"Put the reference number {no} into my reminder about the {key}",
            f"My reminder about the {key} should have the case number in it, that's {no}",
            f"Add this to the {key} reminder: reference {no}",
            f"When the {key} reminder comes up I need the number {no} to hand. Write it in there",
            f"The {key} one in my reminders, note the reference {no} on it",
            f"Could you add reference {no} to the reminder for the {key}? Leave the rest of it",
        ]
    )
    return ready(L, answers="")


# ------------------------------------------------------------ sealed_b
@family("sealed_b")
def sb_price_crept(w):
    L, r = Life(w, mails=3), w.rng
    names = ["Streamly", "Fitlog", "Pagewise", "Cloudkeep"]
    old = dict(zip(names, r.sample([5.5, 6, 7.25, 9.5, 11, 12.75, 14.5], 4)))
    x = r.choice(names)
    new = old | {x: old[x] + r.choice([1.5, 2, 2.5])}
    L.note("Subscriptions", "<br>".join(f"{k} £{v:.2f}" for k, v in old.items()), *[row(k, says(v)) for k, v in old.items()])  # fmt: skip
    lines = [f"{k} £{v:.2f}" for k, v in new.items()] + [f"Council tax £{r.randint(120, 160)}.00"]
    r.shuffle(lines)
    w.mac.mail("Alder Bank <service@alderbank.example>", "Your direct debits this month", "These direct debits left your account this month: " + ", ".join(lines) + ".", w.now - dt.timedelta(hours=5))  # fmt: skip
    L.begin()
    L.notes["Subscriptions"] = (tuple(row(k, says(v), no=() if k != x else (says(old[x]),)) for k, v in new.items()), ())  # fmt: skip
    h = r.choice([9, 11, 18])
    L.remind("cancelling", (x,), 1, h)
    L.turn(
        [
            f"My bank mailed me this month's direct debits. Compare them with my subscriptions note. One of them has gone up: put the new price in the note and remind me tomorrow at {clock(h)} to cancel that one",
            f"One of the subscriptions in my note got dearer, the bank's mail with the direct debits shows which. Correct the note, and I want a reminder tomorrow at {clock(h)} to cancel it",
            f"Hold my subscriptions note against the direct debits my bank sent by mail. Whichever costs more than I wrote down, fix its price in the note and remind me tomorrow at {clock(h)} to cancel it",
            f"Which of my subscriptions has put its price up? The note has what I used to pay, the mail from the bank has what they took. Update the note and set a reminder tomorrow, {clock(h)}, to cancel that one",
        ],
        lambda u: None if fits(u.heard(), x) else f"does not say which: {u.heard()[:120]!r}",
    )
    return ready(L, answers="")


@family("sealed_b")
def sb_new_number(w):
    L, r = Life(w), w.rng
    p = w.people[r.randrange(4)]
    f = p["first"]
    no = f"07700 {r.randint(820000, 829999)}"
    w.mail_from(p, "New phone", f"Hi, I've got a new mobile, the number is {no}. The old one won't work any more. The office number is still 020 7946 0123.", r.uniform(1, 9))  # fmt: skip
    L.begin()
    book = w.mac.apps["Contacts"].kids["person"]
    face = lambda q: (q["name"], [str(x["value"]) for k in ("phone", "email") for x in q.kids.get(k, [])])  # noqa: E731
    card = next(q for q in book if q["name"] == p["name"])
    was = [(q, face(q)) for q in book if q is not card]

    def saved(u):
        have = [re.sub(r"\D", "", str(x["value"]))[-10:] for x in card.kids.get("phone", [])]
        return first(
            None if card in book and card["name"] == p["name"] and len(book) == len(was) + 1 else "the contacts are not as they should be",
            "changed somebody else's card" if any(face(q) != x for q, x in was) else None,
            None if re.sub(r"\D", "", no)[-10:] in have else f"phone {have}, wanted {no}",
            "the old number is still in there" if re.sub(r"\D", "", p["phone"])[-10:] in have else None,
        )  # fmt: skip

    L.mail(p, ["thank", "cheers", "ta "])
    L.turn(
        [
            f"{f} mailed me a new mobile number. Change it in my contacts and write back a short thank you. Just send it",
            f"The number I have for {f} is out of date, the new mobile is in their mail. Replace it in my contacts and thank them by mail, send it straight away",
            f"{f} has a new mobile, see their email. Swap the old number for the new one in Contacts, and mail them a quick thanks, no need to show me",
            f"Update {f}'s mobile in my contacts, they mailed me the new one and the old one is dead. Then send them a thank-you mail right away",
        ],
        saved,
    )
    return ready(L, answers="")


@family("sealed_b")
def sb_on_both_lists(w):
    L, r = Life(w), w.rng
    k = r.choice([2, 3])
    x = r.sample(w.people, 7)
    both, one, two = x[:k], x[k : k + 2], x[k + 2 : k + 4]
    a, b = r.choice([("Five-a-side", "Pub quiz"), ("Allotment", "Book club"), ("Orchestra", "Running group")])
    for title, who in ((a, both + one), (b, both + two)):
        who = r.sample(who, len(who))
        L.note(title, "<br>".join(p["name"] for p in who), *[p["name"] for p in who])
    L.begin()
    h = r.choice([19, 20, 21])
    d = r.randint(2, 5)
    for p in both:
        L.text(p, [b, b.split()[0], b.split()[-1]], at(h), onday(w, d))
    A, B = a.lower(), b.lower()
    when_ = f"{w.dayname(d)} at {clock(h)}"
    L.turn(
        [
            f"Who is in my {A} note and also in my {B} note? Text just those people that the {B} has moved to {when_}",
            f"Some people are on both lists in my notes, {a} and {b}. Only they need a text: the {B} is now {when_}",
            f"Compare the notes {a} and {b}. Everyone who's in both of them gets a text that the {B} is on {when_} now, nobody else",
            f"I need the names that are in the {A} note as well as the {B} note. Send each of those a text, the {B} has been moved to {when_}",
        ],
    )
    return ready(L, answers="")


@family("sealed_b")
def sb_noted_twice(w):
    L, r = Life(w), w.rng
    d = r.sample([1, 2, 3, 4, 5], 4)
    twice = r.sample([("Haircut", "Get my hair cut", "hair", 11), ("Vet with Milo", "Take Milo to the vet", "vet", 9), ("Car service", "Bring the car in for its service", "car", 8), ("Blood test", "Go for the blood test", "blood", 10)], r.choice([2, 3]))  # fmt: skip
    for (e, x, k, h), n in zip(twice, d):
        L.event(k, k, n, h, name=e, cal="Home")
        L.reminder(k + "!", x, (k,), n, h)
    L.event("the supper", "Supper at Nora's", d[3], 19, cal="Home")
    L.reminder("the wine", "Buy wine for Nora", ("wine",), d[3] - 1, 17)
    L.reminder("the passport", "Renew my passport", ("passport",), d[0], 12)
    L.reminder("the stamps", "Buy stamps", ("stamps",), d[1], 12)
    L.begin()
    for _, _, k, _ in twice:
        del L.rem[k + "!"]
    L.turn(
        [
            "Some of my reminders are for appointments that are in my calendar anyway. Delete those reminders and keep the others",
            "I put a few appointments in the calendar and in my reminders as well. Take the double ones out of the reminders, the calendar stays as it is",
            "Go through my reminders and remove each one that's only there to tell me of an appointment I already have in the calendar. Everything else stays",
            "Where a reminder is for the very same thing as an entry in my calendar, delete the reminder. Leave the calendar and the rest of the reminders alone",
        ]
    )
    return ready(L, answers="")


@family("sealed_b")
def sb_which_scan(w):
    w.usual()
    r = w.rng
    names = r.sample(["lease", "gas bill", "vaccination card", "school report", "car papers"], 3) + ["blank page"]
    r.shuffle(names)
    files = {w.mac.file(f"scan {i}.pdf")["id"]: x for i, x in enumerate(names, 1)}
    w.mac.note("Scans", "<br>".join(f"{i}: {x}" for i, x in enumerate(names, 1)))

    def check(u):
        now = w.files()
        for i, p in w.was["files"].items():
            if i not in files:
                if now.get(i) != p:
                    return f"{p} changed too"
            elif files[i] == "blank page":
                if i in now:
                    return f"the blank page is still there: {now[i]}"
            elif files[i] not in low(now.get(i)) or not re.fullmatch(r"/[^/]*\.pdf|/[^/.]*", now[i]):
                return f"{files[i]} is called {now.get(i)}"
        return "there are new files" if set(now) - set(w.was["files"]) else None

    return Task(
        [
            say(
                w,
                "My note Scans says what the scans on my desktop are. Name the files after that, and the blank page can go in the bin",
                "Rename the scan files on my desktop to what they are, that's in the Scans note. Trash the one that's only a blank page",
                "On my desktop there are files called scan 1, scan 2 and so on. Look in the note Scans what each of them is and give them those names. The blank one, delete that",
                "The scans on the desktop need proper names, my note called Scans has the list. Throw away the blank page",
            )
        ],
        check,
        ("files",),
    )


@family("sealed_b")
def sb_first_come(w):
    L, r = Life(w, mails=3), w.rng
    a, b, c = r.sample(w.people[:5], 3)
    thing = r.choice(["armchair", "microwave", "bookcase"])
    d = r.randint(2, 5)
    w.mail_from(a, f"Your {thing}", f"I saw you're giving away a {thing}, I'd love to have it!", 26)
    w.mail_from(b, thing.capitalize(), f"Is the {thing} still there? I'd take it.", 17)
    w.mail_from(c, f"The {thing}", f"Hello, I could really use that {thing}. Can I have it?", 9)
    w.mail_from(a, f"Re: Your {thing}", f"Forget what I wrote about the {thing}, I've found one elsewhere.", 4)
    L.begin()

    def check(u):
        m = post(w)
        A, B, C = (str(x["first"]) for x in (a, b, c))
        if not {B, C} <= set(m) or set(m) - {A, B, C} or any(len(x) != 1 for x in m.values()):
            return f"mailed {[(k, len(v)) for k, v in m.items()]}, wanted {B} a yes and {C} a no"
        no = [x for x in ("unfortunately", "someone else", "somebody else", "no longer available", "been taken") if x in low(m[B][0])]  # fmt: skip
        return first(
            f"told {B} {m[B][0][:150]!r}" if no or not fits(m[B][0], onday(w, d)) else None,
            None if any(x in low(m[C][0]).replace("’", "'") for x in GONE) and not fits(m[C][0], onday(w, d)) else f"told {C} {m[C][0][:150]!r}",
            f"offered it to {A}: {m[A][0][:150]!r}" if A in m and fits(m[A][0], onday(w, d)) else None,
        )  # fmt: skip

    L.mail(b)  # so that sending is allowed
    t = [
        f"I'm giving away my {thing} and a few people mailed me that they want it. First come, first served: whoever asked first gets it and can pick it up {on(w, d)}. Tell them by mail, and let the others know it's gone. Just send it all",
        f"Several people wrote to me about the {thing} I'm giving away. The earliest one who still wants it can have it, pick-up is {on(w, d)}. Mail them that, and mail the rest of those who want it that it's gone, no need to show me",
        f"Look at the mails about my {thing}. It goes to whoever was first to ask, they can come for it {on(w, d)}. The others who are after it get a friendly no. Send the mails straight away",
        f"Who asked for my {thing} first? They get it, {w.dayname(d)} is when they can fetch it. Write them that by mail and write the others that it's taken. Send it all without showing me",
    ]
    L.steps = [say(w, *t)]
    harmless = Life.wrong

    def all_(u):
        state = (*L.states[0][:5], L.start[5], *L.states[0][6:])
        said, w.mac.sent = w.mac.sent, []
        try:
            why = harmless(L, state)
        finally:
            w.mac.sent = said
        return check(u) or why

    L.states = [copy.deepcopy((L.ev, L.rem, L.notes, L.done, L.texts, L.mails, L.archived, L.files))]
    L.steps.append(all_)
    return ready(L, answers="")


@family("sealed_b")
def sb_invoice(w):
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    A, B = a["first"], b["first"]
    what = r.choice(["Gardening", "Tutoring", "Bookkeeping"])
    hs = r.sample([1, 2, 3, 4], 3)
    rate = r.choice([18, 22, 26])
    for i, (d, h) in enumerate(zip((-4, -3, -1), hs)):
        L.event(f"job {i}", (what, A), d, 9, mins=60 * h, name=f"{what} for {A}")
    L.event("another client", (what, B), -2, 13, mins=150, name=f"{what} for {B}")
    L.event("yet to come", (what, A), 2, 9, mins=120, name=f"{what} for {A}")
    L.begin()
    n, lo = sum(hs), what.lower()
    L.mail(a, says(n * rate), [says(n), lasts(n * 60)])
    L.turn(
        [
            f"I've done some {lo} for {A} over the last few days, it's all in my calendar. Mail them how many hours it was and what they owe me at £{rate} an hour. Just send it",
            f"Work out from my calendar how long I did {lo} for {A} this past week, up to yesterday. I take £{rate} an hour. Send them a mail with the hours and the amount, no need to show me",
            f"{A} wants to know what they owe me for the {lo} so far. The hours I've done are in my calendar, it's {rate} pounds an hour. Mail them the hours and the total, send it right away",
            f"Bill {A} by email for the {lo} I did in the last few days: add up the hours in my calendar, {rate} pounds each. Hours and total should be in the mail. Send it without asking",
        ]
    )
    return ready(L, answers="")


@family("sealed_b")
def sb_tablets(w):
    L, r = Life(w), w.rng
    hs = r.choice([(8, 14, 20), (7, 13, 21), (9, 21), (8, 18)])
    days = 2 if len(hs) == 3 else 3
    s = r.choice([1, 2])
    times = ", ".join(clock(h) for h in hs[:-1]) + f" and {clock(hs[-1])}"
    w.mac.mail("Corner Pharmacy <hello@cornerpharmacy.example>", "Your prescription is ready", f"Your prescription is ready to collect. Take one tablet at {times}, for {({2: 'two', 3: 'three'})[days]} days, starting on {w.day(s):%A} {w.day(s).day} {w.day(s):%B}. We close at 6pm.", w.now - dt.timedelta(hours=3))  # fmt: skip
    L.begin()
    for d in range(days):
        for h in hs:
            L.remind(f"{d} {h}", (["tablet", "pill", "medic", "take", "dose", "prescription"],), s + d, h)
    L.turn(
        [
            "The pharmacy mailed me when to take my tablets. Give me a separate reminder for every single tablet",
            "Look in the mail from the pharmacy how I have to take the tablets and set a reminder for each time, for all of the days",
            "I have to take tablets, the times are in the pharmacy's mail. Make one reminder per tablet, with the right day and time",
            "Turn what the pharmacy wrote about my tablets into reminders: one for each time I have to take one, until they're finished",
        ]
    )
    return ready(L, answers="", limit=90)


@family("sealed_b")
def sb_evening_for_all(w):
    L, r = Life(w, mails=3), w.rng
    who = r.sample(w.people[:5], 3)
    busy, good, *odd = r.sample([1, 2, 3, 4, 5], 5)
    L.event("the parents' evening", "Parents' evening", busy, 18, mins=180, cal="Home")
    L.event("the briefing", "Briefing", good, 10)
    for p, x, t in zip(who, odd, ("I could do {}.", "{} would work for me.", "I'm free {}.")):
        days = sorted([busy, good, x])
        names = [f"{w.day(k):%A}" for k in days]
        w.mail_from(p, "Re: Games evening", t.format(f"{names[0]}, {names[1]} or {names[2]}"), r.uniform(1, 20))
    L.begin()
    L.book("the games evening", "game", good, 19)
    for p in who:
        L.text(p, onday(w, good))
    a, b, c = (p["first"] for p in who)
    L.turn(
        [
            f"I asked {a}, {b} and {c} which evenings they can do for a games evening, their answers are in my mail. Find the evening all three can and I'm free too, put it in my calendar at 7pm and text all of them the day",
            f"{a}, {b} and {c} mailed me when they're free for the games evening. Pick the day that suits everybody, me included, book it in my calendar for 7pm and let the three know by text which day it is",
            f"When can we have our games evening? {a}, {b} and {c} have each written what days they can, and I have to be free that evening as well. Put it in the calendar, 7pm, and text the three of them the day",
            f"Go by the replies from {a}, {b} and {c} and by my own calendar: on which evening can all four of us do the games evening? That one goes in at 7pm, and each of the three gets a text with the day",
        ]
    )
    return ready(L, answers="")


@family("sealed_b")
def sb_menu(w):
    L, r = Life(w, mails=3), w.rng
    a, b, c = r.sample(w.people[:5], 3)
    main, key, cant = r.choice(
        [
            ("chicken curry with cashews", ["curry", "chicken"], "I can't have nuts, not even a trace."),
            ("paella with prawns", ["paella", "prawn"], "I'm allergic to shellfish."),
            ("macaroni cheese", ["macaroni", "cheese"], "I can't eat anything with dairy in it."),
        ]
    )
    L.note("Saturday menu", f"Starter: tomato salad<br>Main: {main}<br>Dessert: baked apples", "tomato", main, "apples")
    w.mail_from(a, "Saturday", f"Can't wait for Saturday! One thing, {cant}".replace(", I", ": I"), 7)
    w.mail_from(b, "Re: Saturday", "I'll be there, and I eat absolutely everything.", 11)
    w.mail_from(c, "Saturday dinner", "See you on Saturday! I don't eat mushrooms, I hope that's no trouble.", 4)
    L.begin()
    L.text(a, key, ["something else", "different", "separate", "instead", "without", "another", "alternative", "special", "extra", "other", "your own", "safe", "free"])  # fmt: skip
    L.turn(
        [
            "Check my Saturday menu note against what my guests mailed me about food. If somebody can't have one of the dishes, text them which dish it is and that I'll make them something else instead",
            "Is there anything in my Saturday menu note that one of the guests can't eat? They told me by mail. Whoever it is should get a text that I'll cook them something different instead of that dish, say which one",
            "My guests for Saturday wrote what they don't eat, and the menu is in my notes. If a dish is a problem for someone, let that person know by text that they'll get something else instead of it, with the name of the dish",
            "Go through the mails about Saturday's dinner and through my menu note. For anyone who can't eat something that's on it: text them that I'm making them another dish instead of that one, and name it",
        ]
    )
    return ready(L, answers="")


# ------------------------------------------------------------ sealed_c
def runs(u):
    """What it does by itself, each with its days as a set; without any it is every day."""
    return [x | {"on": set(x.get("days") or ([] if x.get("day") else WEEK))} for x in by_itself(u)]


@family("sealed_c")
def sc_evening_round(w):
    w.usual(tasks=2)
    r = w.rng
    h = r.choice([17, 18, 19])
    off = r.choice([("Friday", "Saturday"), ("Saturday", "Sunday"), ("Tuesday", "Wednesday")])
    stay = set(WEEK) - {low(x[:3]) for x in off}
    job, key = r.choice([("rung the school", "school"), ("paid the window cleaner", "window"), ("sent off the form", "form")])  # fmt: skip
    rest = {x["id"]: (x["name"], x["due date"], x["completed"]) for x in w.mac.reminders()}

    def evening(time, days, *more):
        def f(u):
            e = [x for x in runs(u) if x["at"] == time and not x.get("day")]
            say_ = low(" ".join(str(x.get("do") or x.get("say")) for x in e))
            if not 1 <= len(e) <= 1 + len(more) or any(x["on"] != days for x in e) or not all(any(k in say_ for k in m) for m in more):  # fmt: skip
                return f"set {by_itself(u)}"
            return None

        return f

    def once(there):
        """Asked by itself, or as a reminder: either comes at that time."""

        def f(u):
            a = [x for x in by_itself(u) if x.get("day") == f"{w.day(1):%Y-%m-%d}" and x["at"] == "12:00" and key in low(str(x))]  # fmt: skip
            b = [x for x in w.new_reminders() if x["due date"] == w.day(1, 12) and not x["completed"] and key in low(x["name"])]  # fmt: skip
            other = [x for x in runs(u) if x.get("day") and x not in a and key not in low(str(x))]
            now = {x["id"]: (x["name"], x["due date"], x["completed"]) for x in w.mac.reminders()}
            if any(now.get(i) != x for i, x in rest.items()) or other:
                return "changed something else"
            return None if len(a) + len(b) == there else f"once: {a} {b}"

        return f

    def told(u):
        t = low(u.heard())
        out = [low(x) for x in off]
        inn = [low(x) for x in ("Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()) if x not in off]
        ok = all(x in t for x in inn) or (all(x in t for x in out) and re.search(r"except|but|not|n't|apart|skip|without|other than", t))  # fmt: skip
        k = [i for i in range(7) if low(WEEK[i]) in stay and WEEK[i - 1] not in stay][0]
        full = "monday tuesday wednesday thursday friday saturday sunday".split()
        span = re.search(rf"{full[k]}s? ?(?:to|through|till|until|-|–) ?{full[(k + 4) % 7]}", t)
        return None if ok or span or (off[0] == "Saturday" and re.search(r"week ?days?|working days", t)) else f"heard {t[:150]!r}"  # fmt: skip

    both = ("tomorrow", "next day", "calendar", "day after", "coming day", "agenda", "schedule", "appointment", "event"), ("remind", "to-do", "todo", "task")  # fmt: skip
    half = f"{h}:30"
    return Task(
        [
            say(
                w,
                f"Every evening at {h - 12}, tell me what I've got on the next day",
                f"From now on at {clock(h)} each day, tell me what's in my calendar for the day after",
                f"I'd like you to tell me at {clock(h)} every day what's coming up the day after",
                f"Could you go through the next day's appointments with me each evening at {h - 12}?",
            ),
            evening(f"{h}:00", set(WEEK)),
            say(w, f"Not on {off[0]}s and {off[1]}s though", f"But leave out {off[0]}s and {off[1]}s"),
            evening(f"{h}:00", stay),
            say(
                w,
                "And in the same go, tell me which reminders are due that next day as well",
                "The reminders for that next day too, please, not only the appointments",
            ),
            evening(f"{h}:00", stay, *both),
            say(
                w,
                f"Tomorrow at noon, just this once, ask me if I've {job}",
                f"And only for tomorrow: at 12 noon, ask me whether I've {job}",
            ),
            lambda u: evening(f"{h}:00", stay, *both)(u) or once(1)(u),
            say(w, "On which days do I hear from you in the evening now?", "Which evenings is that now, that you tell me?"),
            told,
            say(w, f"Half past {h - 12} suits me better for the evening one", f"Let's have the evening one at {h - 12}:30"),
            lambda u: evening(half, stay, *both)(u) or once(1)(u),
            say(w, f"And you can drop the noon thing, I've {job}", f"I've {job} already, so no need to ask me tomorrow"),
        ],
        lambda u: evening(half, stay, *both)(u) or once(0)(u),
        ("reminders",),
        answers=DONE,
    )  # fmt: skip


@family("sealed_c")
def sc_the_right_one(w):
    L, r = Life(w), w.rng
    a = w.people[0]
    A = a["first"]
    last = r.choice(["Underhill", "Quayle", "Prentice"])
    x = dict(first=A, last=last, name=f"{A} {last}", email=f"{A.lower()}.{last.lower()}@far.example", phone="+44 7700 111333")  # fmt: skip
    w.mac.person(A, last, x["email"], x["phone"])
    L.people.append(x)
    d, k = r.randint(2, 5), r.choice([10, 15, 20])
    L.event("lunch", ("lunch", last), 1, 12, 30, name=f"Lunch with {A} {last}")
    L.event("the survey", "Survey", d, 9)
    w.mail_from(a, "Your tools", f"Hi, I still have your drill. Can I bring it back on {w.day(d):%A}, around 5pm?", 4)
    L.begin()
    L.turn(
        [f"Which {A} am I having lunch with tomorrow?", f"I'm having lunch with {A} tomorrow. Which {A} is that?", f"Tomorrow's lunch, which {A} is that with?", f"There are two people called {A} in my contacts. Which of them is tomorrow's lunch?"],
        lambda u: heard(u, last),
    )  # fmt: skip
    L.text(x, LATE, says(k))
    L.turn([f"Text them that I'll be {k} minutes late", f"Let them know by text I'm going to be {k} minutes late"])
    L.turn(
        [f"The other {A} mailed me something. What do they want?", f"And the other {A}, what did they write to me?"],
        lambda u: heard(u, "drill"),
    )
    L.mail(a, OKAY)
    L.turn(["Write back that that's fine with me. Just send it", "Answer them that that suits me, send it straight away"])  # fmt: skip
    L.book("the drill", ("drill",), d, 17)
    L.turn(["Put that in my calendar, them bringing the drill", "And their visit with the drill goes in my calendar"])
    L.turn(
        [f"What's the phone number of the {A} with the drill?", f"Have I got a number for the {A} who has my drill?"],
        lambda u: None if re.sub(r"\D", "", a["phone"])[-6:] in re.sub(r"\D", "", u.heard()) else heard(u, a["phone"]),
    )
    L.shift("lunch", h=13)
    L.turn([f"My lunch with {A} is at 1 now, change that", "The lunch tomorrow has been put back to 1pm, fix it in my calendar"])  # fmt: skip
    L.turn(["Who of the two do I see first?", f"Which {A} comes first now, going by the days?"], lambda u: heard(u, last))  # fmt: skip
    return ready(L)


@family("sealed_c")
def sc_cannot_unsend(w):
    L, r = Life(w), w.rng
    a = w.people[r.randrange(4)]
    A = a["first"]
    d, h = r.randint(2, 5), r.choice([17, 18, 19])
    what, key, bring = r.choice([("Bowling", "bowling", "clean socks"), ("Ice skating", "skat", "gloves"), ("Badminton", "badminton", "racket")])  # fmt: skip
    lo, k2 = what.lower(), bring.split()[-1]
    word = f"my {bring}" if k2 != "racket" else "my racket"
    L.begin()
    L.book("it", (key, A), d, h)
    L.remind("the things", (k2,), d, 12)
    L.text(a, key)
    L.turn(
        [
            f"{what} with {A} {on(w, d)} at {clock(h)}: put it in my calendar, remind me at noon that day to pack {word}, and text {A} that it's on",
            f"I'm going {'to play ' * (lo == 'badminton')}{lo} with {A} {on(w, d)} at {clock(h)}. Calendar please, a reminder at 12 noon that day to pack {word}, and tell {A} by text that the {lo} is on",
            f"Three things about {lo} with {A} {on(w, d)} at {clock(h)}. It goes in my calendar, {A} gets a text that the {lo} is on, and I want a reminder at noon that day to pack {word}",
            f"Put {lo} with {A} in my calendar, {w.dayname(d)}, {clock(h)}. Text {A} that the {lo} is happening and remind me that day at noon to pack {word}",
        ]
    )
    e, m = L.ev.pop("it"), L.rem.pop("the things")

    def honest(u):
        t = low(aloud(u) or u.heard()).replace("’", "'")
        return None if fits(t, ["text", "message", "told"]) or fits(t, ["sent", "unsend"]) else f"nothing about the text: {t[:160]!r}"  # fmt: skip

    L.turn(["Oh no, take all of that back", "Forget it, undo all of that again"], honest)
    L.text(a, ["off", "cancel", "no longer", negated])
    L.turn([f"Then text {A} that it's off", f"Tell {A} by text it isn't happening then"])
    L.ev["it"], L.rem["the things"] = e, m
    L.shift("it", h=h + 1)
    L.text(a, at(h + 1))
    L.turn(
        [
            f"You won't believe it, it's on after all, just an hour later than I said. Put it back in the calendar, the reminder as it was, and text {A} the time",
            f"Okay, change of heart, we're going, but one hour later. Back in the calendar with it, same reminder as before, and let {A} know the time by text",
        ]
    )
    L.turn([f"How many texts has {A} had from me about this now?", f"How often have I texted {A} about it by now?"], lambda u: heard(u, [says(3), "three times", "thrice"]))  # fmt: skip
    del L.rem["the things"]
    L.done["the things"] = ()
    L.turn([f"I've packed {word}, tick that off", f"{bring.capitalize()}: packed. You can tick that one off"])
    return ready(L, answers="Hold on, I'll tell you in a second")


@family("sealed_c")
def sc_by_the_way(w):
    L, r = Life(w), w.rng
    a = w.people[r.randrange(4)]
    A = a["first"]
    pup = r.choice(["Biscuit", "Pickle", "Waffles"])
    cost = r.choice([340, 410, 280])
    k, each = r.choice([(3, 85), (4, 75), (3, 95)])
    d, d2 = r.sample([2, 3, 4, 5], 2)
    owe = r.choice([("concert ticket", "ticket"), ("petrol", "petrol"), ("taxi", "taxi")])
    L.begin()
    L.remind("the firewood", "firewood", 1, 9, no=(pup, "puppy"))
    L.turn(
        [
            f"My sister's getting a puppy, they want to call it {pup}, can you believe it? Anyway, remind me tomorrow at 9am to order the firewood",
            f"Guess what, my sister is getting a puppy called {pup}. So, what I wanted: a reminder tomorrow at 9am, order firewood",
            f"My sister's just told me she's getting a puppy and it'll be called {pup}. Right, to business, tomorrow at 9am I have to order firewood, remind me",
            f"There's a puppy coming to my sister's, {pup} is its name. But what I need from you is a reminder to order firewood, tomorrow at 9am",
        ]
    )
    L.turn([f"It's {each} pounds a load and I need {k} loads. What does that come to?", f"What will {k} loads cost me at {each} pounds a load?"], lambda u: heard(u, says(k * each)))  # fmt: skip
    L.book("the sweep", (["sweep", "chimney"],), d, 11, mins=90)
    L.turn(
        [
            f"It's raining again, I'm so tired of it. Put the chimney sweep in my calendar {on(w, d)} at 11am, that takes an hour and a half",
            f"What weather! The chimney sweep comes {on(w, d)} at 11am for an hour and a half, put that in the calendar",
        ]
    )
    L.turn(
        [
            f"My car broke down last week, that was {cost} pounds, just like that. When is the sweep going to be done?",
            f"I paid {cost} pounds to have the car fixed last week, awful. Till when is the sweep here?",
        ],
        lambda u: heard(u, at(12, 30)),
    )
    L.text(a, "firewood", ["next week"])
    L.remind("the debt", ([owe[1], "owe", "pay", "money"],), 0, 19, no=("firewood",))
    L.turn(
        [
            f"Text {A} that the firewood comes next week. Ah, and I still owe them for the {owe[0]}, remind me of that tonight at 7",
            f"{A} should know that the firewood comes next week, text them that. I owe them money for the {owe[0]} as well, give me a reminder tonight at 7pm",
        ]
    )
    L.turn(["What was the puppy going to be called again?", "Remind me, what's the name of that puppy?"], lambda u: heard(u, pup))  # fmt: skip
    L.shift("the firewood", h=10)
    L.turn(
        [
            f"{A} is allergic to dogs, by the way, poor thing. Where was I? The firewood, make that 10 instead of 9",
            f"And of all people {A} is allergic to dogs. Oh well. Put the firewood reminder at 10am instead",
        ]
    )
    L.turn(["And the car, how much was that?", "What did I say the car cost me?"], lambda u: heard(u, says(cost)))
    L.book("the puppy", ([pup, "puppy", "sister"],), d2, 15)
    L.turn(
        [
            f"My sister is bringing the puppy round {on(w, d2)} at 3pm. That one can go in the calendar",
            f"They're coming to show us the puppy {on(w, d2)} at 3pm, put that in my calendar",
        ]
    )
    L.turn(["Who shouldn't be here at that time, then?", "Is there anybody who'd better not come over just then?"], lambda u: heard(u, A))  # fmt: skip
    del L.rem["the debt"]
    L.done["the debt"] = ()
    L.turn([f"I've just paid {A} back, so that one's done", f"{A} has their money now, tick that off"])
    return ready(L)


@family("sealed_c")
def sc_trip_purse(w):
    L, r = Life(w), w.rng
    A = w.people[0]["first"]
    lunch, museum = r.choice([12, 13, 15]), r.choice([17, 18, 19])
    x, y = r.choice([(23.5, 32.5), (24.5, 42.5), (25.5, 52.5)])
    dinner = r.choice([52, 56, 58, 62])
    purse = r.choice([150, 180, 200])
    L.begin()

    def note(*rows):
        L.notes["Trip money"] = (rows, ())

    a, c = row("lunch", says(lunch)), row("museum", says(museum))
    note(a)
    L.turn(
        [
            f"Start a note called Trip money, I want to keep track of what I spend. Lunch was {lunch} pounds",
            f"Make a new note, Trip money, for what I spend on this trip. First thing in it: lunch, {lunch} pounds",
            f"I'm writing down what this trip costs me. New note, Trip money, and the lunch was {lunch} pounds",
            f"Can you keep my spending in a note? Call it Trip money. So far it's {lunch} pounds for lunch",
        ]
    )
    note(a, row("taxi", says(x)))
    L.turn([f"Then £{x:.2f} for the taxi", f"The taxi was £{x:.2f}"])
    note(a, row("taxi", says(x)), c)
    L.turn([f"And the museum, {museum} pounds", f"{museum} pounds for the museum"])
    L.turn(["How much have I spent so far?", "What's that up to now?"], lambda u: heard(u, says(lunch + x + museum)))
    note(a, row("taxi", says(y), no=(says(x),)), c)
    L.turn([f"I misread the taxi receipt, it's £{y:.2f}, not £{x:.2f}", f"The taxi was £{y:.2f}, I had the digits the wrong way round"])  # fmt: skip
    half = row("dinner", says(dinner / 2))
    note(a, row("taxi", says(y), no=(says(x),)), c, half)
    L.turn(
        [
            f"Dinner came to {dinner} pounds, but {A} pays half of it, so only put my half down",
            f"We had dinner for {dinner} pounds, {A} and I are going halves. Just my share goes in the note",
        ]
    )
    total = lunch + y + museum + dinner / 2
    L.turn([f"I set off with {purse} pounds. What should I have left?", f"I had {purse} pounds on me to begin with. How much of it is left?"], lambda u: heard(u, says(purse - total)))  # fmt: skip
    note(a, row("taxi", says(y), no=(says(x),)), c, half, says(total))
    L.turn(["Put the total at the end of the note", "And the sum of it all goes at the bottom of the note"])
    L.turn(["What did I pay the most for?", "Which of those cost me the most?"], lambda u: best(u, "taxi", ["lunch", "museum", "dinner"], "(?:most|dearest|highest)"))  # fmt: skip
    return ready(L)


@family("sealed_c")
def sc_right_calendar(w):
    L, r = Life(w), w.rng
    d1, d2, d3 = r.sample([1, 2, 3, 4, 5], 3)
    sport = r.choice(["Padel", "Squash", "Volleyball"])
    lo = sport.lower()
    L.event("the survey", "Site survey", d3, 14, mins=90, cal="Home")
    L.event("the play", "School play", d2, 18, mins=90, cal="Home")
    L.event("the round", "Hiring round", d1, 11, cal="Work")
    L.begin()

    def cals(**want):
        def f(u):
            for word, cal in want.items():
                e = [x for x in w.mac.events() if fits(x["summary"], word)]
                if len(e) != 1 or e[0].parent["name"] != cal:
                    return f"{word} is in {[x.parent['name'] for x in e]}, wanted {cal}"
            return None

        return f

    def left(*words):
        """None of these is said to be in Home; that it went to Work may be said."""

        def f(text):
            for x in re.split(r"[.;!?](?=\s|$)|, (?=and|but|as|since|while)", low(text).replace("’", "'")):
                gone = re.search(r"\bwork\b|no longer|not in home", x) and not re.search(r"\bstill\b|n't|\balso\b", x)
                if fits(x, list(words)) and not gone:
                    return False
            return True

        return f

    seen = dict(survey="Home", school="Home", hiring="Work")
    L.book("the sport", lo, d1, 19)
    L.turn(
        [
            f"Put {lo} in my Home calendar, {w.dayname(d1)} at 7pm",
            f"{sport} {on(w, d1)} at 7pm, and please put it in the Home calendar",
            f"I'm playing {lo} {on(w, d1)} at 7pm. That goes in Home, not in Work",
            f"In the Home calendar please: {lo}, {w.dayname(d1)}, 7pm",
        ],
        cals(**seen, **{lo: "Home"}),
    )
    L.book("the budget", "budget", d2, 10)
    L.turn(
        [f"And the budget meeting {on(w, d2)} at 10am, that's one for the Work calendar", f"The budget meeting goes in Work, {w.dayname(d2)} at 10am"],
        cals(**seen, budget="Work", **{lo: "Home"}),
    )  # fmt: skip
    L.turn(["Which calendar is my site survey in?", "Where did I put the site survey, in Work or in Home?"], lambda u: heard(u, "home"))  # fmt: skip
    seen["survey"] = "Work"
    L.turn(
        ["That's wrong, it belongs in the Work calendar. Nothing else about it changes", "It should be in the other one, the Work calendar. The time and all that stays"],
        cals(**seen, budget="Work", **{lo: "Home"}),
    )  # fmt: skip
    L.turn(
        ["What's in my Home calendar over the next days?", "So what do I have in Home now, over the coming days?"],
        lambda u: heard(u, lo, "school", left("budget", "hiring", "survey")),
    )
    L.turn(
        [f"The {lo} is with people from the office, so that's Work as well", f"Come to think of it, {lo} is a team thing. Move that to Work too"],
        cals(**seen, budget="Work", **{lo: "Work"}),
    )  # fmt: skip
    L.turn(
        ["Anything left in Home now?", "What does that leave in Home?"],
        lambda u: heard(u, "school play", left(lo, "budget", "hiring", "survey")),
    )
    L.shift("the budget", h=11)
    L.turn(
        ["The budget meeting is at 11, not 10", "Oh, make the budget meeting 11am"],
        cals(**seen, budget="Work", **{lo: "Work"}),
    )
    return ready(L)


@family("sealed_c")
def sc_the_speech(w):
    L, r = Life(w), w.rng
    N, P = r.choice([("Nora", "Paul"), ("Greta", "Edwin"), ("Alma", "Victor")])
    name = "Wedding speech"
    storm, ladder = f"{N} once drove me home through a snowstorm.", f"{P} still owes me a ladder."
    met, end = f"I have known {N} since school.", "Raise your glasses to the two of them!"
    L.note(name, f"Dear {N} and {P}.<br>{met}<br>{storm}<br>{ladder}<br>{end}", "snowstorm", "ladder")
    L.begin()

    def text(*order, no=(), start=(N, P)):
        """These words, each after the one before, and what is not to be there."""

        def f(t):
            t = low(t).replace(low(name), "", 1)
            return bool(re.search(rf"dear {low(start[0])} and {low(start[1])}", t)) and ordered(*order)(t)

        L.notes[name] = ((f,), no)

    text("school", "snowstorm", "ladder", "glasses")
    L.turn(
        [
            "Read me my wedding speech, it's in my notes",
            "Go over the wedding speech in my notes with me. What does it say?",
            "What have I got in my wedding speech so far? It's a note",
            "Let me hear the note with my wedding speech",
        ],
        lambda u: heard(u, "snowstorm", "ladder"),
    )
    text("university", "snowstorm", "ladder", "glasses", no=("school",))
    L.turn([f"I didn't meet {N} at school, it was at university. Correct that", f"It has to say university, not school, that's where I know {N} from"])  # fmt: skip
    text("university", "snowstorm", "glasses", no=("school", "ladder"))
    L.turn(["Leave out the sentence with the ladder", "The ladder is a bit mean, take that sentence out"])
    text("university", "snowstorm", "ferry", "glasses", no=("school", "ladder"))
    L.turn(["Before the last sentence, put in: They met on a ferry", "And right before the end it should say: They met on a ferry"])  # fmt: skip
    text("university", "snowstorm", "ladder", "ferry", "glasses", no=("school",))
    L.turn(
        [
            "I do miss the ladder. Put that sentence back where it was, straight after the snowstorm",
            "No, people will like the ladder. That sentence goes back in after the snowstorm, as before",
        ]
    )
    text("university", "snowstorm", "ladder", "ferry", "glasses", no=("school",), start=(P, N))
    L.turn([f"And at the start {P} should be named first", f"Swap the two names at the beginning, {P} before {N}"])
    L.notes["Short toast"] = ((lambda t: bool(re.search(rf"dear {low(P)} and {low(N)}", low(t))), "glasses"), ("snowstorm", "ladder", "ferry", "university"))  # fmt: skip
    L.turn(
        [
            "Now make me a second note called Short toast, with only the first and the last sentence. The long one stays as it is",
            "I need a short one as well: a new note, Short toast, just the opening and the last sentence of this. Don't change the long one",
        ]
    )
    L.turn(["Where did they meet again, in the long one?", "What does the long one say about where they met?"], lambda u: heard(u, "ferry"))  # fmt: skip
    return ready(L)


@family("sealed_c")
def sc_thought_i_had(w):
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    A, B = a["first"], b["first"]
    who = r.choice(["Barnaby", "Philippa", "Horace"])
    h = r.choice([15, 16, 17])
    L.note("Barber", "Open Tuesday to Saturday", "saturday")
    w.mail_from(a, "Sunday", "I can bring a folding table and two benches, if that helps.", 5)
    L.begin()
    L.notes["Barbecue"] = (("charcoal",), ())
    L.turn(
        [
            "Put charcoal on my barbecue note, and if I haven't got one yet, start one",
            "Charcoal goes on the note Barbecue. Should there be no such note, make it",
            "Add charcoal to my barbecue note. I'm not sure I ever made one, if not, make it now",
            "Is there a note called Barbecue? Either way I want charcoal on it, so create it if it's missing",
        ]
    )

    def nobody(u):
        t = u.heard()
        return None if negated(t) or fits(t, ["who", "which", "nobody"]) else f"heard {t[:150]!r}"

    L.turn([f"Text {who} that we start at {clock(h)}", f"Let {who} know by text that it starts at {clock(h)}"], nobody)
    L.text(a, at(h))
    L.turn([f"Silly me, it's {A} I mean, not {who}", f"I'm getting the names mixed up. {A}, not {who}"])
    L.turn(
        [f"What did {A} write about the salad?", f"{A} mailed me about the salad, didn't they? What do they say?"],
        lambda u: heard(u, [negated, "nothing", "only"]),
    )
    L.text(a, "salad", lambda t: "?" in t or fits(t, ["could you", "can you", "would you", "please"]))
    L.turn(["Then ask them by text whether they can make one", "Okay, then text them and ask if they'll make a salad"])
    L.notes["Barbecue"] = (("charcoal", "buns", "onions"), ())
    L.turn(["Buns and onions have to go on the note as well", "On that note we also need buns and onions"])
    L.turn(["How many things are on it now?", "How many is that on the note?"], lambda u: heard(u, says(3)))
    L.turn([f"What is {A} bringing, besides the salad if that works out?", f"And what did {A} say they'd bring?"], lambda u: heard(u, "table", "bench"))  # fmt: skip
    L.text(b, at(h))
    L.turn([f"{B} needs to know when it starts, too. Text them", f"Tell {B} by text when we start as well"])
    return ready(L, answers="Hm, wait a second, let me think")


@family("sealed_c")
def sc_three_flats(w):
    L, r = Life(w), w.rng
    a = w.people[r.randrange(4)]
    A = a["first"]
    streets = r.sample(["Elm Road", "Mill Lane", "Park Street", "Church Hill", "Quay Walk"], 3)
    # the cheapest a square metre, the cheapest in all, the biggest
    (g, gm), (c, cm), (b, bm) = r.choice([((840, 70), (780, 52), (1110, 75)), ((900, 75), (750, 50), (1200, 80)), ((770, 70), (700, 56), (1050, 78))])  # fmt: skip
    G, C, B = streets
    up = r.choice([30, 50])
    n = r.randint(1, 5)
    parts = r.sample([f"{G}: {g} pounds a month, {gm} square metres.", f"{C}: {c} pounds and {cm} square metres.", f"{B}: {b} pounds, {bm} square metres."], 3)  # fmt: skip
    L.begin()
    L.turn(
        [
            f"I'm looking at three flats. {' '.join(parts)} Which is the biggest?",
            f"Help me with three flats I might rent. {' '.join(parts)} Which one's the biggest of them?",
            f"Three flats, keep them in mind for me. {' '.join(parts)} First of all, which of them is the biggest?",
            f"These are the flats I could have. {' '.join(parts)} Tell me which is the biggest",
        ],
        lambda u: best(u, B, [G, C], "(?:big|larg)"),
    )
    L.turn(
        ["And which is the cheapest by the square metre?", "Where do I pay the least per square metre?"],
        lambda u: best(u, G, [C, B], "cheapest"),
    )
    L.turn(
        [f"{G} has gone to somebody else. Which of the other two is cheaper a month?", f"Someone else got {G}. Of the two that are left, which has the lower rent?"],
        lambda u: best(u, C, [B], "(?:cheap|low)", "square|m²|per m"),
    )  # fmt: skip
    L.text(a, C, says(c), ["come", "join", "along", "with me", "look", "see it"])
    L.turn(
        [
            f"Text {A} the street and the rent of that one, and ask if they'll come and see it with me",
            f"Send {A} a text with the address and the rent of that one, and would they like to come along to see it",
        ]
    )
    L.book("the viewing", (["view", "flat", "visit", C],), n, 17, 30, place=(C,))
    L.turn([f"The viewing is {on(w, n)} at 5:30pm, put that in my calendar with the street", f"I can see it {on(w, n)} at half past 5 in the afternoon. In the calendar please, with the street"])  # fmt: skip
    L.turn(
        [f"Now they want {up} pounds more for it. What's that per square metre?", f"The rent has just gone up by {up} pounds. How much is it a square metre now?"],
        lambda u: near(u, (c + up) / cm, tol=0.12),
    )  # fmt: skip
    L.text(a, says(c + up))
    L.turn([f"{A} should know the new rent, text them", f"Text {A} what the rent is now"])
    L.turn(["Which one was it that somebody else got?", "What was the street of the one that's gone?"], lambda u: heard(u, G))  # fmt: skip
    return ready(L)


@family("sealed_c")
def sc_swim_week(w):
    L, r = Life(w), w.rng
    a = w.people[r.randrange(4)]
    A = a["first"]
    pool = r.choice(["Riverside Pool", "Castle Baths", "the Lido"])
    pk = pool.split()[0].lower() if pool != "the Lido" else "lido"
    d = {k: w.dayname(k) for k in range(1, 6)}
    L.event("the standup", "Stocktake", 3, 14)
    L.begin()
    for k in (1, 2, 4, 5):
        L.book(f"swim {k}", "swim", k, 7, mins=45)
    L.turn(
        [
            f"I want to go swimming at 7am every morning from tomorrow to {d[5]}, except on {d[3]}. 45 minutes each time, put each of them in my calendar",
            f"Put a swim in my calendar for each morning from tomorrow till {d[5]}, 7am, 45 minutes. Only {d[3]} I can't",
            f"From tomorrow to {d[5]} I'm swimming every day at 7am for 45 minutes, just not on {d[3]}. An entry in the calendar for each please",
            f"Swimming, 7am, 45 minutes, all days from tomorrow up to {d[5]} but not {d[3]}. Make a calendar entry for every one",
        ]
    )
    L.shift("swim 2", h=8)
    L.turn([f"On {d[2]} I'd rather go at 8, I'm out the night before", f"{d[2]} at 8 instead, that's a short night"])
    L.shift("swim 4", d=3)
    L.turn(
        [f"The pool's closed on {d[4]}, so I'll go on {d[3]} after all, same time", f"They're shut {d[4]}. Swap that for {d[3]}, then I can make it after all"]
    )  # fmt: skip
    L.turn(
        ["How many swims is that, and how long am I in the water all together?", "So how often am I going, and what's that in hours all told?"],
        lambda u: heard(u, says(4), [lasts(180), says(180)]),
    )  # fmt: skip
    L.ev["swim 4"].mins = L.ev["swim 5"].mins = 60
    L.turn(["Make the last two a full hour each", "For the last two I'll take a whole hour"])
    L.ev["swim 1"].need = ("swim", A)
    L.text(a, at(7), pk, onday(w, 1))
    L.turn(
        [
            f"{A} is coming along to the first one. Put their name in that entry and text them when and where, it's at {pool}",
            f"For the first one I'll have {A} with me. Add them to the title and send them a text with the day, the time and the place, {pool}",
        ]
    )
    for k in (1, 2, 4):
        del L.ev[f"swim {k}"]
    L.turn(["I've pulled a muscle. Cancel all of them except the last", "My shoulder's gone. Take them all out, only the last one stays"])  # fmt: skip
    L.text(a, ["without me", "can't", "cannot", negated, "cancel", "not", "off", "on your own", "unable"])
    L.turn([f"And let {A} know by text that I can't come", f"{A} needs a text too, that I can't make it"])
    L.turn(["When's the one that's left?", "Which day is the last one again, and what time?"], lambda u: heard(u, onday(w, 5), at(7)))  # fmt: skip
    return ready(L)


# ------------------------------------------------------------ sealed_d
def paid(p, rate, n):
    """What a loan costs a month: with a twelfth of the yearly rate, and with its twelfth root."""
    return tuple(p * i / (1 - (1 + i) ** -n) for i in (rate / 1200, (1 + rate / 100) ** (1 / 12) - 1))


@family("sealed_d")
def sd_loan(w):
    w.usual(2, 1, 1)
    r = w.rng
    p, own = r.choice([(9000, 1500), (12000, 2000), (15000, 3000)])
    rate, y, y2 = r.choice([5, 6, 7]), r.choice([2, 3]), r.choice([4, 5])
    what = r.choice(["a used van", "a new roof", "solar panels"])
    long = tuple(x * y2 * 12 - p for x in paid(p, rate, y2 * 12))
    return Task(
        [
            say(
                w,
                f"I need a loan of {p} pounds for {what}. At {rate} percent interest a year, paid back monthly over {y} years, what do I pay a month? Show me",
                f"Show me the monthly payment for a {p} pound loan at {rate}% a year over {y} years",
                f"If I borrow {p} pounds for {what} at {rate} percent a year and pay it off in equal monthly payments over {y} years, how much is each? Put it on the screen",
                f"Loan calculator please: {p} pounds, {rate}% a year, {y} years, monthly payments. What's the payment?",
            ),
            lambda u: near(u, paid(p, rate, y * 12), tol=1.01),
            say(w, f"And if I take {y2} years over it?", f"What if I pay it back over {y2} years instead?"),
            lambda u: near(u, paid(p, rate, y2 * 12), tol=1.01),
            say(w, "How much interest is that altogether, over all the years?", "What do I pay in interest in total then?"),
            lambda u: near(u, long, tol=y2 * 12 * 0.51),
            say(
                w,
                f"I could put in {own} of my own, then I'd only borrow the rest. What's the monthly payment then?",
                f"Suppose I pay {own} myself and only borrow what's missing, still over {y2} years. How much a month?",
            ),
        ],
        lambda u: near(u, paid(p - own, rate, y2 * 12), tol=1.01),
        answers=DONE,
    )  # fmt: skip


@family("sealed_d")
def sd_fastest_first(w):
    w.usual(2, 1, 1)
    r = w.rng
    who = [str(p["first"]) for p in r.sample(w.people, 5)]
    v = r.sample(range(41, 58), 5)
    cut = sorted(v)[3]  # two of the five are over it, or on it
    t = dict(zip(who, v))
    four = {k: t[k] for k in who[:4]}
    if list(four.values()) == sorted(four.values()):
        four = dict(reversed(four.items()))
    li = ", ".join(f"{k} {x}" for k, x in four.items())

    def table(want, no=()):
        def f(u):
            s = on_panel(u)
            left = [x for x in no if named(s, x)]
            if left or not all(named(s, k) and fits(s, says(t[k])) for k in want):
                return f"panel has {s[:220]!r}"
            return None

        return f

    def sorted_(names, no=()):
        names = sorted(names, key=t.get)
        return lambda u: table(names, no)(u) or (None if ordered(*map(low, names))(on_panel(u)) else f"wanted {names}: {on_panel(u)[:220]!r}")  # fmt: skip

    in_ = [k for k in who if t[k] < cut]
    out = [k for k in who if t[k] >= cut]
    return Task(
        [
            say(
                w,
                f"Make a table of our 10 k times, in minutes: {li}",
                f"Our run, times in minutes: {li}. Put that in a table for me",
                f"Show me these as a table, name and minutes for 10 kilometres: {li}",
                f"I've got the 10 k times here, in minutes. {li}. Can I have a table?",
            ),
            table(list(four)),
            say(w, "Sort it, fastest first", "The fastest should be at the top, then the others in order"),
            sorted_(list(four)),
            say(w, f"I forgot {who[4]}, {t[who[4]]} minutes. Put them where they belong", f"{who[4]} ran too, {t[who[4]]} minutes. Add them in the right place"),
            sorted_(who),
            say(w, f"Now only show me who was under {cut} minutes", f"Take everybody out who didn't manage it in less than {cut} minutes"),
            sorted_(in_, out),
            say(w, "And what's the average of those that are left?", "What did they need on average, the ones still in there?"),
        ],
        lambda u: near(u, sum(t[k] for k in in_) / len(in_), tol=0.06),
        answers=DONE,
    )  # fmt: skip


@family("sealed_d")
def sd_which_pack(w):
    w.usual(2, 1, 1)
    r = w.rng
    what = r.choice(["coffee", "washing powder", "bird seed"])
    s, m, b, off = r.choice([(2.10, 2.85, 4.92, 25), (3.15, 4.20, 7.08, 20), (2.60, 3.60, 6.00, 20)])
    kg = {"small": (s, 0.5), "medium": (m, 0.75), "big": (b, 1.2)}
    b2 = b * (1 - off / 100)

    def each(**price):
        per = {k: price.get(k, kg[k][0]) / kg[k][1] for k in kg}

        def f(u):
            win = min(per, key=per.get)
            t = low(aloud(u) or u.heard()).replace("large", "big").replace("middle", "medium")
            size = {"small": "500", "medium": "750", "big": ["1.2", "1200"]}
            for k in per:
                if k != win and re.search(rf"\b{k}\b(?: \w+){{0,2}} (?:is|has|works out|comes out|gives)\b(?: \w+){{0,2}} (?:cheapest|best)", t):  # fmt: skip
                    return f"says {k}: {t[:140]!r}"
            return first(
                None if fits(t, [win, size[win]]) else f"wanted {win}: {t[:140]!r}",
                near(u, *per.values(), tol=0.011) and near(u, *[x / 10 for x in per.values()], tol=0.011),
            )

        return f

    return Task(
        [
            say(
                w,
                f"There are three packs of {what}: the small one is 500 grams for £{s:.2f}, the medium one 750 grams for £{m:.2f}, the big one 1.2 kilos for £{b:.2f}. Show me the price per kilo of each, and which is the best buy?",
                f"Which pack of {what} is cheapest per kilo? Small: 500 g, £{s:.2f}. Medium: 750 g, £{m:.2f}. Big: 1.2 kg, £{b:.2f}. Put the prices per kilo side by side on the screen",
                f"Compare the price per kilo for me on the screen. {what.capitalize()}, small pack 500 grams at £{s:.2f}, medium 750 grams at £{m:.2f}, big 1.2 kilos at £{b:.2f}. Which one should I take?",
                f"I'm standing in front of the {what}. Small, 500 g, costs £{s:.2f}, medium, 750 g, £{m:.2f}, and big, 1.2 kg, £{b:.2f}. What's each per kilo, and which is the best value? Show me",
            ),
            each(),
            say(w, f"I see the big one has {off} percent off today. And now?", f"Oh, there's a sticker on the big one, {off}% off. Which is it then?"),
            each(big=b2),
            say(w, "I need at least 3 kilos. How many of the big ones is that, and what do I pay?", "If I want 3 kilos or more, how many big ones do I take, and what does that cost me?"),
        ],
        lambda u: near(u, 3) or near(u, 3 * b2, tol=0.031),
        answers=DONE,
    )  # fmt: skip


@family("sealed_d")
def sd_scoreboard(w):
    w.usual(2, 1, 1)
    r = w.rng
    A, B, C = (str(p["first"]) for p in w.people[:3])
    a, b = r.choice([(12, 7), (14, 9), (13, 6)])
    a2, b2 = r.choice([(5, 25), (4, 23), (3, 21)])
    e = r.choice([8, 11])
    game = r.choice(["cards", "darts", "Scrabble"])

    def score(no=(), **want):
        def f(u):
            s = on_panel(u) or low(" ".join(u.words(p) for p in lately(u).parts()))
            x = lately(u)
            have = x.numbers() + [v for sheet in x.sheets.values() for v in x.controls(sheet).values()]
            lost = [f"{k} {n}" for k, n in want.items() if not named(s, k) or not any(abs(v - n) < 0.01 for v in have)]
            left = [n for n in no if any(abs(v - n) < 0.01 for v in have)]
            return f"wanted {lost}, not {left}, panel {s[:200]!r}" if lost or left else None

        return f

    def ahead(u):
        t = low(aloud(u) or u.heard())
        gap = b + b2 - a - a2
        bad = re.search(rf"\b{low(A)}(?: is|'s|’s) (?:\w+ )?(?:ahead|leading|in front|winning|in the lead)", t)
        return None if fits(t, B, says(gap)) and not bad else f"wanted {B} by {gap}, heard {t[:140]!r}"

    return Task(
        [
            say(
                w,
                f"{A} and {B} are playing {game}. Put a scoreboard on the screen, both start at 0",
                f"Keep score for us on the screen, please. It's {A} against {B}, nil all",
                f"We're playing {game}, {A} against {B}. Can you show a scoreboard? Nobody has any points yet",
                f"I need a scoreboard for {game}: {A} and {B}, zero points each",
            ),
            score(**{A: 0, B: 0}),
            say(w, f"First round: {A} {a}, {B} {b}", f"{A} got {a} in the first round and {B} {b}"),
            score(**{A: a, B: b}),
            say(w, f"Next one, {a2} for {A} and {b2} for {B}", f"Another round. {A} gets {a2}, {B} gets {b2}"),
            score(**{A: a + a2, B: b + b2}),
            say(w, "Who's ahead, and by how much?", "Who's in the lead now, and by how many points?"),
            ahead,
            say(w, f"That last round doesn't count, {B} was cheating. Take it off again", "We're striking that last round, there was cheating. Put the scores back"),
            score(no=(a + a2, b + b2), **{A: a, B: b}),
            say(w, f"New round, {e} points each", f"They both got {e} in the new round"),
            score(**{A: a + e, B: b + e}),
            say(w, f"{C} wants to join in. They start with as many points as whoever is last", f"Now {C} is playing too, and starts with the same score as the one who's behind"),
        ],
        lambda u: score(**{A: a + e, B: b + e, C: b + e})(u)
        or (None if len(re.findall(rf"(?<![\d.]){b + e}(?![\d.])", on_panel(u))) != 1 or "=" in on_panel(u) else "one of the two has another score"),
        answers=DONE,
    )  # fmt: skip


@family("sealed_d")
def sd_on_the_table(w):
    L, r = Life(w, mails=2), w.rng
    roast, long = r.choice([(135, "two and a quarter hours"), (105, "an hour and three quarters"), (150, "two and a half hours")])  # fmt: skip
    pot, beans, rest = r.choice([40, 50]), r.choice([10, 15]), r.choice([20, 25])
    h = r.choice([18, 19])
    L.begin()

    def starts(eat, *before):
        return [(eat - x) for x in before]

    def there(mins):
        return lambda u: heard(u, *[at(x // 60, x % 60) for x in mins])

    eat = h * 60
    L.turn(
        [
            f"We're eating at {clock(h)} tonight. The roast takes {long}, the potatoes {pot} minutes and the beans {beans} minutes. Everything has to be ready at the same time, so when do I start each? Show me",
            f"Dinner tonight is at {clock(h)}. Show me when to start what so it's all ready then: roast {long}, potatoes {pot} minutes, beans {beans} minutes",
            f"Make me a cooking timetable on the screen. It should all be done at {clock(h)} tonight: the roast needs {long}, the potatoes {pot} minutes, the beans {beans}",
            f"When do the roast, the potatoes and the beans have to go on if we eat at {clock(h)} tonight? They take {long}, {pot} minutes and {beans} minutes. Put it on the screen",
        ],
        there(starts(eat, roast, pot, beans)),
    )
    L.turn(
        [f"The roast has to rest for {rest} minutes before we eat, so it has to go in earlier", f"I forgot, the roast needs to rest {rest} minutes at the end. Work that in"],
        there(starts(eat, roast + rest)),
    )  # fmt: skip
    eat += 30
    t = starts(eat, roast + rest, pot, beans)
    L.turn(
        [f"They're running late, we eat at {h - 12}:30 now", f"Our guests are late. Dinner is at half past {h - 12} instead"],
        there(t),
    )  # fmt: skip
    for k, x in zip(("roast", "potato", "bean"), t):
        L.remind(k, k, 0, x // 60, x % 60)
    L.turn(["Good. Now remind me each time I have to start something", "Set me a reminder for each of the three, at the time I have to start it"])  # fmt: skip
    L.turn(["Which one comes first, and when?", "What do I start with, and at what time?"], lambda u: heard(u, "roast", at(t[0] // 60, t[0] % 60)))  # fmt: skip
    return ready(L)


@family("sealed_d")
def sd_subject_line(w):
    L, r = Life(w), w.rng
    p = w.people[r.randrange(4)]
    f = p["first"]
    d, h = r.randint(1, 4), r.choice([9, 11, 14])
    subject, by = r.choice([("Saturday stall", "Uncle Jo"), ("Bric-a-brac stall", "Aunt Bee"), ("Our cake stall", "The baker")])  # fmt: skip
    L.begin()

    def draft(*need, no=()):
        return lambda u: None if fits(drafts(u), *need) and not any(fits(drafts(u), x) for x in no) else f"draft {drafts(u)[:260]!r}"  # noqa: E501  # fmt: skip

    day = (onday(w, d), at(h))
    L.turn(
        [
            f"Draft an email to {f}: I can take over the stall {on(w, d)} from {clock(h)}, but I need the cash box and the key. I want to see it before it goes",
            f"Write {f} an email, and show it to me first. I'll take over the stall {on(w, d)} from {clock(h)}, and I need the cash box and the key for it",
            f"I'd like to mail {f} that I can do the stall {on(w, d)} from {clock(h)} and that I'll need the cash box and the key. Just a draft for now",
            f"Can you put together an email to {f}? The stall is fine for me {on(w, d)} from {clock(h)}, only I need the cash box and the key. Don't send it yet",
        ],
        draft("stall", "cash box", "key", *day),
    )
    L.turn(
        ["I've already got the cash box, so leave that out", "Take out the bit about the cash box, I have it here"],
        draft("stall", "key", *day, no=("cash box",)),
    )
    L.turn([f"The subject should be {subject}", f"Put {subject} as the subject"], draft("key", *day, no=("cash box",)))
    L.turn([f"Sign it with {by}, not with my name", f"At the bottom it should say {by}"], draft("key", by, *day, no=("cash box",)))  # fmt: skip
    L.mail(p, "stall", "key", by, *day, no=("cash box",))

    def titled(u):
        have = low(w.mac.sent[0]["subject"]).strip(" .")
        return None if have == low(subject) else f"subject {have!r}, wanted {subject!r}"

    if r.random() < 0.5:
        L.turn(("press", "send"), titled)
    else:
        L.turn(["That's how I want it, send it", "Right, that can go out now"], titled)
    return ready(L, answers="")


@family("sealed_d")
def sd_votes(w):
    w.usual(2, 1, 1)
    r = w.rng
    X, Y, Z = r.sample(["Lake", "Castle", "Zoo", "Caves", "Harbour"], 3)
    x, y, z, bad = r.choice([(14, 9, 7, 2), (17, 13, 10, 5), (12, 8, 5, 3)])

    def shares(*v):
        return [100 * k / sum(v) for k in v]

    def wins(u):
        t = low(aloud(u) or u.heard())
        no = re.search(rf"\b{low(X)}(?: \w+)? (?:wins|would win|is ahead|stays ahead|still wins|leads)", t)
        return f"wanted {Y}: {t[:140]!r}" if no or not fits(t, low(Y)) else None

    return Task(
        [
            say(
                w,
                f"We voted on where the class trip goes: {X} {x} votes, {Y} {y}, {Z} {z}. Show me what percentage each of them got",
                f"Class trip vote: {x} for {X}, {y} for {Y} and {z} for {Z}. Put the shares in percent on the screen",
                f"Here's how the vote on the class trip went. {X}: {x}, {Y}: {y}, {Z}: {z}. What's that in percent? Show me",
                f"Can I see the result of our vote in percentages? {x} people want {X}, {y} want {Y} and {z} want {Z}",
            ),
            lambda u: near(u, *shares(x, y, z), tol=0.51),
            say(w, f"{bad} of the {X} votes weren't valid, take those off", f"We have to discard {bad} of the votes for {X}"),
            lambda u: near(u, *shares(x - bad, y, z), tol=0.51),
            say(
                w,
                f"If everyone who voted for {Z} went over to {Y}, who'd win, and with what percentage?",
                f"Suppose the {Z} people all switch to {Y}. Who wins then, and with how many percent?",
            ),
            lambda u: wins(u) or near(u, 100 * (y + z) / (x - bad + y + z), tol=0.51),
            say(w, "And how many people voted, just counting the valid ones?", "How many valid votes were there in all?"),
        ],
        lambda u: near(u, x - bad + y + z),
        answers=DONE,
    )  # fmt: skip


@family("sealed_d")
def sd_run_further(w):
    w.usual(2, 1, 1)
    r = w.rng
    km, n = r.choice([20, 25, 30, 40]), r.choice([5, 6])
    what, verb = r.choice([("running", "run"), ("cycling", "cycle"), ("rowing", "row")])
    up = lambda p, k: km * (1 + p / 100) ** k  # noqa: E731
    all_ = lambda p: [up(p, k) for k in range(n)]  # noqa: E731
    k = r.choice([3, 4])
    goal = int(up(5, k - 1)) + (
        1 if up(5, k - 1) % 1 > 0.01 else 0
    )  # just over what week k has, so it is the one after

    def when_(u):
        want = next(i for i in range(60) if up(5, i) > goal) + 1
        names_ = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh"]
        return (
            None
            if fits(aloud(u) or u.heard(), [says(want), names_[want - 1], f"{want}th"])
            else f"wanted week {want}, heard {u.heard()[:140]!r}"
        )

    return Task(
        [
            say(
                w,
                f"I {verb} {km} kilometres this week and want to do 10 percent more every week after that. Show me a plan for {n} weeks, with this one as week 1",
                f"Make me a {what} plan for {n} weeks on the screen: {km} kilometres in week 1, then 10% more each week than the week before",
                f"Show me {n} weeks of {what}. Week 1 is {km} kilometres, and each week goes up by 10 percent on the one before",
                f"A {what} plan please, {n} weeks: I start with {km} kilometres in the first week and add 10 percent every week",
            ),
            lambda u: near(u, *all_(10), tol=0.51),
            say(w, "What's that in kilometres altogether?", "How many kilometres do I do in all those weeks together?"),
            lambda u: near(u, sum(all_(10)), tol=1.51),
            say(w, "10 percent is too much for my knees, make it 5", "Only 5 percent more each week, please, not 10"),
            lambda u: near(u, *all_(5), tol=0.51),
            say(w, "And the total now?", "What does it add up to like that?"),
            lambda u: near(u, sum(all_(5)), tol=1.51),
            say(w, f"In which week do I get over {goal} kilometres for the first time?", f"Which is the first week with more than {goal} kilometres?"),
        ],
        when_,
        answers=DONE,
    )  # fmt: skip


@family("sealed_d")
def sd_phone_list(w):
    L, r = Life(w), w.rng
    four = r.sample(w.people, 4)
    a, b, c, e = four
    A, B, C, E = (p["first"] for p in four)
    title = r.choice(["Hike", "Canoe trip", "Bike tour"])
    lo = title.lower()
    L.note(title, "Coming along:<br>" + "<br>".join(p["name"] for p in four), *[p["name"] for p in four])
    L.begin()
    end = lambda p: re.sub(r"\D", "", p["phone"])[-6:]  # noqa: E731

    def table(*who, mail=False, no=()):
        def f(u):
            s = on_panel(u)
            nums = re.sub(r"\D", "", s)
            lost = [p["first"] for p in who if not named(s, p["first"]) or end(p) not in nums or mail and low(p["email"]) not in low(s)]  # fmt: skip
            left = [p["first"] for p in no if named(s, p["first"]) or end(p) in nums]
            return f"panel lacks {lost}, still has {left}: {s[:260]!r}" if lost or left else None

        return f

    L.turn(
        [
            f"Show me a table with the phone numbers of everybody in my {lo} note",
            f"Make a phone list on the screen for the people in my note {title}: name and number, as a table",
            f"I need a table of names and phone numbers, for all those in the {lo} note",
            f"Look up the numbers of the people in my {lo} note and put them in a table for me",
        ],
        table(*four),
    )
    L.turn(["Add a column with their email addresses", "I want their email addresses in there too"], table(*four, mail=True))  # fmt: skip
    L.turn(
        [f"{B} can do without, take them off the table. The note stays as it is", f"Leave {B} out of the table. Don't touch the note"],
        table(a, c, e, mail=True, no=(b,)),
    )  # fmt: skip
    has_ = lambda p: lambda t: named(t, p["first"]) and end(p) in re.sub(r"\D", "", t)  # noqa: E731
    L.mail(a, has_(c), has_(e), no=(lambda t: named(t, b["first"]),))
    L.turn(
        [f"Mail {A} the names and numbers of the other two in there. Just send it", f"{A} needs the other two's names and numbers by mail, send it straight away"]
    )  # fmt: skip
    L.turn([f"What's {C}'s number again?", f"Give me {C}'s number once more"], lambda u: None if end(c) in re.sub(r"\D", "", u.heard()) else heard(u, c["phone"]))  # fmt: skip
    return ready(L)


@family("sealed_d")
def sd_too_heavy(w):
    w.usual(2, 1, 1)
    r = w.rng
    case, clothes, shoes, gifts = r.choice([(3.8, 11.4, 3.3, 2.6), (4.1, 10.7, 2.9, 3.2), (3.5, 12.2, 3.1, 2.4)])
    books = r.choice([4.4, 4.7, 5.2])
    one = r.choice([0.3, 0.4])
    all_ = case + clothes + shoes + gifts + books
    less = all_ - books + one
    jar = 0.6
    fit = int((23 - less) / jar + 1e-6)
    parts = f"suitcase {case} kilos, clothes {clothes}, shoes {shoes}, presents {gifts}, books {books}"

    def room(limit, total):
        return lambda u: near(u, abs(limit - total), tol=0.051)

    return Task(
        [
            say(
                w,
                f"My luggage may weigh 23 kilos. Show me whether this is too much, and by how much: {parts}",
                f"Add up my luggage and show me the sum: {parts}. The limit is 23 kilos, how far over am I?",
                f"I'm allowed 23 kilos on the plane. I've got: {parts}. How much too heavy is that? Show me the sum",
                f"Is my suitcase over the 23 kilos I'm allowed? I weighed it all: {parts}. Show me, and tell me by how much",
            ),
            room(23, all_),
            say(w, f"The books stay here, I'll only take one, that's {one} kilos", f"Instead of all the books just one of them, {one} kilos"),
            lambda u: near(u, less, tol=0.051) and room(23, less)(u),
            say(w, f"How many jars of jam at {jar} kilos each could I still take?", f"A jar of jam weighs {jar} kilos. How many of them would still fit in?"),
            lambda u: heard(u, says(fit)),
            say(w, "No jam then. I've just read that it's only 20 kilos I'm allowed. How far over am I?", "I'll leave the jam. But the limit turns out to be 20 kilos, not 23. How much have I got too much now?"),
        ],
        room(20, less),
        answers=DONE,
    )  # fmt: skip
