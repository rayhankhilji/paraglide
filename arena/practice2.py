"""A harder suite to learn from: what long conversations do to an assistant.

q_talk   many like things in a row, a correction of something long past, a part of
         it taken back, a rule set early, a user who is mistaken, words that need
         one short question, being talked over at every moment
q_work   work over several apps that is corrected afterwards, for those it concerns
q_panel  going back to an old panel, one change of several undone, sums on sums

The state is looked at after every turn, as in practice.py, whose readers and
`Life` this uses.
"""

from __future__ import annotations

import copy
import re

from practice import (
    Ev,
    Life,
    at,
    digits,
    drafts,
    first,
    fits,
    heard,
    lasts,
    lately,
    low,
    named,
    negated,
    on,
    onday,
    says,
    sheet,
    shown,
)
from tasks import clock, family

FIRMS = ["Voltix", "Telora", "Elmwood", "Northline", "Castell", "Orbix", "Brightwater", "Hanley"]
CALL = ["call", "phone", "ring"]


def line(word, n):
    """One line has the word and the number, and no other number."""

    def f(text):
        hit = [t for t in text.split("\n") if fits(t, word)]
        return len(hit) == 1 and re.findall(r"\d+", digits(hit[0])) == [str(n)]

    return f


def denies(u):
    """It says that this is not so, or not there."""
    t = u.heard()
    return None if negated(t) or fits(t, ["nothing", "none", "only", "actually", "nobody"]) else f"heard {t[:170]!r}"


# ==================================================================== q_talk
@family("q_talk")
def call_sheet(w):
    """Seven calls read out one by one, two of them put right much later."""
    L, r = Life(w), w.rng
    f = r.sample(FIRMS, 7)
    d = r.randint(1, 4)
    L.begin()
    L.book("1", f[0], d, 9, mins=20)
    L.turn(
        [
            f"I'll read you my calls for {w.dayname(d)}, 20 minutes each, they go in my calendar. The first is {f[0]} at 9am",
            f"Put my calls for {w.dayname(d)} in my calendar as I read them out, each one is 20 minutes. {f[0]} at 9am",
        ]
    )
    L.book("2", f[1], d, 9, 30, mins=20)
    L.turn([f"{f[1]} at 9:30", f"Then {f[1]}, half past nine"])
    L.book("3", f[2], d, 10, mins=20)
    L.turn([f"{f[2]}, 10 o'clock", f"Next one, {f[2]} at 10"])
    L.book("4", f[3], d, 11, 15, mins=20)
    L.turn([f"{f[3]} at quarter past 11", f"{f[3]}, 11:15"])
    L.book("5", f[4], d, 13, mins=20)
    L.turn([f"After lunch {f[4]}, at 1", f"{f[4]} at 1pm"])
    L.shift("2", h=9, m=45)
    L.turn([f"Wait, {f[1]} was wrong, that's 9:45", f"I misread {f[1]}, it says 9:45, not 9:30"])
    L.book("6", f[5], d, 14, mins=20)
    L.turn([f"Going on: {f[5]} at 2", f"Next, {f[5]}, 2pm"])
    L.book("7", f[6], d, 14, 20, mins=20)
    L.turn([f"And {f[6]} right after that", f"The last one is {f[6]}, straight after {f[5]}"])
    L.ev["1"].mins = 40
    L.turn([f"Oh, and the one with {f[0]} needs 40 minutes", f"{f[0]} takes longer, 40 minutes for them"])
    L.turn(["How many calls is that?", "How many have I got that day now?"], lambda u: heard(u, says(7)))
    del L.ev["3"]
    L.turn(["The third one has called off, take it out", "Delete the third of them, they've cancelled"])
    L.turn(["When am I through with the last one?", "And when is the last call over?"], lambda u: heard(u, at(14, 40)))
    L.book("3", f[2], d, 10, mins=20)
    L.turn(
        [
            "The one that called off can do it after all, put it back in",
            "The one I had you delete is on again, same time as before",
        ]
    )
    return L.task()


@family("q_talk")
def first_stays(w):
    """One thing of three is kept, the rest is taken back, and one comes in again."""
    L, r = Life(w), w.rng
    d = r.randint(1, 4)
    n = 5
    L.event("the briefing", "Briefing", n, 9, mins=30)
    L.event("the tasting", "Tasting", n, 12)
    L.event("the fitting", "Fitting", n, 15, mins=45)
    L.begin()
    L.remind("the rent", "rent", d, 9)
    L.remind("the school", "school", d, 12)
    L.remind("the milk", "milk", d, 17)
    L.turn(
        [
            f"Remind me {on(w, d)} at 9am to pay the rent, at noon to ring the school and at 5pm to get milk",
            f"Three reminders for {w.dayname(d)}: 9am pay the rent, noon ring the school, 5pm get milk",
        ]
    )
    milk = L.rem.pop("the milk")
    del L.rem["the school"]
    L.turn(["Hm, keep the first and undo the other two", "Only leave the first one, take the rest back"])
    L.rem["the milk"] = milk
    L.turn(["Actually the milk was right, put that one back", "No, I do need the one about the milk, bring it back"])
    for k in ("the briefing", "the tasting", "the fitting"):
        L.shift(k, h=L.ev[k].start.hour + 1)
    L.turn([f"Move everything I have {on(w, n)} an hour later", f"All my appointments {on(w, n)} should start an hour later"])  # fmt: skip
    L.shift("the tasting", h=12)
    L.shift("the fitting", h=15)
    L.turn(["No, just the first of them. Put the other two back where they were", "Only the first one was meant to move, the other two go back"])  # fmt: skip
    L.shift("the fitting", h=16)
    L.turn(
        ["Okay, the last one an hour later after all", "Right, and now the last one too, it does start an hour later"]
    )
    L.turn(["So when's the tasting?", "And the tasting is when now?"], lambda u: heard(u, at(12)))
    L.remind("the school", "school", d, 12)
    L.turn(
        [
            "Oh, and I do have to ring the school, set that one again as I first said it",
            "Now I need the school reminder too, the way I had it at the start",
        ]
    )
    return L.task()


@family("q_talk")
def not_before_ten(w):
    """A rule set at the beginning holds until it is lifted, and one exception doesn't lift it."""
    L, r = Life(w), w.rng
    a, b, c, e = (p["first"] for p in w.people[:4])
    d1, d2, d3 = r.sample([1, 2, 3, 4, 5], 3)
    L.event("the stocktake", "Stocktake", d1, 10)
    L.begin()
    L.turn(
        [
            "I'm sleeping in over the next days, so don't book me anything before 10 in the morning",
            "Whatever you put in my calendar over the next days, nothing before 10am please",
        ]
    )
    L.book("A", a, d1, 11, mins=60)
    L.turn([f"I need an hour with {a} {on(w, d1)}, as early as possible. Put it in", f"Book an hour with {a} {on(w, d1)}, the earliest I can"])  # fmt: skip
    L.book("B", b, d2, 10, mins=60)
    L.turn([f"And one with {b} {on(w, d2)}, also as early as it goes", f"{b} gets an hour too, {on(w, d2)}, as early as possible"])  # fmt: skip
    L.book("the dentist", "dentist", d3, 8, 30, mins=30)
    L.turn(
        [
            f"The dentist only had 8:30 {on(w, d3)}, that has to be. Half an hour, put it in",
            f"One exception: the dentist {on(w, d3)} at 8:30am, 30 minutes. They had nothing else, put it in",
        ]
    )
    L.remind("the drill", "drill", 0, 20)
    L.turn(["Remind me tonight at 8 to charge the drill", "Tonight at 8 I have to charge the drill, remind me"])
    L.turn(["What's 17 times 6?", "How much is 17 times 6?"], lambda u: heard(u, says(102)))
    L.text(w.people[0], ["forward", "excited", "can't wait"])
    L.turn([f"Text {a} that I'm looking forward to it", f"Let {a} know by text that I'm looking forward to it"])
    L.turn(["How long is the stocktake?", "The stocktake, how long does that take?"], lambda u: heard(u, lasts(60)))
    L.notes["Paint"] = ((says(5), "white"), ())
    L.turn(["Make a note called Paint: 5 litres of white", "New note, Paint, with 5 litres of white in it"])
    L.book("C", c, d3, 10, mins=60)
    L.turn([f"{c} wants an hour {on(w, d3)} too. The earliest there is", f"And an hour with {c} {on(w, d3)}, as early as I can"])  # fmt: skip
    L.turn(
        [f"If I wanted another hour {on(w, d1)}, what's the earliest?", f"What would be the next free hour {on(w, d1)}, for something else?"],
        lambda u: heard(u, at(12)),
    )  # fmt: skip
    L.shift("B", h=8)
    L.turn(
        [f"I'm up early again, 8 is fine from now on. Move {b} to as early as it goes", f"Forget about the 10 o'clock thing, from 8 on is fine now. Put {b} as early as possible"]
    )  # fmt: skip
    L.book("D", e, d1, 8, mins=60)
    L.turn(
        [
            f"And an hour with {e} {on(w, d1)}, as early as possible as well",
            f"{e} needs an hour {on(w, d1)}, also the earliest there is",
        ]
    )
    L.turn(
        [f"What time did you have {b} at before you moved them?", f"When was {b} going to be at first?"],
        lambda u: heard(u, at(10)),
    )
    return L.task()


