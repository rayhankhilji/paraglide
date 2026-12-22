"""What was deleted a breath ago can still be moved: nothing is lost by finishing a sentence."""

import asyncio
import datetime as dt

from paraglide.direct.known import Known
from paraglide.direct.orders import Orders

DAY = dt.datetime(2026, 12, 23)


def make():
    k = Known()
    k.calendars = [("Work", True)]
    k.put("calendar", "x-1", dict(title="Budget review", start=DAY.replace(hour=14), end=DAY.replace(hour=15, minute=30), allday=False, place="Room 4", calendar="Work"))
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
    assert app == "Calendar" and statement.startswith("make new event") and '"Budget review"' in statement and '"Room 4"' in statement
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
