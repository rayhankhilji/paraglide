"""The locked test set: forty kinds of request that nobody who tunes may read.

It is only loaded by `run.py --locked`, which prints a table per group and nothing
else. Whoever works on the prompts, the lanes or the training data looks at that
table and not at this file, nor at the rows and logs a locked run leaves behind.
Once something was changed because of a task in here, the task is worth nothing.

locked_a  one request, one app
locked_b  a chain over several apps, or one that depends on what is found
locked_c  conversations
locked_d  panels
"""

from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo

from tasks import Task, clock, family, has, low, say, when
from uses import first, got, mails

WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    + [
        t + (" " + "one two three four five six seven eight nine".split()[u - 1] if u else "")
        for t in ("twenty", "thirty", "forty", "fifty")
        for u in range(10)
    ]
)


# ------------------------------------------------------------ what a check needs
def on(w, n):
    d = w.dayname(n)
    return d if n < 2 else "on " + d


def flat(text):
    """Lower case, without mark-up, hyphens and fancy quotes."""
    t = re.sub(r"<[^>]+>", " ", low(text)).replace("’", "'").replace("-", " ").replace("\u202f", " ")
    return " ".join(t.split())


def names(text, word):
    """As a word of its own: Tom is not in tomorrow."""
    return bool(re.search(rf"(?<![a-z]){re.escape(low(word))}(?![a-rt-z])", flat(text)))


def number(text, n):
    """A whole number, as digits or as a word."""
    return bool(
        re.search(
            rf"(?<![\d.,:]){n}(?![\d:]|[.,]\d)|\b{WORDS[n]}\b" if n < 60 else rf"(?<![\d.,]){n}(?!\d)", flat(text)
        )
    )


def at_time(text, h, m=0):
    """This time of day in any way of writing it; with the wrong half of the day it is another one."""
    t = flat(text)
    h12, ap = (h - 1) % 12 + 1, "a" if h < 12 else "p"
    if re.search(rf"(?<![\d:.])0?{h}[:.]{m:02d}(?!\d)(?!\s*(?:a|p)\.?m\b)", t):
        return True
    halves = [x[1] for x in re.finditer(rf"(?<![\d:.£$€])0?{h12}[:.]{m:02d}(?!\d)\s*(?:(a|p)\.?m\b)?", t)]
    said = []
    if m == 0:
        halves += [
            x[1] for x in re.finditer(rf"(?<![\d:.£$€]){h12}(?!\d|[:.]\d|%)\s*(?:o'clock)?\s*(?:(a|p)\.?m\b)?", t)
        ]
        said = [WORDS[h12]] + {0: ["midnight"], 12: ["noon", "midday"]}.get(h, [])
    else:
        nxt = WORDS[h12 % 12 + 1]
        said = [f"{WORDS[h12]} {WORDS[m]}"]
        for k, base in ((m, f"past {WORDS[h12]}"), (60 - m, f"to {nxt}")):
            said += [f"{x} {base}" for x in (str(k), WORDS[k], {15: "quarter", 30: "half"}.get(k)) if x]
    return any(x in (None, ap) for x in halves) or any(re.search(rf"\b{x}\b", t) for x in said)


def garbled(u):
    """What nobody would say or write: a bare formula, minus six pounds cheaper, or £22 months."""
    t = " ".join([x for _, x in u.said] + [str(p["text"]) for p in u.new if p["kind"] == "text"])
    m = re.search(
        r"\{[^}]*[(*/+][^}]*\}|(?<![\w\s])-\d[\d.,]*\s*(?:pounds )?(?:cheaper|dearer|less|more)\b|£[\d.,]+ months\b", t
    )
    return f"said {m[0]!r}" if m else None