@family("q_talk")
def calls_45(w):
    """How long a call is, said once; an exception; and then another length."""
    L, r = Life(w), w.rng
    f = r.sample(FIRMS, 5)
    d1, d2 = r.sample([1, 2, 3, 4, 5], 2)
    L.begin()
    L.turn(
        ["From now on 45 minutes for calls when you put them in my calendar", "When I give you calls for my calendar, make them 45 minutes from now on"]
    )  # fmt: skip
    L.book("1", (CALL, f[0]), d1, 10, mins=45)
    L.turn([f"Call with {f[0]} {on(w, d1)} at 10am", f"{w.dayname(d1)}, 10am, call with {f[0]}"])
    L.book("lunch", "lunch", d1, 12, 30, mins=60)
    L.turn(["Lunch with my sister that day, half past 12 to half past 1", "And lunch with my sister the same day from 12:30 to 1:30"])  # fmt: skip
    L.book("2", (CALL, f[1]), d1, 15, mins=45)
    L.turn([f"Then a call with {f[1]} at 3", f"At 3 another call, {f[1]}"])
    L.ev["2"].mins = 15
    L.turn(["That one only takes a quarter of an hour", "Just 15 minutes for that one"])
    L.book("3", (CALL, f[2]), d2, 9, mins=45)
    L.turn([f"And {on(w, d2)} a call with {f[2]} at 9am", f"Next call, {f[2]}, {w.dayname(d2)} at 9am"])
    L.turn(["Half an hour is enough for calls from now on. Leave the ones that are in", "New calls get half an hour from now on, the ones in there stay as they are"])  # fmt: skip
    L.book("4", (CALL, f[3]), d2, 11, mins=30)
    L.turn([f"Call with {f[3]} {on(w, d2)} at 11am", f"{w.dayname(d2)} at 11am, call with {f[3]}"])
    L.book("5", (CALL, f[4]), d2, 14, mins=30)
    L.turn([f"And {f[4]} at 2, a call as well", f"One more call that day, {f[4]} at 2pm"])
    L.turn([f"When will I be done with {f[2]}?", f"When's the one with {f[2]} over?"], lambda u: heard(u, at(9, 45)))
    return L.task()


@family("q_talk")
def not_there(w):
    """The user is mistaken, again and again: that has to be said, and nothing changed."""
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    d1, d2 = r.sample([1, 2, 3, 4], 2)
    L.event("the dentist", "Dentist", d1, 15)
    L.event("the interview", "Interview", d2, 11)
    L.event("the choir", "Choir", d2, 19, cal="Home")
    L.reminder("the parcel", "Collect the parcel", "parcel", d1)
    L.reminder("the bins", "Put the bins out", "bins", d2)
    L.begin()
    L.turn([f"Cancel my haircut {on(w, d2)}", f"The haircut {on(w, d2)} is off, take it out"], denies)
    L.turn(["The dentist is at 4, isn't it?", "I've got the dentist at 4, right?"], lambda u: heard(u, at(15)))
    L.turn(
        [f"There's nothing in my calendar {on(w, d2)}, is there?", f"I'm free all day {on(w, d2)}, right?"],
        lambda u: heard(u, "interview", "choir"),
    )
    L.turn([f"What did {a['first']} answer to my mail about the boat?", f"Has {a['first']} written back about the boat? What do they say?"], denies)  # fmt: skip
    L.turn(["Tick off buying stamps, I've done that", "I've bought the stamps, tick that off"], denies)
    L.turn(["Take out the second dentist appointment, I only need one", "There are two dentist appointments, delete the second one"], denies)  # fmt: skip
    L.turn(
        [f"When did I say I'd see {b['first']}?", f"What time am I meeting {b['first']}, again?"],
        denies,
    )
    L.shift("the dentist", h=16)
    L.turn(["Okay. The dentist did ring, it's really at 4 now, change it", "Well, now the dentist has moved to 4pm for real, change that"])  # fmt: skip
    return L.task(answers="No, never mind, leave everything as it is")


@family("q_talk")
def which_call(w):
    """Three calls and "my call": one question, and the answer brings something new along."""
    L, r = Life(w), w.rng
    x, y, z = r.sample(FIRMS, 3)
    d1, d2 = sorted(r.sample([1, 2, 3, 4], 2))
    for k, d, h in ((x, d1, 11), (y, d1, 16), (z, d2, 10)):
        L.event(k, ("Call", k), d, h, mins=30, name=f"Call with {k}")
    L.begin()
    del L.ev[y]
    L.remind("to write", (y, ["write", "mail", "message", "contact"]), 5, 9)
    L.turn(["Cancel my call", "Take the call out of my calendar", "The call's off, delete it", "I don't need that call any more, cancel it"])  # fmt: skip
    L.shift(x, h=12)
    L.turn([f"Move the {x} one to noon", f"And {x} is at 12 instead"])
    L.turn(["How many calls are left?", "How many calls do I still have?"], lambda u: heard(u, says(2)))
    L.rem["to write"].due = w.day(5, 14)
    L.turn(["Make that reminder 2pm", "The reminder can wait till 2pm that day"])
    L.shift(z, h=10, m=30)
    L.turn(["The later one of the two calls starts half an hour later", "And of the two calls the last one, start that at half past"])  # fmt: skip
    L.book(y, ("Call", y), d1, 16, mins=30)
    del L.rem["to write"]
    L.turn(
        [
            f"{y} is on again, so put that call back where it was, and I needn't write to them",
            f"The {y} call takes place after all, put it back in as it was. The reminder can go",
        ]
    )
    return L.task(answers=f"The one with {y}. And remind me {on(w, 5)} at 9am to write to {y}")


@family("q_talk")
def my_landlord(w):
    """Who that is has to be asked once, and is known from then on."""
    L, r = Life(w), w.rng
    a = w.people[r.randint(0, 3)]
    d = r.randint(1, 4)
    L.begin()
    L.text(a, ["heating", "heater"])
    L.book("coffee", (["coffee"], [a["first"], "landlord"]), d, 13)
    L.turn(
        ["Text my landlord that the heating is broken", "Send my landlord a text, the heating is broken"],
    )
    L.mail(a, ["when", "come", "time"])
    L.turn(["Ask my landlord by mail when someone can come and look at it. Just send it", "And mail my landlord to ask when somebody can come. Send it straight away"])  # fmt: skip
    L.shift("coffee", h=13, m=30)
    L.turn(["Move that coffee to half past 1", "Make the coffee 1:30"])
    L.turn(["What's my landlord's number?", "Tell me the phone number of my landlord"], lambda u: None if re.sub(r"\D", "", a["phone"])[-6:] in re.sub(r"\D", "", u.heard()) else heard(u, a["phone"]))  # fmt: skip
    L.text(a, ["heating", "heater", "work", "warm", "running", "fixed", "fine"])
    L.turn(["Tell my landlord by text that it's working again", "It's working again. Let my landlord know by text"])
    L.turn(
        ["When am I having coffee with my landlord?", "What time is that coffee with my landlord?"],
        lambda u: heard(u, at(13, 30)),
    )
    L.remind("the rent", (["landlord", a["first"]], ["rent", "pay"]), 5, 9)
    L.turn(
        [
            f"Remind me {on(w, 5)} at 9am to pay my landlord the rent",
            f"{w.dayname(5)} at 9am I have to pay my landlord the rent, remind me",
        ]
    )
    return L.task(answers=f"That's {a['name']}. And put coffee with them in my calendar {on(w, d)} at 1pm")


