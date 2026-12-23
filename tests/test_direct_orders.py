"""What was deleted a breath ago can still be moved: nothing is lost by finishing a sentence."""

import asyncio
import datetime as dt

import pytest

from paraglide.direct.known import Known
from paraglide.direct.lane import only_written, summed
from paraglide.direct.orders import Orders, Wrong, parse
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


def test_a_missing_quote_does_not_cost_a_round():
    assert parse('event {"title":"Dinner","start":"2026-12-24 19:00","minutes:60,"place":"The Ivy"}') == (
        "event",
        {"title": "Dinner", "start": "2026-12-24 19:00", "minutes": 60, "place": "The Ivy"},
    )
    assert parse('event {"title":"Dinner","start":"2026-12-24 19:00","minutes:60}')[1]["minutes"] == 60


def test_a_table_row_without_its_bracket_is_read():
    part = arguments(
        "part", '{"table":[["","Train","Plane"],"Speed","Slow","Fast"],"Cost","Often less","Often more"]]}'
    )["part"]
    assert part["table"] == [["", "Train", "Plane"], ["Speed", "Slow", "Fast"], ["Cost", "Often less", "Often more"]]


def test_a_currency_stands_before_its_number():
    s = Sheets()
    s.show("bill", "Split the bill")
    part = s.part({"slider": "bill", "min": 0, "max": 500, "value": 120, "after": "£"})["part"]
    assert part["before"] == "£" and "after" not in part


@pytest.mark.parametrize(
    ("said", "heard"),
    [
        ("£{12.50+30+7.25} in all", "£49.75 in all"),
        ("£{1.5+1.5} each", "£3.00 each"),
        ("{3.5*60} minutes", "210 minutes"),
        ("{ceil(35/10*2)} litres", "7 litres"),
        ("{48,400/5} steps", "9,680 steps"),
        ("the field {reply} of {p2}", "the field {reply} of {p2}"),
    ],
)
def test_sums_are_worked_out_and_read_well(said, heard):
    assert summed(said) == heard


def test_a_letter_with_a_gap_in_it_does_not_go_out():
    with pytest.raises(Wrong, match="still to be filled in"):
        parse('mail {"to":"c1","subject":"Hi","text":"Hi Ana, see you there.\\n[Your Name]"}')
    assert parse('text {"to":"Ana","text":"See you [maybe] at 5"}')


def test_a_mail_put_away_comes_back_when_they_ask():
    k, o = make()

    async def boxes(*_):
        return [["iCloud"], [["INBOX", "Archive"]]]

    k._get = boxes
    for n in (7, 8):
        mail = dict(sender="Taxi", address="a@t.example", subject=f"Points {n}", at=DAY, read=True)
        k.put("mail", n, mail)
    do(k, o, "mail", {"id": ["m1", "m2"], "move": "archive"})
    assert not k.have("mail") and "m1 from Taxi 'Points 7'" in "\n".join(k._say_mail())
    p = do(k, o, "mail", {"id": "m2", "move": "inbox"})
    archive = 'mailbox "Archive" of account "iCloud"'
    assert p.steps == [("Mail", f"move (every message of {archive} whose id is 8) to inbox")]
    assert "m2 from" not in "\n".join(k._say_mail())


def test_a_note_written_again_says_what_it_said():
    k, o = make()
    k.put("notes", "n-1", dict(title="Party", text="Party\nChairs: 24\nPlates: 65"))
    p = do(k, o, "note", {"id": "n1", "text": "Chairs: 30\nPlates: 65"})
    assert p.says == "n1 rewritten: note 'Party' (it said before: Chairs: 24)"


def test_what_is_done_at_set_times_is_written_changed_and_taken_back(tmp_path):
    from paraglide.direct import regular

    k, o = make()
    with pytest.raises(Wrong):  # no app here that has a clock
        asyncio.run(o.every({"at": "08:00", "days": "weekdays", "do": "Read me my day"}))
    k.regular = str(tmp_path / "regular.json")

    def run(d):
        p = asyncio.run(o.every(d))
        p.after([])
        k.turn += 1
        k.undo.append((p.says, p.back, p.gone, k.turn))
        return p

    run({"at": "8:00", "days": "weekdays", "do": "Read me my day"})
    run({"at": "19:00", "days": ["Thursday"], "say": "Bins out"})
    assert [regular.told(r) for r in regular.load(k.regular)] == [
        "weekdays at 08:00: Read me my day",
        "thu at 19:00: say 'Bins out'",
    ]
    assert "s2 thu at 19:00" in k.describe({"calendar"})
    run({"id": "s1", "at": "07:15"})
    run({"id": "s2", "gone": True})
    assert [r["at"] for r in regular.load(k.regular)] == ["07:15"]
    o.undo().after([])
    assert [r["id"] for r in regular.load(k.regular)] == ["s1", "s2"]
    for bad in ({"at": "25:00", "days": "daily", "do": "x"}, {"at": "08:00", "do": "x"}, {"id": "s9", "gone": True}):
        with pytest.raises(Wrong):
            asyncio.run(o.every(bad))


def test_a_series_in_the_calendar():
    _, o = make()
    p = asyncio.run(o.event({"title": "Yoga", "start": "2026-12-29 18:00", "repeat": "weekly"}))
    assert 'recurrence:"FREQ=WEEKLY"' in p.steps[0][1]


def test_a_mail_in_the_trash_comes_back():
    k, o = make()
    mail = dict(sender="Sam", address="s@t.example", subject="Tickets", at=DAY, read=True, post="ab@post.example")
    k.put("mail", 7, mail)
    p = do(k, o, "mail", {"id": "m1", "move": "trash"})
    assert p.steps == [("Mail", "delete (every message of inbox whose id is 7)")]
    back = [("Mail", 'move (every message of trash mailbox whose message id is "ab@post.example") to inbox')]
    assert p.back == back
    assert do(k, o, "mail", {"id": "m1", "move": "inbox"}).steps == back


def test_files_are_still_known_in_the_folder_they_went_to():
    k, o = make()
    for n in ("a.jpg", "b.jpg"):
        k.put("files", f'item "{n}" of desktop', dict(name=n, place="desktop", where="desktop", kind="JPEG image"))
    do(k, o, "folder", {"name": "Tiles"})
    do(k, o, "file", {"id": ["f1", "f2"], "to": "Tiles"})
    do(k, o, "file", {"id": "f3", "name": "Kitchen"})
    assert "f1 'a.jpg' is in Kitchen" in "\n".join(k._say_files())
    p = do(k, o, "file", {"id": "f1", "to": "desktop"})
    assert p.steps == [("Finder", 'move item "a.jpg" of folder "Kitchen" of desktop to desktop')]
    assert p.back == [("Finder", 'move item "a.jpg" of desktop to folder "Kitchen" of desktop')]
    assert "a.jpg' is in" not in "\n".join(k._say_files())


def test_a_number_they_say_is_somebody():
    k, o = make()

    async def get(app, what):
        return [
            ["p1", "p2"],
            ["Sam Weber", "Lena Novak"],
            [["s@x.example"], []],
            [["+44 7700 906625"], ["07700 900001"]],
        ]

    k._get = get
    asyncio.run(k._by_number("I missed a call from 07700 906625, text them"))
    assert [i.data["name"] for i in k.have("people")] == ["Sam Weber"]
    assert asyncio.run(o.reach("07700 906625", "phones"))[1] == "Sam Weber"
