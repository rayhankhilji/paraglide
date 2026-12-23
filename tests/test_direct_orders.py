"""What was deleted a breath ago can still be moved: nothing is lost by finishing a sentence."""

import asyncio
import re
import datetime as dt

from types import SimpleNamespace
from unittest.mock import AsyncMock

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
    # The same words again are no change, and must not pass for one.
    with pytest.raises(Wrong, match="says exactly that already"):
        do(k, o, "note", {"id": "n1", "text": "Party\nChairs: 30\nPlates: 65"})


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
            ["", ""],
        ]

    k._get = get
    asyncio.run(k._by_number("I missed a call from 07700 906625, text them"))
    assert [i.data["name"] for i in k.have("people")] == ["Sam Weber"]
    assert asyncio.run(o.reach("07700 906625", "phones"))[1] == "Sam Weber"


def test_contacts_are_made_and_changed():
    k, o = make()
    k.names = []
    p = do(
        k, o, "person", {"name": "Ana Costa", "phone": "07700 900321"}, ['person id "p-9" of application "Contacts"']
    )
    assert p.steps[0][1] == 'make new person with properties {first name:"Ana", last name:"Costa"}'
    assert p.steps[-1] == ("Contacts", "save") and p.kind == "person" and p.made in p.steps[1][1]
    p = do(k, o, "person", {"id": "c1", "phone": "07700 900999", "email": "ana@x.example"})
    assert "it was 07700 900321" in p.says and "make new email" in p.steps[1][1]
    assert 'to "07700 900321"' in p.back[0][1]
    assert k.items["c1"].data["phones"] == ["07700 900999"]


def test_a_mail_is_passed_on():
    k, o = make()
    k.put("mail", 7, dict(sender="Sam", address="s@t.example", subject="Tickets", at=DAY, read=True, post="ab@post"))
    k.put("people", "p1", dict(name="Ana", emails=["ana@x.example"], phones=[]))
    p = asyncio.run(o.mail({"fwd": "m1", "to": "c1"}))
    assert p.steps[0][1] == 'forward (first message of inbox whose message id is "ab@post") without opening window'
    assert 'address:"ana@x.example"' in p.steps[1][1] and p.steps[-1][1].startswith("send ")


def test_the_computer_itself_only_with_the_desktop_app():
    k, o = make()
    with pytest.raises(Wrong):
        asyncio.run(o.mac({"volume": 30}))
    k.mac = True
    p = do(k, o, "mac", {"volume": 30}, ["55"])
    k.music = dict(app="Spotify", state="playing", volume=70)
    assert asyncio.run(o.mac({"volume": 30})).steps == [("Spotify", "set sound volume to 30")]
    o.said = "set the mac's volume to 30"
    assert asyncio.run(o.mac({"volume": 30})).steps == [("Mac", "volume 30")]
    assert p.steps == [("Mac", "volume 30")] and p.back == [("Mac", "volume 55")] and "it was 55" in p.says


def test_where_a_file_is():
    from paraglide.direct.known import Item
    from paraglide.direct.orders import path_of

    at = lambda place: path_of(Item("f1", "files", "", dict(name="a.pdf", place=place)))  # noqa: E731
    assert at("desktop") == "Desktop/a.pdf"
    assert at('folder "Taxes" of folder "Documents" of home') == "Documents/Taxes/a.pdf"
    assert at('folder "Trip" of desktop') == "Desktop/Trip/a.pdf"


def test_the_newest_of_a_full_folder_is_the_one_shown():
    k, _ = make()
    n = 200
    when = {f"{i}.pdf": dt.datetime(2026, 1, 1) + dt.timedelta(days=(i * 37) % n) for i in range(n)}

    async def get(app, what):
        if "creation date" in what:
            return [str(v) for v in when.values()]
        return [list(when), ["Document"] * n]

    async def learn():
        k.dates = SimpleNamespace(read=lambda t: dt.datetime.fromisoformat(t))

    k._get, k._learn_dates = get, learn
    head, rows = asyncio.run(k._find_files("Downloads"))
    newest = max(when, key=when.get)
    assert repr(newest) in rows[0] and "of 200" in head and len(rows) < n