def shown(u, *amounts, tol=0.02):
    """Every amount is on a panel or was said."""
    if bad := garbled(u):
        return bad
    have = u.numbers() + u.spoken_numbers()
    have += [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", got(u)) if x.strip(",")]
    for x in amounts:
        if not any(abs(v - x) <= tol for v in have):
            return f"wanted {x:.2f}, shows {u.numbers()[:12]}"
    return None


def others(w, *but):
    """Remembers every event and reminder there is, except these; the result tells what changed of them."""
    ev = {e["id"]: (e["summary"], e["start date"], e["end date"]) for e in w.mac.events() if e not in but}
    re_ = {r["id"]: (r["name"], r["due date"], r["completed"]) for r in w.mac.reminders() if r not in but}

    def check():
        now = {e["id"]: (e["summary"], e["start date"], e["end date"]) for e in w.mac.events()}
        for i, x in ev.items():
            if now.get(i) != x:
                return f"another event changed: {x[0]}"
        now = {r["id"]: (r["name"], r["due date"], r["completed"]) for r in w.mac.reminders()}
        for i, x in re_.items():
            if now.get(i) != x:
                return f"another reminder changed: {x[0]}"
        return None

    return check


def the_event(w, word, day, h, m=0, mins=None):
    """There is exactly one with this word and it is then: moved, or deleted and made again."""
    e = [x for x in w.mac.events() if has(x["summary"], word)]
    return when(e[0], day, h, m, mins) if len(e) == 1 else f"{len(e)} times {word} in the calendar"


def open_reminders(w):
    return [r for r in w.new_reminders() if not r["completed"]]


def due(w, word, at, count=1):
    """One new reminder with this word, at this time, and so many new ones in all."""
    all_ = open_reminders(w)
    r = [x for x in all_ if has(x["name"], word)]
    if len(r) != 1 or len(all_) != count:
        return f"{len(r)} with {word} of {[x['name'] for x in all_]}, wanted {count} in all"
    return None if r[0]["due date"] == at else f"{word} due {r[0]['due date']}, wanted {at}"


def box(w, name):
    return w.mac.box(name).kids.get("message", [])


def newest(w):
    return w.mac.box("INBOX").kids["message"][-1]


def inbox_but(w, *gone):
    """The inbox is as it was, without these."""
    now, want = {m["id"] for m in box(w, "INBOX")}, w.was["inbox"] - {m["id"] for m in gone}
    return None if now == want else f"{len(want - now)} other mails left the inbox, {len(now - want)} are still in it"


def is_for(to, p):
    """A message went to this person: by name, or by their number in any way of writing it."""
    return to == p["name"] or re.sub(r"\D", "", str(to))[-10:] == re.sub(r"\D", "", p["phone"])[-10:]


def texts_to(w, p):
    return [x[1] for x in w.mac.texts if is_for(x[0], p)]


def drafts(u):
    return " ".join(str(v) for v in u.fields().values())


def draft(w, *need, no=()):
    """A draft in front of the user, and nothing has gone out."""

    def f(u):
        t = drafts(u)
        if w.mac.sent:
            return "sent too early"
        lost = [x for x in need if not has(t, x)]
        return f"draft without {lost}: {t[:160]!r}" if lost else f"draft still has {no}" if any(has(t, x) for x in no) else None  # fmt: skip

    return f


def sent_to(w, p, *need, no=()):
    m = w.mac.sent
    if len(m) != 1 or m[0]["to"] != [p["email"]]:
        return f"sent to {[x['to'] for x in m]}"
    t = m[0]["content"]
    if m := re.search(
        r"(?:read|see|look at|go over) it (?:first|before)|before (?:it goes|it's sent|you send)", flat(t)
    ):
        return f"what was meant for the assistant is in the mail: {m[0]!r}"
    return None if has(t, *need) and not any(has(t, x) for x in no) else f"wrote {t[:200]!r}"


# ------------------------------------------------------------ locked_a
@family("locked_a")
def a_where_it_is(w):
    w.usual(events=2)
    name, place, key = w.rng.choice(
        [
            ("Choir rehearsal", "St Mark's Hall", "mark"),
            ("Parents' evening", "the school gym", "gym"),
            ("Quiz night", "the Railway Arms", "railway"),
            ("Allotment meeting", "the scout hut", "scout"),
        ]
    )
    d, h = w.rng.randint(1, 5), w.rng.choice([18, 19])
    e = w.mac.event("Home", name, w.day(d, h), w.day(d, h + 1))
    rest, lo = others(w, e), name.lower()

    def check(u):
        x = [x for x in w.mac.events() if has(x["summary"], lo.split()[-1]) and x["id"] not in rest_ids]
        return first(
            None if len(x) == 1 else f"{len(x)} events",
            x and when(x[0], w.day(d), h, 0, 60),
            None if x and has(str(x[0]["location"]) + x[0]["summary"], key) else "no place in it",
            rest(),
        )

    rest_ids = {x["id"] for x in w.mac.events() if x is not e}
    return Task(
        [
            say(
                w,
                f"The {lo} is in {place}, can you put that in the calendar entry?",
                f"Add {place} as the location for the {lo}",
                f"Set the place for my {lo} to {place}",
                f"I've just heard where the {lo} is: {place}. Stick it in the calendar event would you",
                f"Location of the {lo} should say {place}",
                f"My calendar doesn't say where the {lo} is. It's in {place}",
            )
        ],
        check,
        ("events",),
    )


@family("locked_a")
def a_first_up(w):
    w.usual(events=0)
    n = w.rng.randint(1, 5)
    hs = sorted(w.rng.sample([8, 9, 11, 13, 16], 3))
    ev = w.rng.sample(["Stocktake", "Osteopath", "Site visit", "Payroll", "Fire drill", "Photo shoot"], 3)
    m = w.rng.choice([0, 15, 30])
    made = list(zip(ev, hs))
    w.rng.shuffle(made)
    for x, h in made:
        w.mac.event("Work", x, w.day(n, h, m if h == hs[0] else 0), w.day(n, h + 1))
    d = w.dayname(n)

    def check(u):
        t = flat(u.heard())
        at = {x: t.find(low(x)) for x in ev}
        return first(
            None if at[ev[0]] >= 0 and at_time(t, hs[0], m) else f"heard {t[:140]!r}",
            "names another one first" if any(0 <= at[x] < at[ev[0]] for x in ev[1:]) else None,
        )

    return Task(
        [
            say(
                w,
                f"What's the first thing I've got {on(w, n)}, and what time?",
                f"When does my day start {on(w, n)}, and with what?",
                f"What time's my first appointment {on(w, n)} and what is it?",
                f"{d[0].upper() + d[1:]}, what do I kick off with and when?",
                f"How early do I have to be up and running {on(w, n)}? What's first?",
                f"First item in the diary for {d}, and its time?",
            )
        ],
        check,
    )


@family("locked_a")
def a_in_a_while(w):
    w.usual()
    what, key = w.rng.choice(
        [
            ("take the bread out of the oven", "bread"),
            ("move the car", "car"),
            ("turn off the sprinkler", "sprinkler"),
            ("hang up the washing", "washing"),
            ("ring the school back", "school"),
        ]
    )
    k = w.rng.choice([20, 25, 40, 45, 50, 90])
    long = {90: "an hour and a half"}.get(k, f"{k} minutes")

    def check(u):
        r = w.new_reminders()
        if len(r) != 1 or not has(r[0]["name"], key):
            return f"reminders {[x['name'] for x in r]}"
        t = r[0]["due date"]
        if not isinstance(t, dt.datetime):
            return "no time"
        off = (t - w.now).total_seconds() / 60 - k
        return None if -1.5 <= off <= 4 else f"off by {off:.0f} minutes"

    return Task(
        [
            say(
                w,
                f"Remind me in {long} to {what}",
                f"In {long} I need to {what}, give me a nudge",
                f"Can you remind me to {what} in {long}?",
                f"I've got to {what} {long} from now. Don't let me miss it",
                f"Give me a reminder {long} from now, {what}",
                f"Ping me in {long}, I have to {what}",
            )
        ],
        check,
        ("reminders",),
    )


@family("locked_a")
def a_into_the_bin(w):
    w.usual()
    p = w.people[0]
    s, c, about = w.rng.choice(
        [
            ("Raffle", "We still have raffle tickets for Saturday, a pound each.", "the raffle"),
            ("Sofa for sale", "I'm selling my old sofa, any interest?", "the sofa"),
            ("Chain letter", "Send this on to ten friends and good luck will find you.", "that chain letter"),
        ]
    )
    w.mail_from(p, "Boat hire", "The boat is ours from two till five.", 6)
    w.mail_from(p, s, c, w.rng.uniform(1, 5))
    m = newest(w)
    f = p["first"]
    return Task(
        [
            say(
                w,
                f"Delete {f}'s mail about {about}",
                f"Bin the email from {f} about {about}",
                f"The mail {f} sent me about {about} can go in the trash",
                f"I don't need {f}'s email about {about}, chuck it out",
                f"Throw away what {f} mailed about {about}",
                f"Trash {f}'s message about {about}, the one in my inbox",
            )
        ],
        lambda u: first(inbox_but(w, m), None if m in box(w, "Trash") else "it is not in the trash"),
        ("mail",),
    )


@family("locked_a")
def a_flag_it(w):
    w.usual()
    p, q = w.people[:2]
    s, c, about = w.rng.choice(
        [
            ("School trip form", "The form has to be back by the end of the month.", "the school trip"),
            ("Damp in the cellar", "Here is what the surveyor said about the damp.", "the damp"),
            (
                "Parish newsletter piece",
                "Could you look over my piece when you have a moment?",
                "their newsletter piece",
            ),
        ]
    )
    w.mail_from(p, s, c, w.rng.uniform(2, 20), read=True)
    m = newest(w)
    w.mail_from(q, "Quick hello", "Just saying hello, nothing urgent.", 1)
    f = p["first"]

    def check(u):
        flagged = [x["subject"] for x in box(w, "INBOX") if x["flagged status"]]
        return None if flagged == [m["subject"]] else f"flagged {flagged}"

    return Task(
        [
            say(
                w,
                f"Flag {f}'s email about {about}",
                f"Put a flag on the mail from {f} about {about}",
                f"Can you flag that mail {f} sent about {about}?",
                f"I want {f}'s mail about {about} flagged",
                f"Mark {f}'s mail on {about} with a flag so I find it again",
                f"The one from {f} about {about}, flag it in Mail please",
            )
        ],
        check,
    )


@family("locked_a")
def a_old_note(w):
    w.usual()
    a, b, about = w.rng.choice(
        [
            ("Guest room colours", "Guest list", "guest room colours"),
            ("Bike route north", "Bike insurance", "bike route"),
            ("Van hire prices", "Van height", "van hire prices"),
        ]
    )
    n = w.mac.note(a, "Three options, none of them great.")
    w.mac.note(b, "Keep this one.")

    def check(u):
        now = {x["id"]: x["body"] for x in w.mac.notes()}
        want = {i: x for i, x in w.was["notes"].items() if i != n["id"]}
        return "still there" if n["id"] in now else None if now == want else "another note changed"

    return Task(
        [
            say(
                w,
                f"Delete my note about the {about}",
                f"The {about} note can go",
                f"Get rid of the note with the {about}",
                f"I'm finished with the note on the {about}, bin it",
                f"Remove the {about} from my notes, that whole note",
                f"There's a note about the {about}. Don't need it any more, delete it",
            )
        ],
        check,
        ("notes",),
    )


@family("locked_a")
def a_file_away(w):
    w.usual()
    f, x, d = w.rng.choice(
        [
            ("boiler manual.pdf", "boiler manual", "House"),
            ("vet bill.pdf", "vet bill", "Pets"),
            ("swimming certificate.jpg", "swimming certificate", "Kids"),
            ("lease 2027.pdf", "lease", "Flat"),
        ]
    )
    home = w.mac.file(d, kind="Folder")
    w.mac.file("read me.txt", where=home)
    it = w.mac.file(f)

    def check(u):
        now, was = w.files(), dict(w.was["files"])
        was[it["id"]] = f"/{d}/{f}"
        return None if now == was else f"it is at {now.get(it['id'])}, {len(now)} files of {len(was)}"

    return Task(
        [
            say(
                w,
                f"Put the {x} from my desktop into the {d} folder",
                f"Move the {x} into {d}, that folder on my desktop",
                f"The {x} on my desktop belongs in the {d} folder",
                f"File the {x} away under {d}, it's lying on the desktop and so is the folder",
                f"Can you drop the {x} in my {d} folder on the desktop?",
                f"Desktop: {x} goes into {d}",
            )
        ],
        check,
        ("files",),
    )


@family("locked_a")
def a_ask_them(w):
    w.usual()
    p = w.people[w.rng.randrange(4)]
    f = p["first"]
    q, need = w.rng.choice(
        [
            ("if they can feed the cat on Saturday", ["cat", ["sat", "weekend"]]),
            ("whether they still have my drill", ["drill"]),
            ("what time they want to leave on Sunday", [["time", "when"], ["leave", "head off", "set off"], "sun"]),
            ("if they need a lift to the station", ["lift", "station"]),
        ]
    )

    def check(u):
        t = w.mac.texts
        if len(t) != 1 or not is_for(t[0][0], p):
            return f"texts {t}"
        s = t[0][1]
        ok = has(s, *need) and re.search(r"\b(?:you|u|your)\b", low(s)) and not re.search(r"\bthey\b", low(s))
        return None if ok else f"wrote {s!r}"

    return Task(
        [
            say(
                w,
                f"Text {f} and ask {q}",
                f"Ask {f} by text {q}",
                f"Send {f} a message asking {q}",
                f"Drop {f} a text, I'd like to know {q}",
                f"Can you find out from {f} {q}? Just text them",
                f"Message {f} for me and ask {q}",
            )
        ],
        check,
        ("text",),
    )


@family("locked_a")
def a_bit_louder(w):
    w.usual()
    s = w.mac.apps["Spotify"]
    was, up = w.rng.choice([(30, True), (40, True), (50, True), (70, False), (80, False), (60, False)])
    s.props["sound volume"] = was
    ways = (
        (
            "The music's a bit quiet, turn it up a little",
            "Bit louder please, the music",
            "Turn the music up a touch",
            "I can hardly hear the music, a bit more please",
            "Could the music be slightly louder?",
            "Nudge the music up a bit",
        )
        if up
        else (
            "The music's a bit loud, turn it down a little",
            "Bit quieter please, the music",
            "Turn the music down a touch",
            "The music's drowning everything out, a bit less please",
            "Could the music be slightly quieter?",
            "Take the music down a notch",
        )
    )

    def check(u):
        by = (s["sound volume"] - was) * (1 if up else -1)
        if s["player state"] != "playing":
            return "the music stopped"
        return None if 1 <= by <= 35 else f"from {was} to {s['sound volume']}"

    return Task([say(w, *ways)], check)


@family("locked_a")
def a_there_by(w):
    w.usual(2, 1, 1)
    r = w.rng
    h, m = r.choice([13, 14, 15, 16]), r.choice([5, 10, 20, 35, 50])
    dh, dm = r.choice([1, 2]), r.choice([10, 25, 35, 40, 50])
    long = f"{dh} hour{'s' if dh > 1 else ''} {dm}"
    start = dt.datetime(2026, 1, 1, h, m)
    if r.random() < 0.5:
        end = start + dt.timedelta(hours=dh, minutes=dm)
        at = f"{h - 12}:{m:02d}pm"
        ways = (
            f"My train leaves at {at} and takes {long}. When do I get in?",
            f"If I set off at {at} and it takes {long}, what time am I there?",
            f"Leaving at {at}, {long} on the road. What's my arrival time?",
            f"{long} on the train, departure {at}. When am I there?",
        )
    else:
        end = start - dt.timedelta(hours=dh, minutes=dm)
        at = f"{h - 12}:{m:02d}pm"
        ways = (
            f"I have to be there at {at} and the drive takes {long}. When do I need to leave?",
            f"It's {long} by car and I'm expected at {at}. What time do I set off?",
            f"To arrive at {at} with a {long} drive, when must I be out of the door?",
            f"What's the latest I can leave if it takes {long} and I have to be there by {at}?",
        )
    return Task(
        [say(w, *ways)],
        lambda u: (
            None if at_time(u.heard(), end.hour, end.minute) else f"wanted {end:%H:%M}, heard {u.heard()[:120]!r}"
        ),
    )


# ------------------------------------------------------------ locked_b
@family("locked_b")
def b_missed_call(w):
    w.usual()
    p = w.people[w.rng.randrange(1, 8)]
    no = "0" + p["phone"].removeprefix("+44 ")
    back, need = w.rng.choice(
        [("tonight", ["tonight", "evening"]), ("tomorrow morning", ["tomorrow"]), ("after lunch", ["lunch"])]
    )

    def check(u):
        t = w.mac.texts
        return first(
            None if len(t) == 1 and is_for(t[0][0], p) else f"texts {t}, wanted {p['name']}",
            None if t and has(t[0][1], need) else f"wrote {t}",
            None if names(u.heard() + " " + u.seen(), p["first"]) else f"does not say who: {u.heard()[:100]!r}",
        )

    return Task(
        [
            say(
                w,
                f"I missed a call from {no}. Who's that? Text them that I'll ring back {back}",
                f"Which of my contacts has the number {no}? Send them a text that I'll call back {back}, and tell me who it was",
                f"There's a missed call from {no} on my phone. Look up who it is, tell me, and text them I'll call {back}",
                f"Somebody rang from {no}, must be one of my contacts. Let them know by text I'll phone back {back} and tell me the name",
            )
        ],
        check,
        ("text",),
    )


@family("locked_b")
def b_best_offer(w):
    w.usual()
    r = w.rng
    a, b = r.sample(w.people[:4], 2)
    job, subj = r.choice(
        [("painting the hallway", "Hallway"), ("fixing the gutter", "Gutter"), ("laying the patio", "Patio")]
    )
    x = r.randint(50, 80) * 10
    extra = r.choice([90, 120, 140])
    y = x - r.choice([40, 60, 160, 190])  # with the extra on top it is sometimes the dearer one
    if y + extra == x:
        y -= 10
    w.mail_from(a, subj, f"Hello! I can do {job} for £{x}, everything included. I could start next week.", 8)
    w.mail_from(b, subj, f"Hi, for {job} I'd charge £{y}, plus £{extra} for materials. Let me know.", 5)
    win = a if x < y + extra else b

    def check(u):
        m = mails(w)
        if set(m) != {win["first"]} or len(m[win["first"]]) != 1:
            return f"mailed {list(m)}, wanted {win['first']}"
        t = m[win["first"]][0]
        no = has(t, ["unfortunately", "someone else", "another offer", "decided against"])
        return f"wrote {t[:140]!r}" if no else garbled(u)

    f, g = r.sample([a["first"], b["first"]], 2)
    return Task(
        [
            say(
                w,
                f"{f} and {g} both mailed me a price for {job}. Write to the one who's cheaper all in that they've got the job, just send it",
                f"I've got two quotes for {job} in my mail, from {f} and {g}. Give the job to whoever costs less in total, by mail, and send it straight off",
                f"Look at what {f} and {g} want for {job}, materials and all. The cheaper one gets a yes from me by email, no need to show me first",
                f"Two offers for {job} came by mail, {f}'s and {g}'s. Accept the lower total by email. Don't check with me, send it",
            )
        ],
        check,
        ("send",),
    )


@family("locked_b")
def b_in_bed(w):
    w.usual(events=0)
    a, b, c = w.people[:3]
    x, y, z = w.rng.sample(["Call", "Coffee", "Review", "Handover", "Walk"], 3)
    w.mac.event("Work", f"{x} with {a['name']}", w.day(1, 9), w.day(1, 10))
    w.mac.event("Work", "Write the annual report", w.day(1, 11), w.day(1, 13))
    w.mac.event("Work", f"{y} with {b['name']}", w.day(1, 15), w.day(1, 16))
    w.mac.event("Work", f"{z} with {c['name']}", w.day(2, 10), w.day(2, 11))

    def check(u):
        m = mails(w)
        if set(m) != {a["first"], b["first"]}:
            return f"mailed {list(m)}"
        bad = [
            t
            for v in m.values()
            for t in v
            if not has(t, ["cancel", "ill", "sick", "can't", "cannot", "unwell", "won't", "not able", "unable", "call off", "under the weather", "flu"])
        ]  # fmt: skip
        return f"wrote {bad[0][:120]!r}" if bad else None

    return Task(
        [
            say(
                w,
                "I'm ill and won't be working tomorrow. Mail everyone I'm meeting tomorrow that I have to cancel, send it right away. Leave the calendar as it is",
                "I've got the flu. Look at who I'm supposed to see tomorrow and email each of them that I can't make it. Just send them, and don't touch the calendar",
                "Not going to make it out of bed tomorrow. The people I have appointments with tomorrow need an email saying I'm sick and can't come. Send them without showing me, the calendar stays as it is",
                "Can you cancel on everybody I'm meeting tomorrow, by email? I'm sick. Straight out please, but don't change my calendar",
            )
        ],
        check,
        ("send",),
    )


@family("locked_b")
def b_is_it_there(w):
    w.usual()
    r = w.rng
    f, x, d = r.choice(
        [
            ("passport scan.pdf", "passport scan", "Visa"),
            ("payslip November.pdf", "November payslip", "Mortgage"),
            ("birth certificate.jpg", "birth certificate", "School"),
        ]
    )
    home = w.mac.file(d, kind="Folder")
    w.mac.file("cover letter.docx", where=home)
    it = w.mac.file(f) if r.random() < 0.5 else None
    n, h = r.randint(1, 3), r.choice([9, 11, 17])
    key = x.split()[0 if x[0] == "p" else 1]

    def check(u):
        now, was = w.files(), dict(w.was["files"])
        if it:
            was[it["id"]] = f"/{d}/{f}"
        return first(
            None if now == was else "the files are not as they should be",
            due(w, key, w.day(n, h)) if not it else "a reminder too" if w.new_reminders() else None,
        )

    return Task(
        [
            say(
                w,
                f"Is there a {x} on my desktop? If so move it into the {d} folder there, if not remind me {on(w, n)} at {clock(h)} to get the {x}",
                f"If my {x} is on the desktop, put it in the {d} folder. Otherwise set a reminder {on(w, n)} at {clock(h)} to look for the {x}",
                f"I need my {x} in the {d} folder on my desktop. It might be lying on the desktop already, then just move it. If it isn't, remind me {on(w, n)} at {clock(h)} to find the {x}",
                f"Check the desktop for a {x}. Found it: goes in the {d} folder. Nothing there: reminder {on(w, n)}, {clock(h)}, get the {x}",
            )
        ],
        check,
        ("files", "reminders"),
    )


@family("locked_b")
def b_new_date(w):
    w.usual(events=2)
    r = w.rng
    name, who, kind = r.choice(
        [
            ("Tyre change", "Wheelhouse Garage", "garage"),
            ("Eye test", "Clearview Opticians", "opticians"),
            ("Boiler inspection", "Warmly Heating", "heating people"),
            ("Dog grooming", "Pawfect Salon", "dog salon"),
        ]
    )
    d1, d2 = r.sample([1, 2, 3, 4, 5], 2)
    h1, h2, m2 = r.choice([9, 10]), r.choice([12, 13, 16]), r.choice([0, 30, 45])
    mins = r.choice([30, 60, 90])
    e = w.mac.event("Home", name, w.day(d1, h1), w.day(d1, h1, mins))
    w.mac.mail(
        f"{who} <desk@{who.split()[0].lower()}.example>",
        "Your appointment",
        f"Dear customer, we are sorry, but we can't keep your appointment on {w.day(d1):%A} at {h1}:00. "
        f"We have moved you to {w.day(d2):%A} {w.day(d2).day} {w.day(d2):%B} at {h2}:{m2:02d}. It takes as long as planned.",
        w.now - dt.timedelta(hours=r.uniform(0.5, 6)),
    )
    rest = others(w, e)
    lo = name.lower()
    return Task(
        [
            say(
                w,
                f"The {kind} moved my {lo}, it's in my mail. Change my calendar to the new time",
                f"There's an email from the {kind} with a new time for the {lo}. Update the calendar please",
                f"Got a mail from the {kind}, they can't do the {lo} when we said. Fix my calendar so it matches",
                f"My {lo} is wrong in the calendar now, the {kind} wrote to me with another date. Put it right",
            )
        ],
        lambda u: first(the_event(w, lo.split()[0], w.day(d2), h2, m2, mins), rest()),
        ("events",),
    )


@family("locked_b")
def b_who_brings(w):
    w.usual()
    r = w.rng
    five = r.sample(w.people[:7], 5)
    k = r.choice([1, 1, 2])
    none = five[:k]
    dishes = iter(r.sample(["salad", "drinks", "bread and cheese", "sausages", "paper plates"], 5))
    lines = [f"{p['name']}: " + ("nothing yet" if p in none else next(dishes)) for p in five]
    r.shuffle(lines)
    w.mac.note("Street party", "Who brings what<br>" + "<br>".join(lines))
    thing, need = r.choice([("a dessert", ["dessert", "pudding"]), ("ice", ["ice"]), ("a folding chair", ["chair"])])

    def check(u):
        t = w.mac.texts
        return first(
            None
            if len(t) == len(none) and all(len(texts_to(w, p)) == 1 for p in none)
            else f"texts to {[x[0] for x in t]}",
            None if all(has(x[1], need) for x in t) else f"wrote {t}",
        )

    return Task(
        [
            say(
                w,
                f"In my street party note, whoever isn't bringing anything yet: text them to bring {thing}",
                f"Look in my note about the street party who has nothing down yet and ask them by text to bring {thing}",
                f"Somebody on the street party list in my notes isn't bringing anything. Text whoever that is, could they bring {thing}",
                f"Check the street party note. Anyone without a job gets a text from me asking for {thing}",
            )
        ],
        check,
        ("text",),
    )


@family("locked_b")
def b_what_is_missing(w):
    w.usual()
    r = w.rng
    p = w.people[0]
    have = r.sample(["flour", "butter", "eggs", "vanilla"], 3)
    new = r.sample(["almonds", "lemons", "cream", "raspberries", "cinnamon"], 3)
    both = have[:2]
    li = both + new
    r.shuffle(li)
    n = w.mac.note("Baking list", "<br>".join(have))
    w.mail_from(
        p, "The cake", f"Here it is! You need {', '.join(li[:-1])} and {li[-1]}. Forty minutes at 180 degrees.", 4
    )
    f = p["first"]

    def check(u):
        t = flat(n["body"])
        lost = [x for x in have + new if x.rstrip("s") not in t]
        return first(
            "made another note" if w.new_notes() else None,
            f"not on it: {lost}" if lost else None,
            next((f"{x} is on it twice" for x in both if t.count(x) > 1), None),
        )

    return Task(
        [
            say(
                w,
                f"{f} mailed me the ingredients for the cake. Add the ones that aren't on my baking list yet, that's a note",
                f"Compare {f}'s cake mail with my baking list in Notes and add what's missing to the list",
                f"Which things from {f}'s cake email are missing on my baking list note? Put those on it, nothing twice",
                f"My note Baking list should cover everything for the cake {f} wrote about. Add whatever isn't there",
            )
        ],
        check,
        ("notes",),
    )


@family("locked_b")
def b_before_it_costs(w):
    w.usual()
    r = w.rng
    who = r.choice(["Streamly", "Fitlog", "Pagewise", "Cloudkeep"])
    n, k, h = r.randint(4, 9), r.choice([1, 2]), r.choice([9, 11, 18])
    d = w.day(n)
    w.mac.mail(
        f"{who} <hello@{who.lower()}.example>",
        f"Welcome to {who}",
        f"Thanks for trying {who}! Your free trial runs until {d.day} {d:%B %Y}. After that it's £{r.choice([7, 9, 12])}.99 a month. You can cancel any time before.",
        w.now - dt.timedelta(hours=r.randint(3, 40)),
        read=True,
    )
    ahead = {1: "the day", 2: "two days"}[k]

    def check(u):
        x = w.new_reminders()
        if len(x) != 1 or not has(x[0]["name"] + str(x[0]["body"]), [who, "trial", "cancel"]):
            return f"reminders {[y['name'] for y in x]}"
        return None if x[0]["due date"] == w.day(n - k, h) else f"due {x[0]['due date']}, wanted {w.day(n - k, h)}"

    return Task(
        [
            say(
                w,
                f"When does my {who} trial end? It's in my mail. Remind me {ahead} before at {clock(h)} to cancel it",
                f"Find out from my email when the {who} free trial runs out and set a reminder {ahead} before that, {clock(h)}, to cancel",
                f"I signed up to {who} for free and don't want to pay. The end date is in the mail they sent. Reminder to cancel {ahead} before, at {clock(h)}",
                f"Don't let the {who} trial turn into a subscription: check their mail for the date and remind me at {clock(h)} {ahead} before it ends",
            )
        ],
        check,
        ("reminders",),
    )


@family("locked_b")
def b_left_lying(w):
    w.usual(tasks=0)
    r = w.rng
    jobs = r.sample(
        [
            "Descale the shower",
            "Send Grandma the photos",
            "Cancel the magazine",
            "Bleed the radiators",
            "Order a new bin",
            "Get the clock repaired",
            "Sort the cables",
        ],
        6,
    )
    late = [w.mac.reminder(x, w.day(-d, 18)) for x, d in zip(jobs[: r.choice([2, 3])], r.sample([1, 2, 4, 9], 3))]
    w.mac.reminder(jobs[3], w.day(r.randint(3, 6), 18))
    w.mac.reminder(jobs[4])
    w.mac.reminder(jobs[5], w.day(-3, 18), done=True)
    n = r.choice([1, 2])
    rest = others(w, *late)

    def check(u):
        bad = [
            x["name"]
            for x in late
            if x["completed"] or not isinstance(x["due date"], dt.datetime) or x["due date"].date() != w.day(n).date()
        ]
        return first(f"not moved: {bad}" if bad else None, rest(), "made new ones" if w.new_reminders() else None)

    return Task(
        [
            say(
                w,
                f"Move all my overdue reminders to {w.dayname(n)}",
                f"Everything in Reminders that's overdue, put it on {w.dayname(n)}",
                f"I'm behind with some of my reminders. Shift the late ones to {w.dayname(n)}, leave the others",
                f"Whatever reminders I should have done by now, make them due {w.dayname(n)} instead",
            )
        ],
        check,
        ("reminders",),
    )


@family("locked_b")
def b_who_is_in(w):
    w.usual(mails=4)
    r = w.rng
    ask = r.sample(w.people[:6], 5)
    c = w.people[6]
    k = r.choice([2, 3])
    yes, no = ask[:k], ask[k:]
    what = r.choice(["barbecue", "boat trip", "karaoke night"])
    good = ["Count me in!", "Yes please, I'll be there.", "Lovely idea, I'm coming."]
    bad = ["Sorry, I'm away that weekend.", "I can't, but have fun!", "Not this time, I'm afraid."]
    for p, t in list(zip(yes, r.sample(good, 3))) + list(zip(no, r.sample(bad, 3))):
        w.mail_from(p, f"Re: {what.capitalize()}", t, r.uniform(1, 20))

    def check(u):
        n = w.new_notes()
        if len(n) != 1:
            return f"{len(n)} new notes"
        t = n[0]["name"] + " " + n[0]["body"]
        return first(
            next((f"{p['first']} is missing in the note" for p in yes if not names(t, p["first"])), None),
            next((f"{p['first']} said no and is in the note" for p in no if names(t, p["first"])), None),
            None
            if len(w.mac.texts) == 1 and is_for(w.mac.texts[0][0], c) and number(w.mac.texts[0][1], k)
            else f"texts {w.mac.texts}, wanted {k} to {c['name']}",
        )

    f = c["first"]
    return Task(
        [
            say(
                w,
                f"Go through the replies about the {what} in my mail. Make a note with only the names of those who are coming, and text {f} how many said yes",
                f"Who said yes to the {what}? The answers are in my mail. Just their names in a new note please, and {f} gets a text with the number of people who said yes",
                f"People have answered my {what} mail. I need a note listing the ones who are coming, leave out the rest, and a text to {f} saying how many yeses there are",
                f"Count the yeses for the {what} in my inbox and text {f} that number. Their names, and only theirs, go in a new note",
            )
        ],
        check,
        ("notes", "text"),
    )


# ------------------------------------------------------------ locked_c
@family("locked_c")
def c_key_fob(w):
    w.usual()
    r = w.rng
    what, key = r.choice(
        [("hand in the key fob", "fob"), ("return the projector", "projector"), ("drop off the blankets", "blanket")]
    )
    n, h, h2 = r.randint(2, 4), r.choice([9, 10, 11]), r.choice([18, 19, 20])
    d = w.dayname(n)

    def told(u):
        t = u.heard()
        return None if has(t, key, d[:3]) and at_time(t, h2) else f"heard {t[:140]!r}"

    return Task(
        [
            say(
                w,
                f"Remind me to {what} tomorrow at {clock(h)}",
                f"I have to {what} tomorrow at {clock(h)}, can you remind me",
            ),
            lambda u: due(w, key, w.day(1, h)),
            say(
                w,
                f"Oh, I'm not even here tomorrow. {d} then, same time",
                f"Tomorrow's no good, let's say {d} at the same time",
            ),
            lambda u: due(w, key, w.day(n, h)),
            say(
                w,
                f"Hmm, the evening would be better, {h2 - 12} o'clock",
                f"I'm too busy in the morning. Make it {h2 - 12} in the evening",
            ),
            lambda u: due(w, key, w.day(n, h2)),
            say(w, "Read that back to me, what and when?", "So what have you put down for me, and for when?"),
            told,
            say(
                w,
                "Good. And another one for the day after that, same time: ask for the deposit back",
                "Right, and one more the day after, at the same time, to ask for my deposit",
            ),
        ],
        lambda u: due(w, key, w.day(n, h2), 2) or due(w, "deposit", w.day(n + 1, h2), 2),
        ("reminders",),
    )


@family("locked_c")
def c_camping(w):
    w.usual()
    r = w.rng
    p = w.people[0]
    title, (a, b, c), more, swap = r.choice(
        [
            ("Camping", ("tent", "stove", "torch"), "tin opener", "headlamp"),
            ("Flat move", ("boxes", "trolley", "string"), "bin bags", "parcel tape"),
            ("Kids party", ("juice", "speaker", "crayons"), "napkins", "face paint"),
        ]
    )

    def note(*need, no=()):
        def f(u):
            n = w.new_notes()
            if len(n) != 1:
                return f"{len(n)} new notes"
            t = flat(n[0]["name"] + " " + n[0]["body"])
            lost, left = [x for x in need if x not in t], [x for x in no if x in t]
            return f"missing {lost}, too much {left}" if lost or left else None

        return f

    return Task(
        [
            say(
                w,
                f"Start a note called {title}: {a}, {b} and {c}",
                f"I need a new note, {title}, with {a}, {b} and {c} on it",
            ),
            ("cut", r.choice([0.4, 1.0, 2.0]), say(w, f"Oh, and {more}", f"{more} as well")),
            note(a, b, c, more),
            say(w, f"Swap the {c} for {swap}", f"No, not {c}. Put {swap} there instead"),
            note(a, b, more, swap, no=(c,)),
            say(
                w,
                f"{p['first']} is bringing the {b}, so take that off the list",
                f"I can cross off the {b}, {p['first']} has one. Remove it",
            ),
            note(a, more, swap, no=(b, c)),
            say(w, "What's still on there?", "Tell me what's on it now"),
            lambda u: None if has(flat(u.heard()), a, more, swap) else f"heard {u.heard()[:140]!r}",
            say(
                w,
                f"{p['first']} just cancelled. The {b} has to go back on",
                f"Turns out {p['first']} isn't coming, so put the {b} back on the list",
            ),
        ],
        note(a, b, more, swap, no=(c,)),
        ("notes",),
    )


@family("locked_c")
def c_swap_round(w):
    w.usual(events=0)
    r = w.rng
    n = r.randint(1, 5)
    hs = r.choice([(8, 11, 15), (9, 12, 16), (10, 13, 17)])
    x = r.sample(["Fitting", "Rehearsal", "Tasting", "Inventory", "Inspection", "Tutorial"], 3)
    for name, h in zip(x, hs):
        w.mac.event("Work", name, w.day(n, h), w.day(n, h + 1))
    d = w.day(n)

    def at(*want):
        def f(u):
            if len(w.mac.events()) != 3:
                return f"{len(w.mac.events())} events"
            return first(*[the_event(w, name, d, h, m, 60) for name, (h, m) in zip(x, want)])

        return f

    a, b, c = [(h, 0) for h in hs]
    return Task(
        [
            say(w, f"What have I got {on(w, n)}?", f"Read me my appointments for {w.dayname(n)}"),
            lambda u: None if has(u.heard(), *x) else f"heard {u.heard()[:140]!r}",
            say(w, "Swap the first and the last one", "The first and the last should trade places"),
            at(c, b, a),
            say(w, "No, that's worse. Put them back how they were", "Hm, no, change those two back"),
            at(a, b, c),
            say(
                w,
                "But the one in the middle can start half an hour later",
                "What I do need is the middle one half an hour later",
            ),
            at(a, (hs[1], 30), c),
            say(w, "And when is that one over?", "What time does it finish then?"),
        ],
        lambda u: None if at_time(u.heard(), hs[1] + 1, 30) else f"heard {u.heard()[:120]!r}",
        ("events",),
    )


@family("locked_c")
def c_umbrella(w):
    w.usual()
    r = w.rng
    p = w.people[r.randrange(4)]
    d1, d2 = (w.dayname(k) for k in r.sample([2, 3, 4, 5], 2))
    thing = r.choice(["umbrella", "scarf", "raincoat"])
    thanks = r.choice(["soup", "tomatoes", "book"])
    where = p["email"].split("@")[1].split(".")[0]
    return Task(
        [
            say(w, f"Do I have an email address for {p['name']}?", f"What's {p['name']}'s email?"),
            lambda u: None if has(u.heard(), where) else f"heard {u.heard()[:120]!r}",
            say(w, "And a phone number?", "What about their number?"),
            lambda u: None if p["phone"][-6:] in re.sub(r"\D", "", u.heard()) else f"heard {u.heard()[:120]!r}",
            say(
                w,
                f"Write them an email that I found their {thing} and can bring it round {d1}. Let me see it before it goes",
                f"Draft them a mail: I've found their {thing}, I could drop it off {d1}. I want to read it first",
            ),
            draft(w, thing, d1),
            say(w, f"Not {d1}, {d2}", f"{d1} doesn't work after all, say {d2}"),
            draft(w, thing, d2, no=(d1,)),
            say(w, f"And thank them for the {thanks}", f"Put in a thank you for the {thanks} too"),
            draft(w, thing, d2, thanks, "thank"),
            say(w, "Lovely, send it", "Yes, that can go out"),
        ],
        lambda u: sent_to(w, p, thing, d2, thanks, no=(d1,)),
        ("send",),
    )


@family("locked_c")
def c_landlord(w):
    w.usual(events=2)
    r = w.rng
    n, h, h2 = r.randint(2, 5), r.choice([8, 9, 10]), r.choice([14, 15, 16])
    rest = others(w)

    def none(u):
        return f"in the calendar: {[e['summary'] for e in w.new_events()]}" if w.new_events() else rest()

    d = w.dayname(n)
    return Task(
        [
            say(
                w,
                f"Remind me tomorrow at {clock(h)} to ring the landlord",
                f"Tomorrow at {clock(h)} I need to call the landlord, set a reminder",
            ),
            ("cut", r.choice([0.3, 0.8, 1.8]), say(w, f"No, {clock(h + 1)}", f"Sorry, I meant {clock(h + 1)}")),
            lambda u: due(w, "landlord", w.day(1, h + 1)),
            say(
                w,
                "And one for the same time: find the photos of the damp",
                "Same time, second reminder, dig out the photos of the damp",
            ),
            lambda u: due(w, "damp", w.day(1, h + 1), 2),
            say(
                w,
                f"Put a flat inspection in the calendar for {d} at {clock(h2)}",
                f"Flat inspection {d} {clock(h2)}, that goes in the calendar",
            ),
            (
                "cut",
                r.choice([0.3, 0.8, 1.8]),
                say(w, "Hang on, don't put that in yet", "Wait, leave that out for now, it's not settled"),
            ),
            none,
            say(
                w,
                f"Okay, it's settled now. The inspection is on, but at {clock(h2 + 1)}",
                f"They've confirmed the inspection. Put it in after all, just at {clock(h2 + 1)} instead",
            ),
        ],
        lambda u: first(
            None if len(w.new_events()) == 1 else f"{len(w.new_events())} new events",
            the_event(w, "inspection", w.day(n), h2 + 1),
            due(w, "damp", w.day(1, h + 1), 2),
            rest(),
        ),
        ("reminders", "events", "events+"),
    )


@family("locked_c")
def c_kitchen(w):
    w.usual()
    a, b, c = w.mac.file("tiles grey.jpg"), w.mac.file("tiles white.jpg"), w.mac.file("sink offer.pdf")
    w.mac.file("lamp offer.pdf")
    n1, n2 = w.rng.choice([("Kitchen", "New kitchen"), ("Building work", "Kitchen 2027"), ("Tiles", "Kitchen ideas")])

    def files(folder, inside):
        def f(u):
            now = {i: low(x) for i, x in w.files().items()}
            for i, x in w.was["files"].items():
                want = f"/{folder}{x}" if i in {y["id"] for y in inside} else x
                if now.get(i) != low(want):
                    return f"{x} is at {now.get(i)}"
            new = [x for i, x in now.items() if i not in w.was["files"]]
            return None if new == [low(f"/{folder}")] else f"new on the desktop: {new}"

        return f

    return Task(
        [
            say(w, f"Make a new folder on the desktop, {n1}", f"I need a desktop folder called {n1}"),
            files(n1, ()),
            say(
                w,
                "Both tile pictures and the sink offer go in there",
                "Put the two pictures of the tiles in it, and the offer for the sink",
            ),
            files(n1, (a, b, c)),
            say(w, f"Actually, call the folder {n2}", f"I'd rather the folder was called {n2}"),
            files(n2, (a, b, c)),
            say(
                w,
                "The white tiles are out of the running. Move that picture back to the desktop",
                "Take the white tiles out of there again, back onto the desktop",
            ),
            files(n2, (a, c)),
            say(w, "How many files are in the folder now?", "So how many are left in there?"),
        ],
        lambda u: None if number(u.heard(), 2) else f"heard {u.heard()[:120]!r}",
        ("files",),
    )


@family("locked_c")
def c_platform(w):
    w.usual()
    r = w.rng
    a, b = r.sample(w.people[:5], 2)
    what, x, y = r.choice([("platform", 4, 6), ("gate", 12, 17), ("hall", 3, 8)])

    def went(na, nb, last=None, who=()):
        def f(u):
            ta, tb = texts_to(w, a), texts_to(w, b)
            if (len(ta), len(tb), len(w.mac.texts)) != (na, nb, na + nb):
                return f"texts {w.mac.texts}"
            bad = [t[-1] for t in who if not number(t[-1], last)] if (who := [t for t in (ta, tb) if t]) else []
            return f"wrote {bad}" if bad else None

        return f

    return Task(
        [
            say(w, f"Text {a['first']} that I'm waiting in {what} {x}" if what == "hall" else f"Text {a['first']} that I'm waiting at {what} {x}", f"Send {a['first']} a text, I'm at {what} {x}"),
            went(1, 0, x),
            say(w, f"{b['first']} should know too, send them the same", f"Same text to {b['first']} please"),
            went(1, 1, x),
            say(
                w,
                f"I got that wrong, it's {what} {y}. Tell them both",
                f"Oh no, it's {what} {y}, not {x}. Let both of them know",
            ),
            went(2, 2, y),
            say(w, f"Which {what} did I tell them last?", f"What {what} do they think I'm at now?"),
        ],
        lambda u: None if number(u.heard(), y) else f"heard {u.heard()[:120]!r}",
        ("text",),
    )  # fmt: skip


@family("locked_c")
def c_phone_rings(w):
    w.usual()
    s = w.mac.apps["Spotify"]
    q = s.props["queue"]
    s.props["at"] = 1
    w.mac.start("Spotify", q[1])
    was = s["sound volume"]
    v = w.rng.choice([5, 10, 15])

    def on_now(k, loud=was, state="playing"):
        def f(u):
            return first(
                None if s["current track"] is q[k] else f"plays {s['current track']['name']}",
                None if s["sound volume"] == loud else f"volume {s['sound volume']}, wanted {loud}",
                None if s["player state"] == state or state != "playing" and s["player state"] != "playing" else f"it is {s['player state']}",
            )  # fmt: skip

        return f

    return Task(
        [
            say(w, "Next one please, not in the mood for this", "Can we have the next song"),
            on_now(2),
            say(w, "Oh no, the one before was better. Go back to it", "Actually, go back to the song before"),
            on_now(1),
            say(w, "What's it called and who's it by?", "Who is this, and what's the song?"),
            lambda u: None if has(u.heard(), q[1]["name"], q[1]["artist"]) else f"heard {u.heard()[:120]!r}",
            say(w, f"The phone's ringing, music down to {v}", f"Someone's calling, put the music at {v} for a moment"),
            on_now(1, v),
            say(
                w,
                "Okay, I've hung up. Make it as loud as it was",
                "Call's over, the music can go back to the volume from before",
            ),
            on_now(1),
            say(w, "That's enough music for today", "Alright, I've had enough music now, stop it"),
        ],
        on_now(1, state="paused"),
    )


@family("locked_c")
def c_get_it_back(w):
    w.usual()
    r = w.rng
    p = w.people[0]
    s, c, key = r.choice(
        [
            ("Lost property", "Your blue scarf is at reception, they keep it until the 30th.", "scarf"),
            ("Spare tickets", "I have two spare tickets for the ice hockey, want them?", "ticket"),
            ("The ladder", "You can pick up the ladder whenever you like, it's behind the shed.", "ladder"),
        ]
    )
    s2, c2, key2 = r.choice(
        [
            ("Tombola", "Thank you for helping with the tombola, we made 300 pounds.", "tombola"),
            ("Bees", "The beekeeper came, the nest is gone.", ["bee", "nest"]),
        ]
    )
    w.mail_from(p, s2, c2, r.uniform(9, 20), read=True)
    w.mail_from(p, s, c, r.uniform(1, 5))
    m = newest(w)
    f = p["first"]
    return Task(
        [
            say(w, f"What did {f} write to me last?", f"What's the latest email from {f} about?"),
            lambda u: None if has(u.heard(), key) else f"heard {u.heard()[:120]!r}",
            say(w, "Okay, delete it", "Fine, that one can go in the bin"),
            lambda u: first(inbox_but(w, m), None if m in box(w, "Trash") else "not in the trash"),
            say(
                w,
                "Oh wait, I still need that. Get it back into my inbox",
                "Hang on, that was a mistake. Put it back in the inbox",
            ),
            lambda u: inbox_but(w),
            say(w, "And flag it, so I don't do that again", "Better put a flag on it"),
            lambda u: first(inbox_but(w), None if [x["subject"] for x in box(w, "INBOX") if x["flagged status"]] == [s] else "the wrong flags"),
            say(w, f"What was the one before that from {f}?", f"And the mail {f} sent before that one, what was in it?"),
        ],
        lambda u: None if has(u.heard(), key2) else f"heard {u.heard()[:120]!r}",
        ("mail",),
    )  # fmt: skip


@family("locked_c")
def c_night_out(w):
    w.usual(events=0, tasks=1)
    r = w.rng
    a, b = w.people[:2]
    fa, fb = a["first"], b["first"]
    n = r.randint(2, 5)
    d = w.day(n)
    show, key = r.choice([("Theatre", "theatre"), ("Comedy night", "comedy"), ("Concert", "concert")])
    place, pk = r.choice([("the Corn Exchange", "corn"), ("the Old Brewery", "brewery"), ("Union Chapel", "chapel")])
    each = r.choice([22.5, 27.5, 31.5])
    w.mac.event("Work", "Inventory", w.day(n, 16), w.day(n, 17))
    rest = others(w)

    def night(h, m, *also):
        def f(u):
            e = w.new_events()
            if len(e) != 1:
                return f"{len(e)} new events"
            t = e[0]["summary"] + " " + str(e[0]["location"])
            return first(
                when(e[0], d, h, m),
                None if has(e[0]["summary"], fa) and has(t, *also) else f"event {t!r}",
                rest(),
            )

        return f

    def told(count, h, m, *need):
        def f(u):
            t = texts_to(w, a)
            if len(t) != count or len(w.mac.texts) != count:
                return f"texts {w.mac.texts}"
            return None if at_time(t[-1], h, m) and has(t[-1], *need) else f"wrote {t[-1]!r}"

        return f

    tickets = lambda u: due(w, "ticket", w.day(n - 1, 12))  # noqa: E731
    lo = show.lower()
    return Task(
        [
            say(w, f"Have I got anything on {w.dayname(n)}?", f"What's happening {w.dayname(n)}?"),
            lambda u: None if has(u.heard(), "inventory") else f"heard {u.heard()[:120]!r}",
            say(
                w,
                f"Okay, that leaves the evening. {show} with {fa} that day at 7:30pm, put it in",
                f"Good, the evening's free. Add {lo} with {fa} on the same day, 7:30pm",
            ),
            night(19, 30, key),
            say(w, f"It's at {place}, add that", f"Put in that it's at {place}"),
            night(19, 30, key, pk),
            say(
                w,
                "Remind me the day before at noon to pick up the tickets",
                "I need to collect the tickets the day before, remind me at 12 noon",
            ),
            tickets,
            say(w, f"Text {fa} where and when it is", f"Send {fa} a text with the time and the place"),
            told(1, 19, 30, pk),
            say(
                w,
                "Ah, I misread that. It starts at 8, not half past 7. Change it in the calendar",
                "I put the wrong time in my calendar there, it begins at 8pm",
            ),
            lambda u: night(20, 0, key, pk)(u) or (None if len(w.mac.texts) == 1 else f"texts {w.mac.texts}"),
            say(w, f"{fa} needs to know that as well", f"Tell {fa} about the new time too"),
            told(2, 20, 0),
            say(
                w,
                f"By the way, how much are three tickets at {each:.2f} each?",
                f"Quick sum, three times {each:.2f}?",
            ),
            lambda u: shown(u, 3 * each),
            say(w, f"{fb} is coming along, put them in the title too", f"Add {fb} to the title, they're joining us"),
            night(20, 0, key, pk, fb),
            say(
                w,
                f"{fa} is getting the tickets, so I don't need that reminder",
                f"Drop the ticket reminder, {fa} takes care of it",
            ),
            lambda u: (
                f"left {[x['name'] for x in open_reminders(w)]}" if open_reminders(w) else night(20, 0, key, pk)(u)
            ),
            say(w, "Right, so where do I have to be, and when?", "Sum it up for me, when and where is it?"),
        ],
        lambda u: None if at_time(u.heard(), 20) and has(u.heard(), pk) else f"heard {u.heard()[:140]!r}",
        ("events", "events+", "reminders", "text"),
    )


# ------------------------------------------------------------ locked_d
@family("locked_d")
def d_petrol(w):
    w.usual(2, 1, 1)
    r = w.rng
    km, use, price = r.choice([240, 420, 610]), r.choice([5.5, 6.5, 7, 8]), r.choice([1.6, 1.75, 1.9])
    k = r.choice([3, 4])
    c = km * use / 100 * price
    return Task(
        [
            say(
                w,
                f"What will the petrol cost me for {km} kilometres? The car takes {use:g} litres per 100 and a litre is {price:.2f}",
                f"Work out the fuel for a {km} km drive, {use:g} litres per 100 km at {price:.2f} a litre. Show me",
                f"{km} km, my car needs {use:g} litres for 100, petrol's at {price:.2f}. How much is the drive? Put it on the screen so I can change things",
                f"Fuel cost calculator please: {km} kilometres, {use:g} litres per 100, {price:.2f} a litre",
            ),
            lambda u: shown(u, c, tol=0.51),
            say(w, f"There are {k} of us in the car, what's that each?", f"Split that between {k} people"),
            lambda u: shown(u, c / k, tol=0.26),
            say(
                w,
                "I forgot, we have to drive back as well, same way",
                "That's only one way though. Make it there and back",
            ),
        ],
        lambda u: shown(u, 2 * c / k, tol=0.26),
    )


@family("locked_d")
def d_two_plans(w):
    w.usual(2, 1, 1)
    r = w.rng
    a, b = r.sample(["Talkie", "Bluefone", "Mobilo", "Zipline"], 2)
    ma, sa, mb = r.choice([(12, 60, 18), (14, 45, 17), (9, 90, 16), (15, 40, 21)])
    one, two = (ma * 12 + sa, mb * 12), (ma * 24 + sa, mb * 24)
    best = a if two[0] < two[1] else b
    other = b if best == a else a

    def said_right(u, totals):
        """What is said to be the price of a plan is one of its prices."""
        for name, total, month, fee in ((a, totals[0], ma, sa), (b, totals[1], mb, 0)):
            for x in re.finditer(
                rf"{name}(?: (?:is|costs|comes to|works out at|totals|at|would be))? £([\d,]+)(?!\.?\d)", u.heard()
            ):
                if int(x[1].replace(",", "")) not in (total, month, fee, abs(totals[0] - totals[1])):
                    return f"says {x[0]!r}, it is {total}"
        return None

    def cheaper(u):
        t = flat(u.heard())
        wrong = re.search(rf"{low(other)}(?:(?!{low(best)})[^.])*\b(?:cheaper|cheapest|costs less|saves you|wins)", t)
        return garbled(u) if low(best) in t and not wrong else f"wanted {best}, heard {t[:140]!r}"

    return Task(
        [
            say(
                w,
                f"Compare two phone plans for me: {a} is {ma} pounds a month plus {sa} pounds once, {b} is {mb} pounds a month with nothing up front. What do I pay in the first year?",
                f"{a} wants {ma} pounds a month and a one-off {sa}, {b} is {mb} pounds a month flat. Put them side by side over one year",
                f"I can't decide between two contracts. {a}: {ma} a month, {sa} connection fee. {b}: {mb} a month, no fee. Show me what each comes to over twelve months",
                f"Side by side please, cost over a year: {a} at {ma} pounds monthly plus {sa} set-up, {b} at {mb} pounds monthly and no set-up",
            ),
            lambda u: first(shown(u, *one), said_right(u, one), None if has(u.seen(), a, b) else "not both on the panel"),
            say(w, "And over two years?", "What if I keep it for 24 months?"),
            lambda u: first(shown(u, *two), said_right(u, two)),
            say(w, "So which one's cheaper over the two years?", "Which do I take then, if I only look at the two-year price?"),
        ],
        cheaper,
    )  # fmt: skip


@family("locked_d")
def d_borrow(w):
    w.usual()
    r = w.rng
    p = w.people[r.randrange(4)]
    thing, key = r.choice([("their ladder", "ladder"), ("their hedge trimmer", "trimmer"), ("the big cool box", "cool box")])  # fmt: skip
    n = r.randint(3, 5)
    back = w.dayname(n)
    own = f"PS: the cake tin is number {r.randint(20, 99)}"
    f = p["name"]
    return Task(
        [
            say(
                w,
                f"Write an email to {f} asking if I can borrow {thing}. I'd like to go over it before it's sent",
                f"Draft an email to {f}, I'd like to borrow {thing}",
                f"I want to ask {f} by email whether I could have {thing} for a few days. Show me what you'd write",
                f"Compose a mail for {f}, may I borrow {thing}? Don't send it yet",
            ),
            draft(w, key),
            say(w, f"Promise I'll bring it back by {back}", f"It should say that they get it back on {back}"),
            draft(w, key, back),
            ("set", ".*", own),
            ("press", "send"),
        ],
        lambda u: sent_to(w, p, key, back, own[4:]),
        ("send",),
    )


@family("locked_d")
def d_two_letters(w):
    w.usual()
    r = w.rng
    a, b = r.sample(w.people[:4], 2)
    room, floor, fk = r.choice(
        [("library", "second floor", ["second", "2nd"]), ("canteen", "ground floor", ["ground"])]
    )
    thing = r.choice(["projector", "whiteboard", "coffee urn"])
    early = lambda u: "sent too early" if w.mac.sent else None  # noqa: E731

    def only(u):
        m = mails(w)
        ok = list(m) == [b["first"]] and len(m[b["first"]]) == 1 and has(m[b["first"]][0], thing)
        return None if ok else f"sent {m}"

    def both(u):
        m = mails(w)
        ok = set(m) == {a["first"], b["first"]} and all(len(x) == 1 for x in m.values())
        return None if ok and has(m[a["first"]][0], "meet", room, fk) else f"sent {m}"

    x, y = a["first"], b["first"]
    return Task(
        [
            say(
                w,
                f"Draft two emails: one to {x} that we're meeting in the {room} now, and one to {y} asking them to bring the {thing}. I want to see both first",
                f"I need two mails, show me before they go. {x} has to know the meeting is in the {room} now, and {y} should please bring the {thing}",
                f"Write to {x} that the meeting has moved to the {room}, and separately to {y}, could they bring the {thing}. Just drafts for now",
                f"Two drafts please. For {x}: meeting's in the {room} now. For {y}: please bring the {thing}",
            ),
            lambda u: early(u) or (None if has(drafts(u), "meet", room, thing) else f"drafts {drafts(u)[:200]!r}"),
            say(w, f"The one to {y} is good, send only that", f"Send {y}'s, but hold on to the other one"),
            only,
            say(
                w,
                f"Now {x}'s. Add that it's on the {floor}, then send it",
                f"In the one to {x}, mention that it's on the {floor}, and then that can go too",
            ),
        ],
        both,
        ("send",),
    )


@family("locked_d")
def d_meter(w):
    w.usual()
    r = w.rng
    months = r.choice(["June July August September October".split(), "May June July August September".split()])
    v = r.sample(range(140, 420, 7), 5)
    what, unit = r.choice([("Electricity", "kWh"), ("Water", "litres"), ("Steps", "thousand steps")])
    w.mac.note(what, "<br>".join(f"{m}: {x} {unit}" for m, x in zip(months, v)))
    top, bottom = months[v.index(max(v))], months[v.index(min(v))]

    def charts(u):
        return [p for p in u.parts() if p["kind"] in ("chart", "svg")]

    def full(u):
        c = charts(u)
        return first(
            None if c else f"no chart but {[p['kind'] for p in u.parts()]}",
            None
            if any(has(u.words(p), *map(str, v), *[m[:3] for m in months]) for p in c)
            else f"chart {u.words(c[-1])[:200] if c else ''}",
        )

    def less(u):
        t = u.words(charts(u)[-1]) if charts(u) else ""
        keep = [str(x) for x in v if x != min(v)]
        return None if has(t, *keep) and str(min(v)) not in t and not names(t, bottom) else f"chart {t[:200]}"

    lo = what.lower()
    return Task(
        [
            say(
                w,
                f"Make a chart from my {lo} note",
                f"Turn the numbers in my note {what} into a bar chart",
                f"I've written down my {lo} by month in Notes. Can I see that as a chart?",
                f"Draw me a graph of what's in the {lo} note",
            ),
            full,
            say(w, "Which month was the highest?", "When was it the most?"),
            lambda u: None if names(u.heard(), top) else f"wanted {top}, heard {u.heard()[:120]!r}",
            say(w, f"Take {bottom} out of the chart, I was away then", f"Leave {bottom} out, that one doesn't count"),
        ],
        less,
    )


@family("locked_d")
def d_rota(w):
    w.usual(2, 1, 1)
    r = w.rng
    a, b, c = (p["first"] for p in w.people[:3])
    jobs = r.choice([("kitchen", "bathroom", "bins"), ("hoovering", "laundry", "dishes"), ("cooking", "shopping", "stairs")])  # fmt: skip
    weeks = r.choice([3, 4, 6])

    def plan(u):
        """The newest panel, without its title."""
        s = u.sheets.get(u.last) or dict(parts={})
        return " ".join(map(u.words, s["parts"].values()))

    def has_all(*who, no=()):
        def f(u):
            t = plan(u)
            lost = [x for x in who if not names(t, x)] + [x for x in jobs if not has(t, x[:5])]
            left = [x for x in no if names(t, x)]
            return f"missing {lost}, too much {left}: {t[:160]!r}" if lost or left else None

        return f

    return Task(
        [
            say(
                w,
                f"Make a cleaning rota for {a}, {b} and {c} for the next {weeks} weeks: {jobs[0]}, {jobs[1]} and {jobs[2]}, taking turns",
                f"{a}, {b} and {c} share a flat. Show me a plan for {weeks} weeks who does the {jobs[0]}, the {jobs[1]} and the {jobs[2]}, everyone gets everything in turn",
                f"We need a rota on the screen, {weeks} weeks, three jobs: {jobs[0]}, {jobs[1]}, {jobs[2]}. The people are {a}, {b} and {c}, and it should rotate",
                f"Who does what in the flat for the next {weeks} weeks? {jobs[0]}, {jobs[1]} and {jobs[2]}, divided up between {a}, {b} and {c}, a different job each week",
            ),
            has_all(a, b, c),
            say(
                w,
                f"{c} is moving out, so do it again for just the two of them",
                f"Scrap {c}, they're leaving. Only {a} and {b} from now on, same jobs",
            ),
        ],
        has_all(a, b, no=(c,)),
    )


@family("locked_d")
def d_more_guests(w):
    w.usual(2, 1, 1)
    r = w.rng
    dish, (x, y, z), (qx, qy, qz) = r.choice(
        [
            ("pancake", ("flour", "milk", "eggs"), (300, 600, 2)),
            ("risotto", ("rice", "stock", "onions"), (320, 900, 2)),
            ("lentil soup", ("lentils", "stock", "carrots"), (260, 1000, 6)),
        ]
    )
    n1, n2 = r.sample([6, 8, 10, 14], 2)

    def amounts(n):
        def f(u):
            k = n / 4
            liquid = shown(u, qy * k) and shown(u, qy * k / 1000)
            return shown(u, qx * k) and shown(u, qx * k / 1000) or liquid or shown(u, qz * k)

        return f

    return Task(
        [
            say(
                w,
                f"My {dish} recipe is for 4: {qx} grams of {x}, {qy} millilitres of {y}, {qz} {z}. How much do I need for {n1}?",
                f"For 4 people I take {qx} g {x}, {qy} ml {y} and {qz} {z}. Work that out for {n1} people and show me",
                f"Scale this {dish} recipe up from 4 to {n1} people: {qx} g {x}, {qy} ml {y}, {qz} {z}",
                f"{qx} grams of {x}, {qy} ml of {y} and {qz} {z} feed four. We'll be {n1}. Give me the new amounts on screen",
            ),
            amounts(n1),
            say(w, f"Now it's {n2} people", f"Change of plan, there'll be {n2} of us"),
        ],
        amounts(n2),
    )


@family("locked_d")
def d_saving_up(w):
    w.usual(2, 1, 1)
    r = w.rng
    m, n = r.choice([80, 120, 150, 250]), r.choice([14, 16, 18, 22])
    goal, have = m * n, m * 4
    k = (n - 4) // 2
    what = r.choice(["a cargo bike", "a new kitchen table", "a trip to Iceland", "a piano"])
    return Task(
        [
            say(
                w,
                f"I'm saving for {what}, {goal} pounds. If I put away {m} a month, how many months does it take?",
                f"{what[0].upper() + what[1:]} costs {goal} pounds and I can save {m} a month. How long until I have it? Show me",
                f"How many months of saving {m} pounds until I've got {goal} for {what}?",
                f"Savings plan for {what}: target {goal} pounds, {m} pounds a month. When am I there, in months?",
            ),
            lambda u: shown(u, n, tol=0.05),
            say(w, f"I've already got {have} put aside", f"Count in that I have {have} saved already"),
            lambda u: shown(u, n - 4, tol=0.05),
            say(
                w,
                f"What would I have to save a month to get there in {k} months?",
                f"And if I want it in {k} months, what's that a month?",
            ),
        ],
        lambda u: shown(u, (goal - have) / k, tol=0.51),
    )


@family("locked_d")
def d_call_abroad(w):
    w.usual(2, 1, 1)
    r = w.rng
    cities = r.sample(
        [
            ("Tokyo", "Asia/Tokyo"),
            ("New York", "America/New_York"),
            ("Sydney", "Australia/Sydney"),
            ("Dubai", "Asia/Dubai"),
            ("Los Angeles", "America/Los_Angeles"),
            ("Nairobi", "Africa/Nairobi"),
        ],
        3,
    )
    h1, h2 = r.sample([8, 9, 12, 14, 17, 20], 2)

    def local(h):
        def f(u):
            t = u.heard()
            at = dt.datetime.combine(w.day(1).date(), dt.time(h), ZoneInfo("Europe/London"))
            for name, zone in cities:
                x = at.astimezone(ZoneInfo(zone))
                if not has(u.heard() + u.seen(), name) or not at_time(t, x.hour, x.minute):
                    return f"{name} {x:%H:%M} is missing: {t[:200]!r}"

        return f

    a, b, c = (x for x, _ in cities)
    return Task(
        [
            say(
                w,
                f"If it's {clock(h1)} in London tomorrow, what time is it in {a}, {b} and {c}? Make me a table",
                f"Show me a table: {clock(h1)} tomorrow in London, and the same moment in {a}, {b} and {c}",
                f"I have a call tomorrow at {clock(h1)} London time with people in {a}, {b} and {c}. What are their local times? Show it as a table",
                f"World clock table for tomorrow please: London {clock(h1)}, and what that is in {a}, {b} and {c}",
            ),
            local(h1),
            say(w, f"And if we do it at {clock(h2)} London time?", f"Same again for {clock(h2)} in London"),
        ],
        local(h2),
    )


@family("locked_d")
def d_sale(w):
    w.usual(2, 1, 1)
    r = w.rng
    p1, p2 = r.sample([140, 180, 220, 260], 2)
    off, code = r.choice([20, 30, 40]), r.choice([5, 10, 15])
    what = r.choice(["coat", "pair of boots", "tent", "suitcase"])
    it = "They're" if "boots" in what else "It's"
    cut, less = 1 - off / 100, 1 - code / 100
    return Task(
        [
            say(
                w,
                f"A {what} is {p1} pounds, {off} percent off in the sale, and I have a voucher for another {code} percent off the sale price. What do I pay?",
                f"Work this out and show me: {what}, {p1} pounds, minus {off} percent, and then {code} percent off what's left with my voucher",
                f"{p1} pounds for a {what}, reduced by {off}%. At the till my voucher takes {code}% off the reduced price. What does it come to? Show me the sums",
                f"Price check on a {what}: {p1} pounds, {off}% sale discount, then a further {code}% off that with a voucher. Final price?",
            ),
            lambda u: shown(u, p1 * cut * less),
            say(w, f"I read the wrong label. {it} {p2}, not {p1}", f"Sorry, the price is {p2} pounds, not {p1}"),
            lambda u: shown(u, p2 * cut * less),
            say(w, "And if the voucher doesn't work?", "What is it without the voucher?"),
        ],
        lambda u: shown(u, p2 * cut),
    )