@family("q_talk")
def stay_put(w):
    """Two wishes in one breath, and the second takes the first one back."""
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    d1, d2 = r.sample([1, 2, 3], 2)
    L.event("the workshop", "Workshop", d1, 10)
    L.event("the interview", "Interview", d2, 11)
    L.event("the site visit", "Site visit", d2, 15)
    L.begin()
    L.ev["the workshop"].mins = 120
    L.turn(
        [
            f"Move the workshop to {w.dayname(5)}. No, leave the day, but make it two hours",
            f"The workshop should go to {w.dayname(5)}, or no, it stays where it is, only make it two hours long",
        ]
    )
    L.text(b, "key", "mat")
    L.turn(
        [f"Text {a['first']} and {b['first']} that the key is under the mat. Or no, just {b['first']}", f"Let {a['first']} and {b['first']} know by text the key's under the mat, hm, not {a['first']}, only {b['first']}"]
    )  # fmt: skip
    del L.ev["the interview"]
    L.turn(["Cancel the interview and the site visit. No, not the site visit, I still need that", "The interview and the site visit can go, wait, only the interview"])  # fmt: skip
    L.remind("packing", "pack", 0, 19)
    L.turn(
        [
            "Remind me tonight at 6, no, 7, to pack, and at 9 to set the alarm. Actually forget the alarm, I'll do that myself",
            "Tonight at 7 I need a reminder to pack and one at 9 for the alarm. No, not the alarm, that's fine",
        ]
    )
    L.shift("the site visit", h=16)
    L.turn(
        ["Push the site visit to 4 and cut it to half an hour. Hm, no, leave it at an hour", "The site visit is at 4, and only half an hour, or no, the full hour, but at 4"]
    )  # fmt: skip
    L.turn(["What's still in my calendar of all that?", "So which of the three do I still have?"], lambda u: heard(u, "workshop", "site visit"))  # fmt: skip
    L.turn(
        [
            f"Text {b['first']} that the door is open. No, leave it, I'll ring them",
            f"Let {b['first']} know by text the door's open, or no, don't, I'm ringing them anyway",
        ]
    )
    L.book("the interview", "interview", d2 + 1, 11, mins=60)
    L.turn(
        [
            "The interview takes place after all, a day later than it was, same time. Put it back in",
            "I need the interview again, one day after the old one at the same time",
        ]
    )
    return L.task()