def test_a_folder_made_elsewhere_is_the_one_meant():
    k, o = make()
    k.item("files", 'item "a.pdf" of desktop', dict(name="a.pdf", place="desktop", where="desktop", kind="Document"))
    k.order["files"] = ["f1"]
    asyncio.run(o.folder({"name": "Taxes", "in": "Documents"}))
    for to in ("Taxes", "Documents/Taxes"):
        p = asyncio.run(o.file({"id": "f1", "to": to}))
        assert p.steps == [("Finder", 'move item "a.pdf" of desktop to folder "Taxes" of folder "Documents" of home')]
    k.look_in = AsyncMock()
    p = asyncio.run(o.file({"id": "f1", "to": "Pictures/Taxes"}))
    assert p.steps[0][1] == 'make new folder at folder "Pictures" of home with properties {name:"Taxes"}'
    assert p.steps[1][1].endswith('to folder "Taxes" of folder "Pictures" of home')
    p.after([""] * 2)
    b = k.item(
        "files", 'item "b.pdf" of desktop', dict(name="b.pdf", place="desktop", where="desktop", kind="Document")
    )
    p = asyncio.run(o.file({"id": b.ref, "to": "Taxes", "copy": True}))  # the one made last
    assert len(p.steps) == 1 and p.steps[0][1].endswith('to folder "Taxes" of folder "Pictures" of home')
    p = asyncio.run(o.folder({"name": "Documents/Trip"}))
    assert 'at folder "Documents" of home' in p.steps[0][1] and 'name:"Trip"' in p.steps[0][1]


def test_nothing_goes_to_a_name_that_is_only_alike():
    k, o = make()
    k.names = ["Hana Marsh", "Jon Reed"]
    k.put("people", "p1", dict(name="Hana Marsh", emails=["h@x.example"], phones=[]))
    k.put("people", "p2", dict(name="Jon Reed", emails=["j@x.example"], phones=[]))
    k._by_ear("Send Ana the plan", {"send", "ana", "the", "plan"})
    k.order["people"] = ["c1", "c2"]
    assert "nearest to 'Ana'" in k._say_people()[0] and "nearest" not in k._say_people()[1]
    with pytest.raises(Wrong, match="ask if they mean Hana"):
        asyncio.run(o.reach("c1", "emails"))
    k._by_ear("Send John the plan", {"send", "john", "the", "plan"})
    assert asyncio.run(o.reach("c2", "emails")) == ("j@x.example", "Jon Reed")
    k._by_ear("Yes, Hana", {"yes", "hana"})
    assert asyncio.run(o.reach("c1", "emails")) == ("h@x.example", "Hana Marsh")


def test_a_mailbox_too_big_to_search_is_read_from_the_newest():
    k, _ = make()
    k.dates = SimpleNamespace(read=lambda t: None)
    rows = [["1", "2"], ["Ana <a@x.example>", "Shop <s@x.example>"], ["Boiler man", "Sale"], ["", ""], ["true"] * 2, ["p1", "p2"]]  # fmt: skip

    async def get(app, what):
        if " whose (subject" in what:
            raise LookupError("script_timeout")
        return rows if "messages 1 thru" in what else "He comes on the 9th."

    async def archive():
        raise LookupError("none")

    k._get, k.archive = get, archive
    _, found = asyncio.run(k._find_mail("boiler"))
    assert len(found) == 1 and "Boiler man" in found[0] and "the 9th" in found[0]


def test_an_answer_that_was_cut_off_is_not_taken_for_a_list():
    k, _ = make()

    async def ask(app, what):
        return '{{"1", "2"}, {"Ana", "Le', None

    k.ask = ask
    with pytest.raises(LookupError, match="too long"):
        asyncio.run(k._get("Contacts", "get {id, name} of (every person)"))


def test_long_mails_do_not_hide_the_ones_after_them():
    k, _ = make()
    k.dates = SimpleNamespace(read=lambda t: None)
    n, asked = 30, []

    async def ask(app, what):
        if "content of (messages" in what:
            asked.append(what)
            first = int(re.search(r"messages (\d+) thru", what)[1])
            texts = ", ".join(f'"mail {i} {"x" * 20_000}"' for i in range(first, n + 1))
            return ("{" + texts + "}")[:240_000], None
        if "unread count" in what:
            return "3", None
        column = lambda f: "{" + ", ".join(f'"{f(i)}"' for i in range(1, n + 1)) + "}"  # noqa: E731
        return "{" + ", ".join([column(str)] + [column(lambda i: f"a{i}@x.example")] * 5) + "}", None

    k.ask, k.whole = ask, True
    asyncio.run(k._read_mail())
    assert [i.data["body"].split()[1] for i in k.have("mail")] == [str(i) for i in range(1, n + 1)]
    assert len(asked) == 3
