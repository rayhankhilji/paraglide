"""What was deleted a breath ago can still be moved: nothing is lost by finishing a sentence."""

import asyncio
import datetime as dt

import pytest

from paraglide.direct.known import Known
from paraglide.direct.lane import _CLAIMS, _NO_YET_FREE, _PUT_IN, _SHIFT, _WISHES, only_written, spelled
from paraglide.direct.orders import Orders, parse
from paraglide.sheets import Sheets
from paraglide.sheets import parse as arguments

DAY = dt.datetime(2026, 12, 23)


def make():
    k = Known()
    k.calendars = [("Work", True)]
    k.put(
        "calendar",
        "x-1",
        dict(
            title="Budget review",
            start=DAY.replace(hour=14),
            end=DAY.replace(hour=15, minute=30),
            allday=False,
            place="Room 4",
            calendar="Work",
        ),
    )
    k.put("reminders", "r-1", dict(text="Call Tom", due=DAY.replace(hour=9), notes="", done=False))
    return k, Orders(k)


def do(k, o, verb, d, answers=("",)):
    p = asyncio.run(getattr(o, verb)(d))
    p.after(list(answers))
    k.undo.append((p.says, p.back, None))
    return p


def test_a_deleted_event_is_moved_after_all():
    k, o = make()
    do(k, o, "event", {"id": "e1", "gone": True})
    assert not k.have("calendar")
    p = do(k, o, "event", {"id": "e1", "start": "2026-12-24 14:00"}, ['event id "x-2" of calendar "Work"'])
    app, statement = p.steps[0]
    assert (
        app == "Calendar"
        and statement.startswith("make new event")
        and '"Budget review"' in statement
        and '"Room 4"' in statement
    )
    [e] = k.have("calendar")
    assert (e.ref, e.id) == ("e1", "x-2")
    assert e.data["start"] == dt.datetime(2026, 12, 24, 14) and e.data["end"] == dt.datetime(2026, 12, 24, 15, 30)
    assert len(k.undo) == 1  # "undo" does not make it a second time


def test_a_deleted_reminder_comes_back_with_its_new_date():
    k, o = make()
    do(k, o, "reminder", {"id": "r1", "gone": True})
    p = do(k, o, "reminder", {"id": "r1", "due": "2026-12-25 09:00"}, ['reminder id "r-2"'])
    assert '"Call Tom"' in p.steps[0][1]
    [r] = k.have("reminders")
    assert (r.ref, r.id, r.data["due"]) == ("r1", "r-2", dt.datetime(2026, 12, 25, 9))


@pytest.mark.parametrize(
    "text",
    [
        "What should I write back to Felix? Draft it",
        "Answer Lena's email for me, let me see it first",
        "Write a reply to Tom for me",
        "Don't send it yet, draft it",
        "Help me reply to Yuki's email",
    ],
)
def test_a_draft_is_never_sent(text):
    assert only_written(text)


@pytest.mark.parametrize(
    "text",
    [
        "Text Ana that I'm late",
        "Send the draft",
        "Reply to Tom that Friday works",
        "Draft a reply to Ana and send it",
        "Mail Yuki: the budget is approved. No need to show me, send it",
    ],
)
def test_what_is_to_be_sent_is_sent(text):
    assert not only_written(text)


def test_words_are_spelled_the_way_they_were_said():
    said = "write a note hardware store with screws paint and tape in it"
    assert spelled({"title": "Hardware store", "text": "screns\npaint\ntape"}, said)["text"] == "screws\npaint\ntape"
    assert (
        spelled({"text": "Their stand is there", "id": "n1"}, "is the stand still there")["text"]
        == "Their stand is there"
    )


def test_the_same_button_again_takes_the_old_one_s_place():
    s = Sheets()
    s.show("reply", "Reply")
    send = {"buttons": [{"label": "Send", "main": True, "do": 'text {"to":"Ana","text":"old"}'}]}
    first = s.part(send)["part"]["id"]
    assert (
        s.part(
            {
                "buttons": [
                    {"label": "Send", "main": True, "do": 'text {"to":"Ana","text":"new"}'},
                    {"label": "Edit", "ask": "Change it"},
                ]
            }
        )["part"]["id"]
        == first
    )
    assert len(s.open["reply"].parts) == 1


def test_no_and_yes_at_once_is_caught():
    both = lambda t: bool(_NO_YET_FREE.search(t))  # noqa: E731
    assert both("No, you have Budget review from 4 to 5 on Thursday, but 2pm itself is free.")
    assert both("No, you're not free at 2pm: Budget review is from 16:00 to 17:00, but 14:00 is clear.")
    assert not both("No, you're not free at 2: you have the Dentist from 2 to 3.")
    assert not both("Yes, Thursday at 2 is free.")


def test_a_missing_quote_does_not_cost_a_round():
    assert parse('event {"title":"Dinner","start":"2026-12-24 19:00","minutes:60,"place":"The Ivy"}') == (
        "event",
        {"title": "Dinner", "start": "2026-12-24 19:00", "minutes": 60, "place": "The Ivy"},
    )
    assert parse('event {"title":"Dinner","start":"2026-12-24 19:00","minutes:60}')[1]["minutes"] == 60


def test_said_to_be_sent_needs_something_sent():
    claim, proof = next((c, p) for c, p in _CLAIMS if c.search("Sent."))
    assert claim.search("Added dinner with Hana to Thursday at 7 and sent her a yes.")
    assert not claim.search("The photos Tom sent are on the desktop.")
    assert proof.search("mail sent to Hana")


def test_a_table_row_without_its_bracket_is_read():
    part = arguments(
        "part", '{"table":[["","Train","Plane"],"Speed","Slow","Fast"],"Cost","Often less","Often more"]]}'
    )["part"]
    assert part["table"] == [["", "Train", "Plane"], ["Speed", "Slow", "Fast"], ["Cost", "Often less", "Often more"]]


def test_put_it_in_does_not_move_what_is_there():
    new = lambda t: bool(_PUT_IN.search(t)) and not _SHIFT.search(t)  # noqa: E731
    assert new("Yoga tomorrow at 6pm, put it in the calendar")
    assert new("Book a call with Ana tomorrow at 3")
    assert not new("Actually put it in the calendar for Friday instead")
    assert not new("Move yoga to 6pm")


def test_a_half_that_is_missing_is_seen():
    missing = lambda t, *did: any(w.search(t) and not any(p.search(d) for d in did) for w, p in _WISHES)  # noqa: E731
    ask = "Find my flight, put it in the calendar and remind me to check in"
    assert missing(ask, "e5 added: 'Flight'")
    assert not missing(ask, "e5 added: 'Flight'", "r4 added: 'Check in'")
    assert missing("Say yes to Ana and put it in my calendar", "e5 added: 'Lunch'")


def test_a_currency_stands_before_its_number():
    s = Sheets()
    s.show("bill", "Split the bill")
    part = s.part({"slider": "bill", "min": 0, "max": 500, "value": 120, "after": "£"})["part"]
    assert part["before"] == "£" and "after" not in part