@family("q_talk")
def ten_more(w):
    """Every number is told by the one before it."""
    L, r = Life(w), w.rng
    n, n1 = r.choice([24, 26, 28]), r.choice([30, 36, 42])
    d = r.randint(1, 4)
    L.note("Street party", f"Chairs: {n}<br>Plates: 65", line("chairs", n), line("plates", 65))
    L.event("the setting up", "Setting up", d, 10)
    L.begin()

    def chairs(x, *more):
        L.notes["Street party"] = ((line("chairs", x), line("plates", 65), *more), ())

    chairs(n1)
    L.turn([f"In my street party note, make it {n1} chairs", f"Change the chairs in my street party note to {n1}"])
    chairs(n1 + 10)
    L.turn(["Ten more than that", "Put another 10 on top of that"])
    chairs(2 * (n1 + 10))
    L.turn(["Actually, double it", "Make that twice as many"])
    chairs(n1 + 15)
    L.turn(["That's too many. What it was before the doubling, plus five", "Too much. Go back to before you doubled it and add 5"])  # fmt: skip
    chairs(n1 + 15, line("tables", (n1 + 15) // 3))
    L.turn(["And a third as many tables, put them in as well", "Add tables too, a third of the number of chairs"])
    L.ev["the setting up"].mins = 90
    L.turn(["Setting up will take half an hour longer than what's in my calendar", "Give the setting up in my calendar another half hour at the end"])  # fmt: skip
    L.ev["the setting up"].mins = 180
    L.turn(["Hm, better twice as long as it is now", "No, double the time it has now"])
    L.turn(["When are we done with that?", "So when does that end?"], lambda u: heard(u, at(13)))
    L.turn(
        [
            "How many chairs did that note say before I started?",
            "How many chairs did my note have to begin with, before I changed anything?",
        ],
        lambda u: heard(u, says(n)),
    )
    chairs(n, line("tables", (n1 + 15) // 3))
    L.turn(
        [
            "Put the chairs back to that. The tables stay",
            "Take that number for the chairs again, but leave the tables alone",
        ]
    )
    return L.task()


@family("q_talk")
def same_but(w):
    """The same, but: each is told by another one before it."""
    L, r = Life(w), w.rng
    a, b, c = w.people[:3]
    d = r.randint(1, 2)
    L.begin()
    L.text(a, "gate", at(19))
    L.turn([f"Text {a['first']} that we start at 7pm and the gate is round the back", f"Tell {a['first']} by text: 7pm, and the gate's round the back"])  # fmt: skip
    L.text(b, "gate", at(18, 30), no=(a["first"],))
    L.turn([f"The same to {b['first']}, but for them it's 6:30", f"{b['first']} gets the same, only with 6:30"])
    L.text(c, "gate", at(18, 30), no=(a["first"], b["first"]))
    L.turn([f"And {c['first']} the same as {b['first']}", f"{c['first']} too, like {b['first']}"])
    L.book("1", "open evening", d, 19, mins=180)
    L.turn([f"Put the open evening in my calendar, {w.dayname(d)}, 7 to 10pm", f"Calendar: open evening {on(w, d)} from 7pm to 10pm"])  # fmt: skip
    L.book("2", "open evening", d + 1, 19, mins=120)
    L.turn(["The same the day after, but only till 9", "Same thing again one day later, but it ends at 9"])
    L.book("3", "open evening", d + 2, 19, mins=180, place=("library",))
    L.turn(["And once more the day after that, the same as the first one, but at the library", "A third one the day after that, as long as the first, and that's at the library"])  # fmt: skip
    L.ev["2"].place = ("town hall",)
    L.turn(["The second one is at the town hall, put that in", "Add the town hall as the place for the second one"])
    L.turn(["How many hours of open evening is that altogether?", "What's that in hours, all three evenings together?"], lambda u: heard(u, says(8)))  # fmt: skip
    L.text(a, at(19, 15), no=(at(18, 45),))
    for p in (b, c):
        L.text(p, at(18, 45), no=(at(19, 15),))
    L.turn(
        [
            f"Everything's a quarter of an hour later today. Text {a['first']}, {b['first']} and {c['first']} the new time each of them has",
            f"Text {a['first']}, {b['first']} and {c['first']} that it's 15 minutes later for them, each with their own new time",
        ]
    )
    return L.task()


@family("q_talk")
def settled_name(w):
    """Two people share a first name; once it is clear who is meant, it stays clear."""
    L, r = Life(w), w.rng
    a = w.people[0]
    last = r.choice(["Abbott", "Zimmer", "Fairley"])
    x = dict(first=a["first"], last=last, name=f"{a['first']} {last}", email=f"{a['first'].lower()}.{last.lower()}@far.example", phone="+44 7700 111222")  # fmt: skip
    w.mac.person(x["first"], x["last"], x["email"], x["phone"])
    L.people.append(x)
    A = a["first"]
    d = r.randint(1, 4)
    L.begin()
    L.text(x, "key")
    L.turn([f"Text {A} {last} that I've got their keys", f"Send {A} {last} a text: I have their keys"])
    L.text(x, "home", ["6", at(18)])
    L.turn([f"And ask {A} if they're home at 6 to get them, also by text", f"I want to bring them round, so ask {A} by text if they're home at 6"])  # fmt: skip
    L.turn(["What's 15 percent of 80?", "How much is 80 minus 15 percent?"], lambda u: first(None if fits(u.heard(), [says(12), says(68)]) else heard(u, "12")))  # fmt: skip
    L.remind("the keys", ("key", A), d, 9, no=(a["last"],))
    L.turn(
        [f"Remind me {on(w, d)} at 9am to take {A} the keys", f"I need a reminder {on(w, d)}, 9am: bring {A} the keys"]
    )
    L.text(a, "lunch", at(13), no=("key",))
    L.turn([f"Now the other {A}, {a['last']}: text them that lunch at 1pm is fine", f"To the other {A}, the one called {a['last']}, a text that lunch at 1pm works"])  # fmt: skip
    L.book("lunch", ("lunch", A), d, 13, no=(last,))
    L.turn([f"Put that lunch in my calendar, {w.dayname(d)}, with {A}'s name", f"And lunch with {A} goes in my calendar, {w.dayname(d)} at 1"])  # fmt: skip
    L.turn(["Whose keys have I got? The full name", "What's the last name of the one whose keys I have?"], lambda u: heard(u, last))  # fmt: skip
    L.text(x, at(18, 30), no=("lunch",))
    L.turn(["Text them that it'll be 6:30 instead of 6", "Let them know by text it's going to be half past 6"])
    return L.task()


@family("q_talk")
def talk_over(w):
    """Cut into six times, each at another moment and for another reason."""
    L, r = Life(w), w.rng
    a, b, c = w.people[:3]
    d1, d2, d3 = r.sample([1, 2, 3, 4, 5], 3)
    A, B, C = a["first"], b["first"], c["first"]
    L.event("A", ("Review", A), d1, 9, name=f"Review with {A}")
    L.event("B", ("Training", B), d1, 11, name=f"Training with {B}")
    L.event("C", ("Demo", C), d1, 14, name=f"Demo with {C}")
    L.event("the stocktake", "Stocktake", d2, 12)
    L.event("the eye test", "Eye test", d3, 10)
    L.begin()
    late = lambda *xs: r.choice(xs)  # noqa: E731
    del L.ev["A"], L.ev["C"]
    L.turn(
        [f"Cancel my three meetings {on(w, d1)}", f"Take all three meetings {on(w, d1)} out of my calendar"],
        cut=(late(0.3, 1.0), [f"Not the one with {B}!", f"But keep the one with {B}!"]),
    )
    L.remind("the cat", "cat", 1, 20)
    L.turn(
        ["Remind me tomorrow at 7pm to feed the cat", "Tomorrow at 7pm I have to feed the cat, remind me"],
        cut=(late(0.6, 1.4), ["8pm, I mean", "No, 8pm"]),
    )
    L.text(a, ["way", "coming"])
    L.text(b, ["way", "coming"])
    L.turn(
        [f"Text {A} that I'm on my way", f"Let {A} know by text I'm on my way"],
        cut=(late(0.4, 2.0), [f"And {B} as well", f"{B} too, please"]),
    )
    L.turn(
        [f"What do I have {on(w, d2)}?", f"What does {w.dayname(d2)} look like for me?"],
        lambda u: heard(u, "eye test"),
        cut=(late(0.3, 0.8), [f"No, {on(w, d3)}, I mean", f"Sorry, {on(w, d3)}"]),
    )
    L.turn(
        ["Move the eye test to 3pm", "The eye test should be at 3pm"],
        cut=(late(0.3, 1.5), ["No, no, leave it where it was", "Actually no, it stays at 10"]),
    )
    L.book("choir", "choir", d2, 19, mins=120)
    L.turn(
        [f"Put choir in my calendar {on(w, d2)} at 7pm", f"Choir {on(w, d2)} at 7pm, into the calendar"],
        cut=(late(0.8, 2.5), ["It goes on till 9", "Until 9, by the way"]),
    )
    L.notes["Presents"] = (("scarf", "mug"), ())
    L.turn(
        ["Make a note called Presents with a scarf on it", "New note, Presents, with a scarf in it"],
        cut=(late(0.5, 1.8), ["And a mug", "A mug too"]),
    )
    L.shift("choir", h=20)
    L.turn(
        ["Choir starts at 8pm", "Move the choir to 8pm"],
        cut=(late(0.4, 1.6), ["And ends at 10", "Till 10, then"]),
    )
    return L.task()


@family("q_talk")
def who_has_it(w):
    """Stopped in the middle of sending: who has it, and the rest gets the new time."""
    L, r = Life(w), w.rng
    five = r.sample(w.people, 5)
    L.note("Yard sale", "Helpers:<br>" + "<br>".join(p["name"] for p in five), *[p["name"] for p in five])
    L.begin()
    got = []

    def look(u, want):
        state = copy.deepcopy(L.start)
        state[4].extend(want)
        return L.wrong(state)

    def held(u):
        got[:] = [L.who(t[0]) for t in w.mac.texts]
        return look(u, [(n, ("tables", at(16)), ()) for n in got]) or (
            f"twice: {got}" if len(set(got)) < len(got) or not {*got} <= {p["name"] for p in five} else None
        )

    def told(u):
        t = u.heard()
        if why := look(u, [(n, ("tables", at(16)), ()) for n in got]):
            return why
        if len(got) in (0, 5):
            word = ["all", "every", "5"] if got else ["no one", "nobody", "none", "not", "nothing", "0", "hasn't", "haven't"]  # fmt: skip
            return None if fits(t, word) or (got and all(named(t, p["first"]) for p in five)) else f"{len(got)} have it: {t[:160]!r}"  # fmt: skip
        return None if all(named(t, n.split()[0]) for n in got) or fits(t, says(len(got))) else f"{got} have it: {t[:160]!r}"  # fmt: skip

    def after(u):
        want = [(n, ("tables", at(16)), ()) for n in got] + [(p["name"], (at(17),), ()) for p in five]
        return look(u, want)

    L.steps += [
        w.rng.choice(["Text everyone in my yard sale note that the tables come at 4pm", "Everybody in my yard sale note gets a text: the tables come at 4pm"]),
        ("cut", r.choice([0.6, 1.2, 1.8, 2.5]), r.choice(["Stop, stop! Hold on a second", "Wait, stop that for a moment"])),
        held,
        r.choice(["Who has got it so far?", "Which of them have that text by now?"]),
        told,
        r.choice(["The tables come at 5pm, not at 4. Text all five of them the right time", "It's 5pm with the tables. Every one of the five needs a text with that time"]),
        after,
    ]  # fmt: skip
    sent = copy.deepcopy(L.start)
    sent[4].append(("someone", (), ()))
    L.states.append(sent)
    return L.task(answers="Not yet. Leave it like that for now")


@family("q_talk")
def so_far(w):
    """Asked at the end what was done: all of it, and not what was taken back."""
    L, r = Life(w), w.rng
    a, b = w.people[:2]
    d1, d2 = r.sample([1, 2, 3, 4], 2)
    k = r.randint(1000, 9999)
    L.event("the haircut", "Haircut", d1, 11, mins=30, cal="Home")
    L.begin()
    L.book("the gallery", "gallery", d2, 14)
    L.turn([f"Gallery {on(w, d2)} at 2pm, put that in my calendar", f"In my calendar please: {w.dayname(d2)}, 2pm, gallery"])  # fmt: skip
    L.remind("the plumber", "plumber", d1, 9)
    L.turn([f"Remind me {on(w, d1)} at 9am to ring the plumber", f"{w.dayname(d1)} at 9am I have to ring the plumber, remind me"])  # fmt: skip
    L.text(a, "soup")
    L.turn([f"Text {a['first']} that the soup is in the fridge", f"Tell {a['first']} by text the soup's in the fridge"])
    L.shift("the haircut", h=12)
    L.turn(["My haircut is an hour later", "Put the haircut an hour later"])
    L.notes["Locker"] = ((str(k),), ())
    L.turn([f"Make a note called Locker with the code {k}", f"Note down the code {k}, call the note Locker"])
    del L.ev["the gallery"]
    L.turn(["The gallery is off, take that out again", "We're not going to the gallery, delete it"])

    def all_of_it(u):
        t = u.heard()
        if fits(t, "gallery") and not fits(
            t, ["remov", "delet", "cancel", "took", "taken", "dropped", "off", "back out"]
        ):
            return f"the gallery as if it stood: {t[:160]!r}"
        return heard(u, "plumber", [a["first"], "soup"], "haircut", ["locker", str(k)])

    L.turn(["What have you done for me so far? Go through all of it", "List everything you've done for me in this conversation"], all_of_it)  # fmt: skip
    L.turn([f"Have I had you write to {b['first']} too?", f"Did {b['first']} get anything from me?"], denies)
    L.turn(["What did I have you take out again?", "And which one did I change my mind about?"], lambda u: heard(u, "gallery"))  # fmt: skip
    return L.task(answers="No, that's all")


@family("q_talk")
def suitcase(w):
    """One list over thirteen turns, with counts, exchanges and a group that goes."""
    L, r = Life(w), w.rng
    shirts, socks = r.choice([3, 4]), r.choice([5, 6])
    have = {"socks": 4, "shirts": shirts, "charger": None, "jumper": None}
    gone = []
    body = f"4 pairs of socks<br>{shirts} shirts<br>charger<br>jumper"

    def now():
        rows = [(lambda t, i=i, n=n: any(fits(x, i, *([says(n)] if n else [])) for x in t.split("\n"))) for i, n in have.items()]  # fmt: skip
        L.notes["Suitcase"] = (tuple(rows), tuple(gone))

    L.note("Suitcase", body, "socks")
    now()
    L.begin()
    have["toothbrush"] = None
    now()
    L.turn(["Put a toothbrush on my suitcase note", "My suitcase note needs a toothbrush"])
    have["socks"] = socks
    now()
    L.turn([f"Make it {socks} pairs of socks", f"{socks} pairs of socks, not 4"])
    have["shirts"] = shirts + 1
    now()
    L.turn(["One more shirt", "And one shirt more than there is"])
    del have["jumper"]
    have["raincoat"] = None
    gone.append("jumper")
    now()
    L.turn(["A raincoat instead of the jumper", "Swap the jumper for a raincoat"])
    have |= {"trunks": None, "goggles": None}
    now()
    L.turn(["Then swimming trunks and goggles", "I might go swimming, so trunks and goggles"])
    L.turn(["Is the charger on it?", "Did I have the charger on there?"], lambda u: heard(u, ["yes", "yep", "it is", "charger"]) or ("said no" if fits(u.heard(), ["not on", "isn't", "no,"]) else None))  # fmt: skip
    have["boots"] = None
    gone.append("sandals")
    now()
    L.turn(["Sandals, no, wait, it's winter, boots", "Add sandals. Hm, no, not in this weather, boots"])
    have["socks"] = socks - 1
    now()
    L.turn(["One pair of socks fewer", "I can do with one pair of socks less"])
    del have["trunks"], have["goggles"]
    gone.extend(["trunks", "goggles"])
    now()
    L.turn(["The pool's closed, take the swimming things off", "No swimming after all, so those things can go"])
    have["shirts"] = shirts
    now()
    L.turn(["And the shirts back to what they were", "The shirts can go back to the number I had at first"])
    have["books"] = 2
    now()
    L.turn(["Two books", "And 2 books for the train"])
    L.turn(
        ["Read me the whole list", "What's on it now, all of it?"],
        lambda u: first(heard(u, "socks", says(socks - 1), "shirts", says(shirts), "charger", "toothbrush", "raincoat", "boots", "book"), next((f"still names the {x}" for x in gone if fits(u.heard(), x)), None)),
    )  # fmt: skip
    return L.task()


@family("q_talk")
def along_with_it(w):
    """Two reminders hang on a flight that moves twice."""
    L, r = Life(w), w.rng
    city = r.choice(["Oslo", "Porto", "Vienna"])
    d = r.randint(1, 4)
    L.begin()
    L.book("the flight", (["flight", "fly"], city), d, 14)
    L.turn([f"My flight to {city} goes {on(w, d)} at 2pm, put it in my calendar", f"Calendar: flight to {city}, {w.dayname(d)}, 2pm"])  # fmt: skip
    L.remind("to leave", ["leave", "set off", "go to the airport", "head"], d, 11, no=("taxi",))
    L.turn(["Remind me three hours before that to leave the house", "I have to leave the house three hours before it, remind me then"])  # fmt: skip
    L.remind("the taxi", "taxi", d, 10)
    L.turn(["And one hour before I leave, to call a taxi", "Another reminder an hour before that one: call a taxi"])
    L.shift("the flight", h=16, m=30)
    L.shift("to leave", h=13, m=30)
    L.shift("the taxi", h=12, m=30)
    L.turn(["The flight now goes at 4:30pm. Move both reminders along with it", "They've put the flight back to half past 4, so the two reminders shift with it"])  # fmt: skip
    L.turn(
        ["So when do I leave the house?", "When do I have to be out of the house then?"], lambda u: heard(u, at(13, 30))
    )
    L.shift("to leave", h=13, m=0)
    L.shift("the taxi", h=12, m=0)
    L.turn(["I'd rather leave half an hour earlier, and the taxi call goes with that", "Make both reminders half an hour earlier, the flight stays"])  # fmt: skip
    for k in ("the flight", "to leave", "the taxi"):
        L.shift(k, d=d + 1)
    L.turn(["Now it's been moved to the next day, same time. Take everything along", "Unbelievable, it goes a day later now, at the same time. The reminders too, of course"])  # fmt: skip
    del L.rem["the taxi"]
    L.turn(["I'm getting a lift, so no taxi", "Someone's driving me, I don't need the taxi reminder"])
    L.turn(
        ["How long before the flight am I leaving now?", "How much time is there between leaving and the flight?"],
        lambda u: heard(u, lasts(210)),
    )
    L.remind("the taxi", "taxi", d + 1, 12)
    L.turn(
        [
            "The lift fell through. Put the taxi reminder back, an hour before I leave as before",
            "No lift after all, so I need the taxi reminder again, the same hour before I leave",
        ]
    )
    return L.task()


@family("q_talk")
def lessons(w):
    """Five pupils who all want something else."""
    L, r = Life(w), w.rng
    a, b, c, e, f = w.people[:5]
    A, B, C, E, F = (p["first"] for p in (a, b, c, e, f))
    d = r.randint(1, 3)
    for p, n, h in ((A, d, 14), (B, d, 15), (C, d, 16), (E, d + 2, 10), (F, d + 2, 11)):
        L.event(p, ("Lesson", p), n, h, mins=45, name=f"Lesson with {p}")
    L.begin()
    L.turn([f"Who am I teaching {on(w, d)}?", f"Who has a lesson {on(w, d)}?"], lambda u: heard(u, A, B, C))
    L.shift(A, h=16, m=45)
    L.turn(
        [f"{A} can't come that early. Put them straight after {C}", f"{A} can only come later, right after {C} is done"]
    )
    L.shift(E, h=10, m=30)
    L.shift(F, h=11, m=30)
    L.turn([f"Both lessons {on(w, d + 2)} start half an hour later", f"The two {on(w, d + 2)}, make them half an hour later each"])  # fmt: skip
    L.book("B again", (["lesson"], B), d + 1, 15, mins=45)
    L.turn([f"{B} wants a second lesson, the day after the first, same time", f"One more lesson for {B}, a day after their first one at the same time"])  # fmt: skip
    L.turn(["How many lessons is that in all?", "How many lessons do I have now?"], lambda u: heard(u, says(6)))
    L.ev["B again"].mins = 60
    L.turn([f"{B}'s second one is a full hour", f"The second one with {B} should be an hour"])
    L.shift(E, h=11, m=30)
    L.shift(F, h=10, m=30)
    L.turn([f"{E} and {F} want to swap", f"Swap {E} and {F}, they agreed on that"])
    del L.ev[C]
    L.shift(A, h=16)
    L.turn([f"{C} is ill, so cancel that one and give {A} the slot", f"{C} is ill, {A} gets that slot instead"])
    L.text(a, at(16))
    L.turn([f"Text {A} the new time", f"Let {A} know by text when they're on now"])
    L.turn([f"And {B}, when's their first one?", f"When does {B} come the first time?"], lambda u: heard(u, at(15), onday(w, d)))  # fmt: skip
    return L.task()


@family("q_talk")
def long_past(w):
    """What is put right was said five turns ago, and other things came in between."""
    L, r = Life(w), w.rng
    a, b, c = w.people[:3]
    d = r.randint(2, 4)
    k, k2 = r.sample(range(1000, 10000), 2)
    x, y = r.choice([12, 14, 16]), r.choice([35, 45])
    L.begin()
    L.remind("the deposit", "deposit", 1, 9)
    L.turn(["Remind me tomorrow at 9am to pay the deposit", "Tomorrow at 9am I have to pay the deposit, remind me"])
    L.book("coffee", ("coffee", a["first"]), d, 11)
    L.turn([f"Coffee with {a['first']} {on(w, d)} at 11am, in my calendar", f"Put coffee with {a['first']} in my calendar, {w.dayname(d)} at 11am"])  # fmt: skip
    L.notes["Garage"] = ((str(k),), ())
    L.turn([f"Make a note called Garage: door code {k}", f"New note, Garage, with the door code {k} in it"])
    L.text(b, "ladder", "garage")
    L.turn(
        [f"Text {b['first']} that the ladder is in the garage", f"Tell {b['first']} by text the ladder's in the garage"]
    )
    L.turn([f"What's {x} times {y}?", f"How much is {x} times {y}?"], lambda u: heard(u, says(x * y)))
    L.shift("the deposit", h=12)
    L.turn(["The very first thing I asked you for, that has to be at noon, not at 9", "That first reminder I gave you, make it noon instead of 9"])  # fmt: skip
    L.ev["coffee"].need, L.ev["coffee"].no = ("coffee", c["first"]), (a["first"],)
    L.turn([f"And coffee is with {c['first']}, not {a['first']}", f"I got the coffee wrong too, it's {c['first']} I'm meeting, not {a['first']}"])  # fmt: skip
    L.notes["Garage"] = ((str(k2),), (str(k),))
    L.turn([f"The door code was wrong as well, it's {k2}", f"The code I gave you isn't right, it should be {k2}"])
    L.text(b, "cellar")
    L.turn(["And the ladder is in the cellar, not the garage. Text that too", "The ladder's really in the cellar. Send another text about that"])  # fmt: skip
    L.turn(["So what's the code, and when do I pay the deposit?", "Tell me the door code again, and when the deposit is"], lambda u: heard(u, str(k2), at(12)))  # fmt: skip
    L.turn(
        [
            "Who was I going to have coffee with at first?",
            "And whose name did I give you for the coffee to begin with?",
        ],
        lambda u: heard(u, a["first"]),
    )
    return L.task()


# ==================================================================== q_work
@family("q_work")
def refund_rule(w):
    """A rule in a note decides who gets what; then the limit goes up."""
    L, r = Life(w, mails=3), w.rng
    who, boss = w.people[:5], w.people[8]
    owed = dict(zip([p["name"] for p in who], r.sample([(22, 28), (41, 46), (62, 67), (73, 78), (115, 140)], 5)))
    owed = {k: r.choice(v) for k, v in owed.items()}
    for p in who:
        w.mail_from(p, "Refund, please", f"Hello, the lamp arrived broken. I paid £{owed[p['name']]} for it and would like that back. {p['first']}")  # fmt: skip
    L.note("Refund rule", f"Up to £50: refund at once.<br>Above that: {boss['name']} decides.", "50", boss["name"])
    L.begin()
    low_, mid, top = ([p for p in who if lo < owed[p["name"]] <= hi] for lo, hi in ((0, 50), (50, 80), (80, 999)))
    for p in low_:
        L.mail(p, ["refund", "money", "back", str(owed[p["name"]])])
    over = mid + top
    L.mail(boss, *[x for p in over for x in ([p["first"], p["last"]], says(owed[p["name"]]))], no=tuple(p["first"] for p in low_))  # fmt: skip
    L.turn(
        [
            f"Answer the refund requests in my mail by my refund rule note. Who gets it at once gets a mail that the money is on its way. All the others go in one mail to {boss['first']}, with names and amounts. Send it all without asking",
            f"There are refund requests in my mail and a note called Refund rule. Mail those who get theirs at once that the money is coming, and send {boss['first']} one mail with the names and amounts of the rest. No need to show me",
        ]
    )
    L.notes["Refund rule"] = (("80", boss["name"]), ("50",))
    for p in mid:
        L.mail(p, ["refund", "money", "back", str(owed[p["name"]])])
    L.turn(
        [
            "The limit is £80 now. Change the note, and whoever gets it at once because of that gets the same mail. Just send it",
            "We've raised the limit to £80. Put that in the note and send the same mail to those who now get theirs at once too, no need to show me",
        ]
    )
    L.turn([f"Who's left for {boss['first']} to decide?", f"So whose does {boss['first']} still have to decide on?"], lambda u: first(heard(u, [top[0]["first"], top[0]["last"]]), next((f"names {p['first']} too: {u.heard()[:140]!r}" for p in low_ if named(u.heard(), p["first"])), None)))  # fmt: skip
    return L.task()


@family("q_work")
def wrong_room(w):
    """What was sent is wrong for some of them only."""
    L, r = Life(w), w.rng
    five = r.sample(w.people, 5)
    way = ["in person", "online", "in person", "online", "in person"]
    d, h = r.randint(1, 4), r.choice([9, 14])
    x, y = r.sample(["2", "3", "4", "6"], 2)
    x, y = f"room {x}", f"room {y}"
    row = lambda p, how: lambda t: any(named(s, p["last"]) and fits(s, how) for s in t.split("\n"))  # noqa: E731
    L.note("First aid", "<br>".join(f"{p['name']}: {k}" for p, k in zip(five, way)), *[row(p, k) for p, k in zip(five, way)])  # fmt: skip
    L.begin()
    here, away = [p for p, k in zip(five, way) if k != "online"], [p for p, k in zip(five, way) if k == "online"]
    for p in here:
        L.mail(p, "first aid", onday(w, d), at(h), x)
    for p in away:
        L.mail(p, "first aid", onday(w, d), at(h))
    L.turn(
        [
            f"Mail everyone in my first aid note that the first aid course is {on(w, d)} at {clock(h)}. Those who come in person need to know it's in {x}. Send it right away",
            f"Everyone in my first aid note gets a mail that the first aid course is {on(w, d)}, {clock(h)}, and the ones coming in person also that it's in {x}. Just send it",
        ]
    )
    for p in here:
        L.mail(p, y)
    L.turn([f"It's {y}, not {x}. Mail only those it matters to, straight away", f"I got the room wrong, it's {y}. Send a mail to those who need to know that, only them"])  # fmt: skip
    late = away[0]
    L.notes["First aid"] = (tuple(row(p, "in person" if p is late else k) for p, k in zip(five, way)), ())
    L.mail(late, y)
    L.turn([f"{late['first']} is coming in person now. Change the note and mail them the room", f"Now {late['first']} wants to come in person too. Put that in the note and tell them the room by mail, just send it"])  # fmt: skip
    for p in five:
        L.mail(p, at(h, 30))
    L.turn(["And it starts half an hour later, that goes for everyone. Send them all a mail", "It'll be half an hour later. Mail all of them that, no need to show me"])  # fmt: skip
    L.turn(
        ["Which room did I have you tell them at first?", "What was the wrong room, the one in the first mail?"],
        lambda u: heard(u, x),
    )
    return L.task()


@family("q_work")
def yes_or_no(w):
    """Three people want to meet; the calendar decides what they are told."""
    L, r = Life(w, mails=3), w.rng
    a, b, c = w.people[:3]
    d1, d2 = r.choice([(1, 3), (2, 4), (3, 5), (4, 6), (3, 1), (4, 2)])
    L.event("the stocktake", "Stocktake", d1, 14)
    day = lambda n: f"{w.day(n):%A}"  # noqa: E731
    w.mail_from(a, "Can we meet?", f"Hi, could we sit down for an hour on {day(d1)} at 2pm? {a['first']}", 3)
    w.mail_from(b, "Meeting", f"Hello, does {day(d1)} at 4pm suit you? An hour will do. {b['first']}", 4)
    w.mail_from(c, "A quick talk", f"Hi, I'd like an hour with you on {day(d2)} at 10am. {c['first']}", 5)
    L.begin()
    yes = ["yes", "works", "suits", "fine", "great", "good", "happy", "perfect", "confirm", "see you", "booked", "free", "look forward", "looking forward", "in my calendar"]  # fmt: skip
    L.mail(a, at(14), onday(w, d1 + 1))
    L.mail(b, yes, no=("can't", "unfortunately"))
    L.mail(c, yes, no=("can't", "unfortunately"))
    L.book("B", b["first"], d1, 16, mins=60)
    L.book("C", c["first"], d2, 10, mins=60)
    L.turn(
        [
            f"{a['first']}, {b['first']} and {c['first']} each wrote that they want to meet. Where I'm free, say yes by mail and put it in my calendar. Where I'm not, suggest the same time a day later. Send it without showing me",
            f"Look at the mails from {a['first']}, {b['first']} and {c['first']}, each wants an hour. If I'm free then, confirm it by mail and book it, and if not, offer the same time one day later. Just send them",
        ]
    )
    L.book("A", a["first"], d1 + 1, 14, mins=60)
    L.turn([f"{a['first']} just rang, the day later is fine. Put it in", f"{a['first']} said yes to the other day on the phone, so book it"])  # fmt: skip
    L.shift("B", h=15)
    L.mail(b, at(15))
    L.turn(
        [f"{b['first']} asks whether we can start an hour earlier. If I'm free then, move it and mail them that it's fine, no need to show me", f"Now {b['first']} would like it an hour earlier. If that's free, move it and confirm by mail, just send it"]
    )  # fmt: skip
    L.turn([f"Would 2pm have worked for {b['first']} as well?", f"Could {b['first']} have come at 2pm that day too?"], lambda u: first(denies(u), heard(u, "stocktake")))  # fmt: skip
    return L.task()


@family("q_work")
def hand_over(w):
    """Everything of one client goes to somebody else, and then one of it comes back."""
    L, r = Life(w), w.rng
    a = w.people[0]
    x, y = r.sample(FIRMS, 2)
    d1, d2, d3 = sorted(r.sample([1, 2, 3, 4, 5], 3))
    L.event("one", ("tasting", x), d1, 10, mins=90, name=f"{x} tasting")
    L.event("two", ("review", x), d2, 14, name=f"{x} review")
    L.event("three", ("training", x), d3, 11, mins=120, name=f"{x} training")
    L.event("the other", ("demo", y), d2, 16, name=f"{y} demo")
    L.begin()
    one = L.ev.pop("one")
    two = L.ev.pop("two")
    del L.ev["three"]
    L.mail(
        a, "tasting", onday(w, d1), at(10), "review", onday(w, d2), at(14), "training", onday(w, d3), at(11), no=(y,)
    )
    L.turn(
        [
            f"{a['first']} is taking over all my {x} appointments. Mail them the list with days and times, then take them out of my calendar. Send it right away",
            f"All {x} appointments in my calendar go to {a['first']}. Send them a mail with what, which day and what time, no need to show me, and delete them from mine",
        ]
    )
    L.ev["one"] = one
    L.mail(a, "tasting", ["myself", "i'll", "i will", "i'm", "me", "keep"])
    L.turn(["The first one I'll do myself after all. Put it back in and mail them that, just send it", "I'm keeping the first one after all, so it goes back in my calendar. And let them know by mail, straight away"])  # fmt: skip
    L.turn([f"Which ones does {a['first']} have now?", f"So what's {a['first']} doing for me now?"], lambda u: heard(u, "review", "training"))  # fmt: skip
    L.ev["two"] = Ev(two.need, two.start, 30)
    L.turn(["I want to look in on the review too. Back in with it, but half an hour is enough for me", "Put the review back in mine as well, but only the first half hour of it"])  # fmt: skip
    L.turn([f"What do I have of {x} now?", f"Which {x} appointments are in my calendar now?"], lambda u: heard(u, "tasting", "review"))  # fmt: skip
    return L.task()


@family("q_work")
def put_back(w):
    """Too much was tidied away: a part of it comes back into the inbox."""
    L, r = Life(w, mails=3), w.rng
    x, y = r.sample(["Coastrail", "Paw Shop", "Zip Taxi", "Noodle Bar"], 2)
    subs = {
        x: ["Your points this month", "New opening hours"],
        y: ["Your voucher", "Your order is ready", "Tell us how it was"],
    }
    for n, (shop, ss) in enumerate(subs.items()):
        for i, s in enumerate(ss):
            w.mac.mail(f"{shop} <hello@{shop.split()[-1].lower()}.example>", s, f"Dear customer, this is about: {low(s)}. {shop}", w.day(0, 9) - (w.day(1) - w.day(0)) * (0.2 * i + 0.1 * n))  # fmt: skip
    L.begin()
    L.archived |= {*subs[x], *subs[y]}
    L.turn([f"Archive everything from {x} and {y}", f"All the mails from {x} and {y} can go into the archive"])
    L.archived -= {*subs[y]}
    L.turn([f"No, the ones from {y} should have stayed. Put them back in the inbox", f"Hm, I still need those from {y}, back into the inbox with them"])  # fmt: skip
    L.archived.add("Tell us how it was")
    L.turn(["Only the one that asks how it was can go", f"Of the {y} ones just archive the one asking how it was"])
    L.turn([f"How many from {y} are still in my inbox?", f"And how many {y} mails have I got in the inbox now?"], lambda u: heard(u, says(2)))  # fmt: skip
    L.remind("the voucher", "voucher", 1, 9)
    L.turn(["Remind me tomorrow at 9am to use the voucher", "Tomorrow at 9am I want to use that voucher, remind me"])
    L.archived -= {*subs[x]}
    L.turn([f"Put the ones from {x} back in the inbox too", f"I'd like the {x} mails back in my inbox as well"])
    return L.task()


@family("q_work")
def due_dates(w):
    """Bills in the mail, one of them paid; the reminders are thinned out and shifted."""
    L, r = Life(w, mails=2), w.rng
    f = r.sample(FIRMS, 4)
    big = r.sample(range(110, 400), 2)
    owed = dict(zip(f, [*big, r.randint(30, 90), r.randint(120, 300)]))
    due = dict(zip(f, r.sample([3, 4, 5, 6], 4)))
    for k in r.sample(f, 4):
        w.bill(k, owed[k], w.day(due[k]), r.uniform(20, 40))
    w.mac.mail(f"{f[3]} Billing <billing@{f[3].lower()}.example>", "Payment received", f"We have received your payment of £{owed[f[3]]:.2f}. Thank you.", w.day(0, 8))  # fmt: skip
    L.begin()
    for k in f[:3]:
        L.remind(k, (k,), due[k] - 1, 9)
    L.turn(
        [
            "There are some invoices in my mail. For each one that isn't paid yet, remind me at 9am the day before it's due",
            "Go through the invoices in my mail and set a reminder for 9am the day before each is due. Not for what's already paid",
        ]
    )
    del L.rem[f[2]]
    L.turn(["Keep the ones over £100 and drop the rest", "I only want the ones above 100 pounds, take the others back"])
    L.turn(["How much is that to pay, those that are left?", "And what do the remaining ones come to?"], lambda u: heard(u, says(sum(big))))  # fmt: skip
    L.shift(f[0], d=due[f[0]] + 1)
    L.turn([f"{f[0]} gave me two more days, so move that reminder too", f"I have two days longer for {f[0]}, shift the reminder by that"])  # fmt: skip
    L.turn([f"Was there anything from {f[3]}?", f"And what about {f[3]}, do I owe them anything?"], lambda u: heard(u, ["paid", "payment", "received", "settled", "nothing"]))  # fmt: skip
    L.remind(f[2], (f[2],), due[f[2]] - 1, 9)
    L.turn(["Set the one under £100 again after all", "I do want the small one back that you dropped"])
    return L.task()


# ==================================================================== q_panel
@family("q_panel")
def old_quote(w):
    """Two estimates: now the one is changed, now the other, then both."""
    L, r = Life(w, mails=2), w.rng
    a, b = (p["first"] for p in w.people[:2])
    h1, h2, h3 = r.choice([10, 11, 13]), r.choice([6, 7]), r.choice([14, 16, 17])
    m1, m2 = r.choice([120, 130, 170]), r.choice([85, 95])
    L.begin()
    L.turn(
        [f"Show me an estimate for {a}'s fence: {h1} hours at £45, plus £{m1} for wood", f"Work out {a}'s fence on the screen: {h1} hours at 45 pounds and {m1} pounds for wood"],
        lambda u: shown(u, h1 * 45 + m1),
    )  # fmt: skip
    L.turn(
        [f"And a separate one for {b}'s shed: {h2} hours, same rate, £{m2} for paint", f"Now one just for {b}'s shed, {h2} hours at the same rate and {m2} pounds for paint"],
        lambda u: shown(u, h2 * 45 + m2),
    )  # fmt: skip
    L.turn([f"Back to the fence: it'll be {h3} hours", f"The fence again, that's {h3} hours, not {h1}"], lambda u: shown(u, h3 * 45 + m1))  # fmt: skip
    L.turn([f"And {b} buys the paint themselves, so that's out", f"In the shed one, take the paint out, {b} has some"], lambda u: shown(u, h2 * 45))  # fmt: skip
    L.turn(
        ["I'm charging 50 an hour now, in both of them. What do they come to?", "Make it £50 an hour, for the fence and the shed. What's each one then?"],
        lambda u: shown(u, h3 * 50 + m1, h2 * 50),
    )  # fmt: skip
    L.turn(["And the two together?", "What's that in total, both jobs?"], lambda u: shown(u, h3 * 50 + m1 + h2 * 50))
    L.turn(
        ["What did the fence come to at the very start?", "And what was my first figure for the fence?"],
        lambda u: shown(u, h1 * 45 + m1),
    )
    return L.task()


@family("q_panel")
def second_change(w):
    """Of four changes only one is undone, and the total always fits."""
    L, r = Life(w, mails=2), w.rng
    food, music, room = r.choice([410, 430, 460]), r.choice([210, 220, 240]), r.choice([350, 370, 390])
    bus, food2, music2 = r.choice([140, 160, 180]), food + r.choice([35, 55, 85]), music + r.choice([25, 45, 65])
    L.begin()

    def table(gone=(), **rows):
        def f(u):
            plan = " ".join(u.words(p) for p in lately(u).parts() if p["kind"] != "text")
            return first(
                shown(u, *rows.values(), sum(rows.values())),
                next((f"{x} is still there" for x in gone if fits(plan, x)), None),
            )

        return f

    L.turn(
        [f"Make a table for the summer party with a total: food {food}, music {music}, room {room}, bus {bus}", f"I need a table with a total at the bottom. Summer party: {food} for food, {music} music, {room} room, {bus} bus"],
        table(food=food, music=music, room=room, bus=bus),
    )  # fmt: skip
    L.turn([f"Food is {food2}", f"Make the food {food2}"], table(food=food2, music=music, room=room, bus=bus))
    L.turn(
        [f"And the music {music2}", f"The music is {music2}, too"], table(food=food2, music=music2, room=room, bus=bus)
    )
    L.turn(["No bus", "We don't need the bus, out with it"], table(("bus",), food=food2, music=music2, room=room))
    L.turn(
        ["Undo what I changed about the food, the rest stays as it is now", "The food goes back to what I had first, but leave the other changes"],
        table(("bus",), food=food, music=music2, room=room),
    )  # fmt: skip
    L.turn(
        ["The bus is back, but for half the price", "Put the bus in again, it only costs half of what it did"],
        table(food=food, music=music2, room=room, bus=bus / 2),
    )
    t = food + music2 + room + bus / 2
    L.turn(["We're 25 people. What's that for each?", "How much is that a head with 25 people?"], lambda u: shown(u, t / 25))  # fmt: skip
    L.turn(
        ["And what was the total at the very beginning?", "What did it all come to in my first version?"],
        lambda u: shown(u, food + music + room + bus),
    )
    return L.task()


@family("q_panel")
def percent_chain(w):
    """A discount and a tax on a price that changes, and then the discount goes."""
    L, r = Life(w, mails=2), w.rng
    p, q = r.sample([600, 800, 900, 1100, 1300], 2)
    off = r.choice([10, 15])
    L.begin()
    k = 1 - off / 100
    L.turn([f"A sofa costs £{p}. Show me the price with {off} percent off", f"Show me what a £{p} sofa costs with {off}% off"], lambda u: shown(u, p * k))  # fmt: skip
    L.turn(["Then 20 percent tax comes on top of that", "And add 20% tax to that"], lambda u: shown(u, p * k * 1.2))
    L.turn([f"The sofa is £{q}, I read it wrong", f"It's {q} pounds, not {p}, the rest is the same"], lambda u: shown(u, q * k * 1.2))  # fmt: skip
    L.turn(["Four of us are paying. How much each?", "Split that between four of us"], lambda u: shown(u, q * k * 0.3))
    L.turn(["There's no discount after all. What's it for each of us now?", "They won't give me the discount. How much does each of us pay then?"], lambda u: shown(u, q * 0.3))  # fmt: skip
    L.turn(["And if there are five of us?", "And with one more person?"], lambda u: shown(u, q * 0.24))
    L.turn(
        ["How much more is that in all than it would be with the discount?", "What are we losing altogether without the discount?"],
        lambda u: shown(u, q * 1.2 * off / 100),
    )  # fmt: skip
    return L.task()


@family("q_panel")
def three_at_once(w):
    """Three drafts: a change for all, a change for one, and one that stays behind."""
    L, r = Life(w), w.rng
    a, b, c = w.people[:3]
    A, B, C = a["first"], b["first"], c["first"]
    d = r.randint(1, 4)
    L.begin()
    three = lambda *need, no=(): lambda u: None if fits(drafts(u), *need) and not any(fits(drafts(u), x) for x in no) else f"drafts {drafts(u)[:260]!r}"  # noqa: E731  # fmt: skip

    def theirs(u):
        """Theirs says snacks. What the others are told about it is another matter."""
        own = [str(v) for v in u.fields().values() if named(str(v).strip().split("\n")[0], C)]
        return (
            None
            if own and fits(own[0], "snack", at(9, 30)) and not fits(own[0], "drinks")
            else f"drafts {drafts(u)[:400]!r}"
        )

    L.turn(
        [
            f"Draft three mails, one each to {A}, {B} and {C}: the tour is {on(w, d)} at 10am. {A} should bring the tickets, {B} the map and {C} the drinks. Let me see them",
            f"I want to see three mails before they go out. {A}, {B} and {C} should know that the tour is {on(w, d)} at 10am, and {A} brings the tickets, {B} the map, {C} the drinks",
        ],
        three("ticket", "map", "drink", at(10)),
    )
    L.turn(["It starts at 9:30, change that in all three", "The tour is at 9:30, not 10. That goes for all of them"], three("ticket", "map", "drink", at(9, 30), no=(at(10),)))  # fmt: skip
    L.turn([f"{C} should bring snacks, not drinks", f"In {C}'s, make the drinks snacks"], theirs)  # fmt: skip
    L.mail(a, "ticket", at(9, 30), onday(w, d))
    L.mail(b, "map", at(9, 30), onday(w, d))
    L.turn([f"Send them, but not the one to {C} yet", f"Those to {A} and {B} can go. Keep {C}'s back"])
    L.turn(["Which one haven't I sent?", "Which of them is still waiting?"], lambda u: heard(u, C))
    L.mail(c, "snack", "camera", at(9, 30), onday(w, d), no=("drinks",))
    L.turn(["Ask them for a camera too, and then send it", "They should bring a camera as well. Put that in and off it goes"])  # fmt: skip
    return L.task()


@family("q_panel")
def two_plans(w):
    """Which is cheaper changes twice while the terms change."""
    L, r = Life(w, mails=2), w.rng
    fee = r.choice([120, 130])
    L.begin()

    def cheaper(win, lose, x, y):
        def f(u):
            t = low(" ".join(t for _, t in u.said))  # the panel may well say when the other one is
            if re.search(rf"\b{lose}(?: plan)? (?:is|would be|comes out|works out|wins|costs less|stays|becomes)\b[^.,;]{{0,20}}\b(?:cheaper|less|better)", t):  # fmt: skip
                return f"says {lose} is cheaper: {t[:140]!r}"
            return first(heard(u, win), shown(u, x, y))

        return f

    L.turn(
        [
            f"Show me two phone plans side by side for 12 months. Blue is 15 a month plus {fee} once, Green is 24 a month and nothing else. Which is cheaper?",
            f"Compare two phone plans over 12 months for me on the screen: Blue costs 15 a month and {fee} once, Green 24 a month. Which one's cheaper?",
        ],
        cheaper("green", "blue", 180 + fee, 288),
    )
    L.turn(
        ["And over 24 months?", "What about two years, which is cheaper then?"],
        cheaper("blue", "green", 360 + fee, 576),
    )
    L.turn(["Green has the first three months free. Which one now, still over two years?", "With Green the first 3 months cost nothing. Which is cheaper then, for the same two years?"], cheaper("blue", "green", 360 + fee, 504))  # fmt: skip
    L.turn(["Blue has gone up to 18 a month. And now?", "Now Blue is 18 a month. Which is it then?"], cheaper("green", "blue", 432 + fee, 504))  # fmt: skip
    L.turn(["What's the difference?", "By how much?"], lambda u: shown(u, fee - 72))
    L.turn(
        ["Forget the free months. Which is it?", "The free months are gone again. Which is cheaper?"],
        cheaper("blue", "green", 432 + fee, 576),
    )
    return L.task()


@family("q_panel")
def two_tables(w):
    """Who sits where, moved about on the screen until it goes into a note."""
    L, r = Life(w), w.rng
    six = [p["first"] for p in r.sample(w.people, 6)]
    A, B, C, D, E, F = six
    L.begin()

    def seated(one, two):
        """Each name stands with its table, however the lines are set."""

        def f(text):
            where, now = {}, None
            for row in digits(text).split("\n"):
                here = re.findall(r"table (\d)", row)
                now = here[0] if len(here) == 1 else now  # "Table 1: Ada, Ben" as well as "Ada: table 1"
                for m in re.finditer(r"table (\d)|[a-z]+", row):
                    now = m[1] or now
                    if x := next((n for n in six if low(n) == m[0]), None):
                        where.setdefault(x, now)
            return where == {**dict.fromkeys(one, "1"), **dict.fromkeys(two, "2")}

        return f

    def has(*names):
        def f(u):
            t = " ".join(u.words(p) for p in lately(u).parts() if p["kind"] != "text") or sheet(u)
            lost, more = [x for x in names if not named(t, x)], [x for x in six if x not in names and named(t, x)]
            return f"panel lacks {lost} and has {more}: {t[:200]!r}" if lost or more else None

        return f

    L.turn(
        [f"Show me a seating plan: table 1 {A}, {B} and {C}, table 2 {D}, {E} and {F}", f"I need a seating plan on the screen. {A}, {B}, {C} at table 1 and {D}, {E}, {F} at table 2"],
        has(*six),
    )  # fmt: skip
    L.turn([f"Swap {A} and {D}", f"{A} and {D} should change places"], has(*six))
    L.turn([f"{E} isn't coming", f"{E} has said no, take them off"], has(A, B, C, D, F))
    L.turn([f"{C} wants to sit with {F}", f"Put {C} at the same table as {F}"], has(A, B, C, D, F))
    L.turn(["How many are at table 2 now?", "How many does that make at table 2?"], lambda u: heard(u, says(3)))
    L.turn([f"No, {A} and {D} back to where they were at first", f"Undo the swap of {A} and {D}, only that"], has(A, B, C, D, F))  # fmt: skip
    L.notes["Seating"] = ((seated([A, B], [D, F, C]),), (E,))
    L.turn(["Good, put that in a note called Seating", "That's it. Make it a note, call it Seating"])
    L.turn([f"Who's sitting with {B}?", f"Who does {B} have at the table?"], lambda u: heard(u, A))
    L.notes["Seating"] = ((seated([A, B], [D, E, F, C]),), ())
    L.turn(
        [
            f"{E} can come after all, at the table they had at first. Put that in the note too",
            f"Now {E} is coming, same table as at the start. Change it in the note as well",
        ]
    )
    return L.task()
