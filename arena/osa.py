"""The scriptable half of a pretend Mac: apps with real state, and enough AppleScript to change it.

`Mac.tell(app, statement)` answers what `osascript -s s` would print, or raises
Fail with its complaint. A test then looks at the state, never at what a model
says it did. Statements outside the subset fail as they would on a Mac: wrong
names, missing items and bad syntax are errors here too.
"""

from __future__ import annotations

import html
import datetime as dt
import itertools
import random
import re

DT = dt.datetime


class Fail(Exception):
    pass


class Const(str):
    """A bare word such as `playing` or `missing value`: printed without quotes."""


MISSING = Const("missing value")
_ids = itertools.count(4711)


class Obj:
    def __init__(self, cls, props=None, kids=None, parent=None, ident=None):
        self.cls, self.props, self.kids, self.parent = cls, dict(props or {}), kids or {}, parent
        self.props.setdefault(
            "id", ident if ident is not None else next(_ids) if cls == "message" else f"x-{cls}-{next(_ids)}"
        )
        for items in self.kids.values():
            for k in items:
                k.parent = self

    def add(self, cls, obj, first=False):
        obj.parent = self
        self.kids.setdefault(cls, []).insert(0 if first else len(self.kids.get(cls, [])), obj)
        return obj

    def gone(self):
        for items in self.parent.kids.values() if self.parent else ():
            if self in items:
                items.remove(self)

    def __getitem__(self, k):
        return self.props.get(k)

    def __repr__(self):
        return f"<{self.cls} {self.props.get('name') or self.props.get('subject') or self.props['id']}>"


# ---- what each app has: class -> (properties, elements, writable properties)
P = {
    "message": "id,subject,sender,date received,date sent,read status,flagged status,content,junk mail status,deleted status,mailbox,was replied to,was forwarded,reply to,message id,all headers,message size",
    "outgoing message": "id,subject,content,visible,sender,message signature",
    "to recipient": "name,address",
    "cc recipient": "name,address",
    "bcc recipient": "name,address",
    "recipient": "name,address",
    "attachment": "name,id",
    "mailbox": "name,unread count,account,id",
    "account": "description,name,id,email addresses,enabled,full name,service type,default folder",
    "calendar": "name,uid,writable,description,id,title",
    "event": "summary,start date,end date,allday event,location,description,uid,url,id,recurrence,status,sequence,title",
    "attendee": "display name,email,participation status",
    "list": "name,id,color,emblem",
    "reminder": "name,body,due date,allday due date,completed,completion date,priority,remind me date,flagged,id,creation date,modification date,container",
    "note": "name,body,plaintext,id,creation date,modification date,container,shared",
    "folder": "name,id,container,kind,creation date,modification date,size,comment,url",
    "file": "name,id,container,kind,creation date,modification date,size,name extension,comment,url",
    "item": "name,id,container,kind,creation date,modification date,size,name extension,comment,url",
    "chat": "name,id,account",
    "participant": "name,id,handle,first name,last name,full name,account",
    "buddy": "name,id,handle,first name,last name,full name",
    "service": "name,id,service type",
    "person": "name,first name,last name,organization,note,birth date,id,job title,nickname,middle name,department,company",
    "email": "value,label,id",
    "phone": "value,label,id",
    "address": "value,label,id,street,city,zip,country,formatted address",
    "group": "name,id",
    "track": "name,artist,album,id,duration,track number,popularity,spotify url,played count,genre,year,loved,favorited,album artist,time,persistent id,rating,database id",
    "playlist": "name,id,duration,time,persistent id",
    "user playlist": "name,id",
    "window": "name,id,title,index,visible,bounds,url",
    "tab": "name,id,title,url,loading,index,text,source",
    "document": "name,id,url,text,modified,source",
}
APP_PROPS = {
    "Mail": "inbox,sent mailbox,drafts mailbox,trash mailbox,junk mailbox,outbox,unread count,selection,name,version",
    "Calendar": "name,version",
    "Reminders": "default list,default account,name,version",
    "Notes": "default account,default folder,selection,name,version",
    "Messages": "name,version",
    "Contacts": "my card,selection,name,version",
    "Spotify": "current track,player state,sound volume,shuffling,repeating,player position,shuffling enabled,repeating enabled,name,version",
    "Music": "current track,current playlist,player state,sound volume,shuffle enabled,shuffle mode,song repeat,player position,mute,name,version,library playlist",
    "TV": "current track,player state,sound volume,name,version",
    "Safari": "name,version,current tab,active tab",
    "Google Chrome": "name,version,active tab",
    "Finder": "desktop,home,startup disk,selection,insertion location,trash,name,version,frontmost,visible",
    "TextEdit": "name,version",
    "Keynote": "name,version",
    "Pages": "name,version",
    "Numbers": "name,version",
}
KIDS = {
    "Mail": "message,outgoing message,mailbox,account,signature,to recipient,cc recipient,bcc recipient,recipient,mail attachment,window",
    "Calendar": "calendar,event,attendee,display alarm,sound alarm,window",
    "Reminders": "list,reminder,account,window",
    "Notes": "note,folder,account,attachment,window",
    "Messages": "chat,participant,buddy,service,account,window",
    "Contacts": "person,group,email,phone,address,window",
    "Spotify": "track,window",
    "Music": "track,playlist,user playlist,window",
    "TV": "track,playlist,window",
    "Safari": "window,tab,document",
    "Google Chrome": "window,tab",
    "Finder": "item,file,folder,window,disk,document file",
    "TextEdit": "document,window",
    "Keynote": "document,window",
    "Pages": "document,window",
    "Numbers": "document,window",
}
PLURAL = {"person": "people", "address": "addresses", "mailbox": "mailboxes"}
RO = {
    "id",
    "uid",
    "date received",
    "date sent",
    "sender",
    "plaintext",
    "creation date",
    "modification date",
    "duration",
    "mailbox",
    "unread count",
    "kind",
    "size",
}
RO_BY = {"outgoing message": RO - {"sender"}, "message": RO | {"subject", "content"}, "mailbox": RO - {"mailbox"}}
CONSTS = "missing value,playing,paused,stopped,yes,no,ask,true,false,off,one,all,iMessage,SMS,RCS,none".split(",")
UNITS = {"minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800}
ORD = {w: i for i, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth".split(), 1)}
MONTHS = "January February March April May June July August September October November December".split()
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
_TOK = re.compile(
    r'\s*(?:"((?:[^"\\]|\\.)*)"|(\d+(?:\.\d+)?)|([A-Za-z_][A-Za-z0-9_]*(?:\'s\b)?)|(≤|≥|≠|<=|>=|/=|[{}(),:&=<>+\-*/^¬]))'
)


def tokens(text):
    out, i = [], 0
    text = text.rstrip()
    while i < len(text):
        m = _TOK.match(text, i)
        if not m:
            raise Fail(f"syntax error: Expected expression but found unknown token. (-2741) near {text[i : i + 12]!r}")
        if m[1] is not None:
            out.append(("str", re.sub(r"\\(.)", lambda k: {"n": "\n", "t": "\t", "r": "\r"}.get(k[1], k[1]), m[1])))
        elif m[2]:
            out.append(("num", float(m[2]) if "." in m[2] else int(m[2])))
        elif m[3]:
            w = m[3]
            if w.endswith("'s"):
                out += [("word", w[:-2]), ("poss", "'s")]
            else:
                out.append(("word", w))
        else:
            out.append(("sym", m[4]))
        i = m.end()
    return out


class Parser:
    def __init__(self, app, text):
        self.t, self.i, self.app = tokens(text), 0, app
        props = set(APP_PROPS[app].split(","))
        self.classes = {}
        for c in KIDS[app].split(",") + ["item", "window"]:
            self.classes[c] = (c, False)
            self.classes[PLURAL.get(c, c + "s")] = (c, True)
            props |= set(P.get(c, "name,id").split(","))
        props |= {
            "class",
            "time",
            "day",
            "month",
            "year",
            "weekday",
            "length",
            "short date string",
            "date string",
            "time string",
            "properties",
            "hours",
            "minutes",
            "seconds",
        }
        self.props = props

    # -- small helpers
    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ("end", "")

    def words(self, phrase):
        ws = phrase.split()
        for k, w in enumerate(ws):
            kind, v = self.peek(k)
            if kind != "word" or v.lower() != w:
                return False
        return True

    def take(self, phrase):
        if self.words(phrase):
            self.i += len(phrase.split())
            return True
        return False

    def sym(self, s):
        if self.peek() == ("sym", s):
            self.i += 1
            return True
        return False

    def need(self, s):
        if not (self.sym(s) if not s[0].isalpha() else self.take(s)):
            self.odd(f"“{s}”")

    def odd(self, wanted="end of line"):
        kind, v = self.peek()
        what = {
            "end": "end of script",
            "word": "identifier",
            "str": '“"”',
            "num": "number",
            "sym": f"“{v}”",
            "poss": "“'s”",
        }[kind]
        raise Fail(f"syntax error: Expected {wanted} but found {what}. (-2741)")

    def longest(self, table):
        best = None
        for name in table:
            if self.words(name) and (best is None or len(name.split()) > len(best.split())):
                best = name
        return best

    # -- statements
    def statement(self):
        if self.take("if"):
            cond = ("runs",) if self.take("it is running") else self.expr()
            self.need("then")
            return ("if", cond, self.statement())
        node = self.command()
        if self.peek()[0] != "end":
            self.odd()
        return node

    def command(self):
        for verb in (
            "next track",
            "previous track",
            "back track",
            "playpause",
            "pause",
            "stop",
            "resume",
            "fast forward",
            "rewind",
            "synchronize",
            "activate",
            "launch",
            "check for new mail",
            "reload calendars",
            "empty trash",
        ):
            if self.words(verb):
                self.i += len(verb.split())
                if verb in ("synchronize", "check for new mail") and self.peek()[0] != "end":
                    self.expr()
                return ("do", verb)
        if self.words("get running") and self.peek(2)[0] == "end":
            self.i += 2
            return ("get", ("runs",))
        if self.take("get"):
            return ("get", self.expr())
        if self.take("count"):
            self.take("of")
            return ("get", ("count", self.expr()))
        if self.take("set"):
            a = self.expr()
            self.need("to")
            return ("set", a, self.expr())
        if self.take("make"):
            self.take("a")
            self.need("new")
            name = self.longest(self.classes)
            if not name:
                self.odd("class name")
            self.i += len(name.split())
            at = props = None
            while self.peek()[0] != "end":
                if self.words("at") or self.words("in"):
                    self.i += 1
                    at = self.place()
                elif self.take("with properties"):
                    props = self.expr()
                elif self.take("with data"):
                    self.expr()
                else:
                    break
            return ("make", self.classes[name][0], at, props)
        if self.take("play"):
            if self.peek()[0] == "end":
                return ("do", "play")
            self.take("track") if self.peek()[0] == "word" and self.peek(1)[
                0
            ] == "str" and self.app == "Spotify" else None
            what = self.expr()
            if self.take("in context"):
                self.expr()
            return ("play", what)
        if self.take("send"):
            what = self.expr()
            to = self.expr() if self.take("to") else None
            return ("send", what, to)
        if self.take("reply to") or self.take("reply"):
            what = self.expr()
            opts = {}
            while self.words("with") or self.words("without") or self.words("opening") or self.words("reply"):
                on = not self.words("without")
                self.i += 1
                for o in ("opening window", "reply to all", "window", "to all"):
                    if self.take(o):
                        opts[o.replace("opening ", "").replace("reply ", "")] = on
                self.take("and")
            return ("reply", what, opts)
        if self.take("forward"):
            what = self.expr()
            while self.peek()[0] != "end":
                self.i += 1
            return ("forward", what)
        if self.take("delete"):
            return ("delete", self.expr())
        for verb in ("move", "duplicate"):
            if self.take(verb):
                what = self.expr()
                to = None
                if self.take("to"):
                    to = self.place()
                return (verb, what, to)
        for verb in (
            "show",
            "reveal",
            "open",
            "close",
            "quit",
            "save",
            "select",
            "switch view to",
            "view calendar",
            "mark",
        ):
            if self.take(verb):
                if self.peek()[0] != "end" and verb not in ("quit",):
                    self.expr() if verb != "switch view to" else setattr(self, "i", len(self.t))
                self.i = len(self.t)
                return ("do", verb)
        return ("get", self.expr())

    def place(self):
        self.take("the")
        if self.take("end of") or self.take("beginning of") or self.take("the end of"):
            return self.expr()
        if self.take("end") or self.take("beginning"):
            return None
        return self.expr()

    # -- expressions
    def expr(self):
        return self.or_()

    def or_(self):
        a = self.and_()
        while self.take("or"):
            a = ("bin", "or", a, self.and_())
        return a

    def and_(self):
        a = self.not_()
        while self.take("and"):
            a = ("bin", "and", a, self.not_())
        return a

    def not_(self):
        if self.take("not"):
            return ("not", self.not_())
        return self.cmp()

    CMP = [
        ("is not equal to", "≠"), ("is equal to", "="), ("does not equal", "≠"), ("equals", "="), ("is not in", "notin"), ("is not contained by", "notin"), ("is in", "in"), ("is contained by", "in"),
        ("is greater than or equal to", "≥"), ("is less than or equal to", "≤"), ("is not greater than", "≤"), ("is not less than", "≥"), ("is greater than", ">"), ("is less than", "<"), ("greater than or equal to", "≥"), ("less than or equal to", "≤"), ("greater than", ">"), ("less than", "<"),
        ("is not after", "≤"), ("is not before", "≥"), ("comes after", ">"), ("comes before", "<"), ("is after", ">"), ("is before", "<"),
        ("does not contain", "notcontains"), ("doesn't contain", "notcontains"), ("contains", "contains"), ("contain", "contains"), ("starts with", "starts"), ("start with", "starts"), ("begins with", "starts"), ("begin with", "starts"), ("ends with", "ends"), ("end with", "ends"), ("is not", "≠"), ("isn't", "≠"), ("is", "="),
    ]  # fmt: skip

    def cmp(self):
        a = self.cat()
        while True:
            op = None
            for s, o in (
                ("=", "="),
                ("≠", "≠"),
                ("/=", "≠"),
                ("<=", "≤"),
                (">=", "≥"),
                ("≤", "≤"),
                ("≥", "≥"),
                ("<", "<"),
                (">", ">"),
            ):
                if self.sym(s):
                    op = o
                    break
            if op is None:
                for s, o in self.CMP:
                    if self.take(s):
                        op = o
                        break
            if op is None:
                return a
            a = ("bin", op, a, self.cat())

    def cat(self):
        a = self.add()
        while self.sym("&"):
            a = ("bin", "&", a, self.add())
        return a

    def add(self):
        a = self.mul()
        while self.peek() in (("sym", "+"), ("sym", "-")):
            op = self.peek()[1]
            self.i += 1
            a = ("bin", op, a, self.mul())
        return a

    def mul(self):
        a = self.un()
        while True:
            if self.sym("*"):
                a = ("bin", "*", a, self.un())
            elif self.sym("/"):
                a = ("bin", "/", a, self.un())
            elif self.take("div"):
                a = ("bin", "div", a, self.un())
            elif self.take("mod"):
                a = ("bin", "mod", a, self.un())
            else:
                return a

    def un(self):
        if self.sym("-"):
            return ("bin", "-", ("lit", 0), self.un())
        a = self.chain()
        while self.take("as"):
            if self.take("list"):
                kind = "list"
            elif self.peek()[0] == "word":
                kind = self.peek()[1].lower()
                self.i += 1
                if kind == "unicode":
                    self.take("text")
                    kind = "text"
            else:
                self.odd("class name")
            a = ("as", a, kind)
        return a

    def chain(self, inner=False):
        a = self.prim()
        while self.peek()[0] == "poss":
            self.i += 1
            a = ("of", self.prim(), a)
        if (self.words("of") or self.words("in")) and self.peek(1)[0] != "end":
            self.i += 1
            self.take("the")
            a = ("of", a, self.chain(True))
        # The filter is on the outermost element, so only the outermost chain reads it.
        if not inner and (self.words("whose") or self.words("where") or self.words("that")):
            self.i += 1
            self.take("it")
            a = ("whose", a, self.or_())
        return a

    def prim(self):
        self.take("the")
        kind, v = self.peek()
        if kind == "str" or kind == "num":
            self.i += 1
            if kind == "num" and self.peek()[0] == "word" and re.fullmatch("st|nd|rd|th", self.peek()[1]):
                self.i += 1
                return self.elem_after(("idx", ("lit", v)))
            return ("lit", v)
        if self.sym("("):
            e = self.expr()
            self.need(")")
            return e
        if self.sym("{"):
            items, rec = [], None
            if self.sym("}"):
                return ("list", [])
            while True:
                name = self.longest(self.props | {"address", "name"})
                k = len(name.split()) if name else 0
                if name and self.peek(k) == ("sym", ":"):
                    self.i += k + 1
                    rec = rec or {}
                    rec[name] = self.expr()
                elif self.peek()[0] == "word" and self.peek(1) == ("sym", ":"):
                    key = self.peek()[1].lower()
                    self.i += 2
                    rec = rec or {}
                    rec[key] = self.expr()
                else:
                    items.append(self.expr())
                if not self.sym(","):
                    break
            self.need("}")
            return ("rec", rec) if rec is not None else ("list", items)
        if kind != "word":
            self.odd("expression")
        w = v.lower()
        if self.take("current date"):
            return ("now",)
        if self.words("date") and self.peek(1)[0] in ("str",) or self.words("date") and self.peek(1) == ("sym", "("):
            self.i += 1
            return ("date", self.prim())
        if self.take("exists"):
            return ("exists", self.expr())
        if self.take("count of") or self.take("number of") or self.take("count"):
            return ("count", self.chain())
        if w in ("every", "some", "last", "front", "back") or w in ORD:
            self.i += 1
            if w == "front":
                w = "first"
            return self.elem_after(
                "all"
                if w == "every"
                else "some"
                if w == "some"
                else "last"
                if w in ("last", "back")
                else ("idx", ("lit", ORD[w]))
            )
        if w == "it" or w == "its":
            self.i += 1
            return ("it",) if w == "it" else self.prim()
        cls, prop = self.longest(self.classes), self.longest(self.props)
        cons = self.longest([c.lower() for c in CONSTS])
        nc, np = len((cls or "").split()), len((prop or "").split())
        if cons and len(cons.split()) >= max(nc, np):
            self.i += len(cons.split())
            if cons in ("true", "false"):
                return ("lit", cons == "true")
            return ("lit", Const(next(c for c in CONSTS if c.lower() == cons)))
        if w in UNITS and not cls:
            self.i += 1
            return ("lit", UNITS[w])
        if (
            cls
            and nc >= np
            and not (
                np == nc
                and not self.classes[cls][1]
                and self.peek(nc)[0] not in ("str", "num")
                and not self.words(cls + " id")
            )
        ):
            self.i += nc
            name, plural = self.classes[cls]
            if plural:
                if self.peek()[0] == "num" and (self.peek(1)[1] in ("thru", "through", "to")):
                    a = self.add_only()
                    self.i += 1
                    self.take("the")
                    return ("elem", name, ("range", a, self.add_only()))
                return ("elem", name, "all")
            if self.take("id"):
                return ("elem", name, ("id", self.prim()))
            if self.take("named") or self.peek()[0] == "str":
                return ("elem", name, ("name", self.prim()))
            if self.peek()[0] == "num" or self.peek() == ("sym", "("):
                return ("elem", name, ("idx", self.prim()))
            if self.peek() == ("sym", "-"):
                return ("elem", name, ("idx", self.un()))
            return ("cls", name)
        if prop:
            self.i += np
            return ("prop", prop)
        if w.capitalize() in MONTHS or w.capitalize() in DAYS:
            self.i += 1
            return ("lit", Const(w.capitalize()))
        if w in ("true", "false"):
            self.i += 1
            return ("lit", w == "true")
        raise Fail(f"execution error: The variable {v} is not defined. (-2753)")

    def add_only(self):
        kind, v = self.peek()
        if self.sym("-"):
            return ("bin", "-", ("lit", 0), self.prim())
        self.i += 1
        if kind == "num":
            return ("lit", v)
        self.odd("number")

    def elem_after(self, sel):
        cls = self.longest(self.classes)
        if not cls:
            self.odd("class name")
        self.i += len(cls.split())
        return ("elem", self.classes[cls][0], sel)


def parse_date(text, now):
    text = re.sub(r"\b(\d{1,2})(st|nd|rd|th)\b", r"\1", text.replace(" at ", " ").replace(",", " "))
    text = re.sub(r"\b(" + "|".join(DAYS) + r")\b", "", text, flags=re.I)
    text = " ".join(text.split()).upper().replace("A.M.", "AM").replace("P.M.", "PM")
    times = ["", " %H:%M:%S", " %H:%M", " %I:%M:%S %p", " %I:%M %p", " %I %p", " %I:%M%p", " %I%p"]
    for d in ("%d %B %Y", "%B %d %Y", "%d %b %Y", "%b %d %Y", "%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y", "%m/%d/%Y"):
        for t in times:
            try:
                return DT.strptime(text, (d + t).strip())
            except ValueError:
                pass
    for t in times[1:]:
        try:
            v = DT.strptime(text, t.strip())
            return now.replace(hour=v.hour, minute=v.minute, second=0, microsecond=0)
        except ValueError:
            pass
    raise Fail(f"syntax error: Invalid date and time date {text}. (-30720)")


def say_date(d):
    return f"{DAYS[d.weekday()]}, {d.day} {MONTHS[d.month - 1]} {d.year} at {d:%H:%M:%S}"


SELS = {"to": "to recipient"}


class Mac:
    def __init__(self, now=None):
        self.now = now or DT.now().replace(microsecond=0)
        self.apps = {a: Obj("application", {"name": a, "version": "1.0"}) for a in APP_PROPS}
        self.sent = []  # mails: dict(to, subject, content, reply_to)
        self.texts = []  # messages: (whom, text)
        self.played = []
        self.touched = []  # statements that changed something
        self.quit = []
        self.system = dict(
            volume="55",
            mute="off",
            dark="off",
            battery=72,
            free=120,
            clipboard="",
            opened=[],
            locked=False,
            apps=["Safari", "Spotify", "Notes", "Slack"],
        )
        m = self.apps["Mail"]
        for n in ("INBOX", "Sent Messages", "Drafts", "Trash", "Junk", "Archive"):
            m.add("mailbox", Obj("mailbox", {"name": n}))
        for app in ("Spotify", "Music", "TV"):
            self.apps[app].props |= {
                "player state": Const("paused"),
                "sound volume": 60,
                "current track": None,
                "player position": 0.0,
                "shuffling": False,
                "repeating": False,
                "shuffle enabled": False,
            }
        f = self.apps["Finder"]
        self.home = f.add("folder", Obj("folder", {"name": "me", "kind": "Folder"}))
        self.desktop = self.home.add("folder", Obj("folder", {"name": "Desktop", "kind": "Folder"}))
        for n in ("Documents", "Downloads", "Pictures"):
            self.home.add("folder", Obj("folder", {"name": n, "kind": "Folder"}))
        m.add("account", Obj("account", {"name": "iCloud"}))
        for kind in ("iMessage", "SMS"):
            self.apps["Messages"].add(
                "account", Obj("account", {"name": kind, "service type": Const(kind), "enabled": True})
            )
        for a in ("Notes",):
            acc = self.apps[a].add("account", Obj("account", {"name": "iCloud"}))
            acc.add("folder", Obj("folder", {"name": "Notes"}))

    # ---- for building a world
    def box(self, name):
        return next(b for b in self.apps["Mail"].kids["mailbox"] if b["name"] == name)

    def mail(self, sender, subject, content, at, read=False, flagged=False):
        self.box("INBOX").add(
            "message",
            Obj(
                "message",
                {
                    "sender": sender,
                    "subject": subject,
                    "content": content,
                    "date received": at,
                    "date sent": at,
                    "read status": read,
                    "flagged status": flagged,
                    "was replied to": False,
                    "deleted status": False,
                    "junk mail status": False,
                    "message id": f"{next(_ids)}@post.example",
                },
            ),
        )

    def sort_mail(self):
        self.box("INBOX").kids.get("message", []).sort(key=lambda m: m["date received"], reverse=True)

    def calendar(self, name):
        for c in self.apps["Calendar"].kids.get("calendar", []):
            if c["name"] == name:
                return c
        return self.apps["Calendar"].add("calendar", Obj("calendar", {"name": name, "writable": True}))

    def event(self, cal, summary, start, end, location="", allday=False):
        return self.calendar(cal).add(
            "event",
            Obj(
                "event",
                {
                    "summary": summary,
                    "start date": start,
                    "end date": end,
                    "location": location or MISSING,
                    "allday event": allday,
                    "description": MISSING,
                },
            ),
        )

    def events(self):
        return [e for c in self.apps["Calendar"].kids.get("calendar", []) for e in c.kids.get("event", [])]

    def rlist(self, name):
        for c in self.apps["Reminders"].kids.get("list", []):
            if c["name"] == name:
                return c
        return self.apps["Reminders"].add("list", Obj("list", {"name": name}))

    def reminder(self, name, due=None, done=False, lst="Reminders", body=None):
        return self.rlist(lst).add(
            "reminder",
            Obj(
                "reminder",
                {
                    "name": name,
                    "due date": due or MISSING,
                    "completed": done,
                    "body": body or MISSING,
                    "priority": 0,
                    "flagged": False,
                },
            ),
        )

    def reminders(self):
        return [r for c in self.apps["Reminders"].kids.get("list", []) for r in c.kids.get("reminder", [])]

    def note(self, name, body):
        return (
            self.apps["Notes"]
            .kids["account"][0]
            .kids["folder"][0]
            .add(
                "note",
                Obj(
                    "note",
                    {
                        "name": name,
                        "body": f"<div><b>{name}</b></div><div>{body}</div>",
                        "creation date": self.now,
                        "modification date": self.now,
                    },
                ),
                first=True,
            )
        )

    def itself(self, what, value=None):
        """The computer itself, as desktop/main/mac.js does it."""
        s = self.system
        if what == "status":
            return f"volume {s['volume']} of 100{', muted' if s['mute'] == 'on' else ''}; dark mode {s['dark']}; battery {s['battery']}%, discharging; {s['free']} GB free on the disk; open: {', '.join(s['apps'])}"
        if what in ("volume", "mute", "dark"):
            was, s[what] = str(s[what]), value
            return was
        if what == "quit":
            if value not in s["apps"]:
                raise ValueError(f"{value} is not open")
            s["apps"].remove(value)
            return ""
        if what == "open":
            s["opened"].append(value)
            return ""
        if what == "screenshot":
            self.file("Screenshot now.png")
            return "Screenshot now.png on the desktop"
        if what == "lock":
            s["locked"] = True
            return ""
        return s["clipboard"]

    def notes(self):
        return [
            n
            for a in self.apps["Notes"].kids["account"]
            for f in a.kids.get("folder", [])
            for n in f.kids.get("note", [])
        ]

    def person(self, first, last, email=None, phone=None):
        p = self.apps["Contacts"].add(
            "person", Obj("person", {"name": f"{first} {last}", "first name": first, "last name": last})
        )
        for k, v in (("email", email), ("phone", phone)):
            if v:
                p.add(k, Obj(k, {"value": v, "label": "home"}))
        b = self.apps["Messages"]
        b.add(
            "participant",
            Obj(
                "participant",
                {
                    "name": f"{first} {last}",
                    "handle": phone or email,
                    "first name": first,
                    "last name": last,
                    "full name": f"{first} {last}",
                },
            ),
        )
        return p

    def file(self, name, where=None, kind="Document"):
        cls = "folder" if kind == "Folder" else "file"
        return (where or self.desktop).add(
            cls,
            Obj(
                cls,
                {
                    "name": name,
                    "kind": kind,
                    "creation date": self.now,
                    "modification date": self.now,
                    "size": 1000,
                    "name extension": name.rpartition(".")[2],
                },
            ),
        )

    def song(self, app, title, artist, album=""):
        return Obj(
            "track",
            {
                "name": title,
                "artist": artist,
                "album": album or title,
                "id": f"spotify:track:{abs(hash((title, artist))) % 10**9}",
                "duration": 215000 if app == "Spotify" else 215.0,
            },
        )

    def start(self, app, track, state="playing"):
        self.apps[app].props |= {"current track": track, "player state": Const(state)}
        if state == "playing":
            self.played.append((app, track["name"], track["artist"]))

    # ---- running a statement
    def tell(self, app, statement):
        self.app = self.apps[app]
        self.name = app
        node = Parser(app, statement).statement()
        v = self.run(node, statement)
        return "" if v is None else self.show(v)

    def err(self, text, code):
        return Fail(f"execution error: {self.name} got an error: {text} ({code})")

    def run(self, n, text):
        k = n[0]
        if k == "if":
            return self.run(n[2], text) if self.ev(n[1], self.app) is True else None
        if k == "get":
            v = self.ev(n[1], self.app)
            if isinstance(v, tuple):
                raise self.err("Can’t get that.", -1728)
            return v
        self.touched.append((self.name, text))
        return getattr(self, "do_" + k)(*n[1:])

    # -- commands
    def many(self, v):
        flat = []
        for x in v if isinstance(v, list) else [v]:
            flat += self.many(x) if isinstance(x, list) else [x]
        return flat

    def do_do(self, verb):
        p = self.app.props
        if verb in (
            "activate",
            "launch",
            "show",
            "reveal",
            "open",
            "synchronize",
            "check for new mail",
            "select",
            "switch view to",
            "view calendar",
            "mark",
            "reload calendars",
        ):
            self.touched.pop()
            return None
        if verb in ("save", "empty trash"):
            return None
        if verb == "quit":
            self.quit.append(self.name)
            return None
        if self.name not in ("Spotify", "Music", "TV"):
            raise self.err(f"Can’t continue {verb}.", -1708)
        if verb in ("pause", "stop"):
            p["player state"] = Const("paused" if verb == "pause" else "stopped")
        elif verb in ("play", "resume"):
            p["player state"] = Const("playing")
        elif verb == "playpause":
            p["player state"] = Const("paused" if p["player state"] == "playing" else "playing")
        elif verb in ("next track", "previous track", "back track"):
            q = p.get("queue") or [
                self.song(self.name, "Africa", "TOTO"),
                self.song(self.name, "Dreams", "Fleetwood Mac"),
                self.song(self.name, "Hello", "Adele"),
            ]
            p["queue"] = q
            p["at"] = (p.get("at", -1) + (1 if verb == "next track" else -1)) % len(q)
            self.start(self.name, q[p["at"]])
        return None

    def do_play(self, what):
        if self.name == "Spotify":
            v = self.ev(what, self.app)
            if not (isinstance(v, str) and v.startswith("spotify:")):
                raise self.err("Can’t make some data into the expected type.", -1700)
            self.start("Spotify", self.song("Spotify", v, "?"))
            return None
        v = self.ev(what, self.app)
        v = v[0] if isinstance(v, list) and v else v
        if not isinstance(v, Obj):
            raise self.err("Can’t get track.", -1728)
        if v.cls == "track":
            self.start(self.name, v)
        elif v.kids.get("track"):
            self.app.props["queue"] = v.kids["track"]
            self.app.props["at"] = 0
            self.app.props["current playlist"] = v
            self.start(self.name, v.kids["track"][0])
        return None

    def do_set(self, a, b):
        v = self.ev(b, self.app)
        if a[0] == "elem" or a[0] == "whose":
            raise self.err("Can’t set that.", -10006)
        self.assign(a, v, self.app)
        return v

    def assign(self, a, v, it):
        if a[0] == "list":
            for k, x in enumerate(a[1]):
                self.assign(x, v[k] if isinstance(v, list) else v, it)
            return
        if a[0] == "of":
            targets = self.ev(a[2], it)
            if isinstance(targets, list) and not targets:
                return
            for t in self.many(targets):
                self.assign(a[1], v, t)
            return
        if a[0] != "prop" or not isinstance(it, Obj):
            raise self.err("Can’t set that.", -10006)
        name = a[1]
        if it.cls == "message" and name == "mailbox" and isinstance(v, Obj) and v.cls == "mailbox":
            it.gone()
            v.add("message", it)
            return
        if it.cls != "application" and name not in P.get(it.cls, "").split(","):
            raise self.err(f"Can’t make {name} into type specifier.", -1700)
        if name in RO_BY.get(it.cls, RO) and it.cls != "application":
            raise self.err(f"Can’t set {name} of {self.show(it)} to {self.show(v)}.", -10006)
        if it.cls == "application" and name in ("current track", "inbox"):
            raise self.err(f"Can’t set {name}.", -10006)
        if name.endswith("date") and not isinstance(v, DT) and v != MISSING:
            raise self.err(f"Can’t make {self.show(v)} into type date.", -1700)
        if name in ("completed", "read status", "flagged status", "allday event", "flagged") and not isinstance(
            v, bool
        ):
            raise self.err(f"Can’t make {self.show(v)} into type boolean.", -1700)
        if name == "player state":
            raise self.err("Can’t set player state.", -10006)
        if it.cls == "outgoing message" and name == "content" or name in ("name", "summary", "body", "subject"):
            v = self.text(v)
        it.props[name] = v
        if it.cls == "note" and name == "body":
            first = re.split(r"<br|</div>|</h1>|\n", re.sub(r"^(?:<(?!br)[^>]*>)+", "", v))[0]
            it.props["name"] = html.unescape(re.sub(r"<[^>]+>", "", first)).strip() or it["name"]

    def do_make(self, cls, at, props):
        where = self.ev(at, self.app) if at is not None else None
        p = self.ev(props, self.app) if props is not None else {}
        if not isinstance(p, dict):
            raise self.err("Can’t make that into type record.", -1700)
        if where is not None and not isinstance(where, Obj):
            if isinstance(where, tuple):  # an empty or full collection: at end of events of calendar 1
                where = where[1]
            elif isinstance(where, list):
                node = at
                where = self.ev(node[2], self.app) if node[0] == "of" else None
                if isinstance(where, list):
                    raise self.err(f"Can’t make class {cls}.", -2710)
        known = set(P.get(cls, "").split(","))
        for k in p:
            if k not in known:
                raise self.err(f"Can’t make class {cls} with property {k}.", -10006)
        p = {
            k: (
                self.text(v)
                if k in ("name", "summary", "subject", "content", "body", "location", "description") and v != MISSING
                else v
            )
            for k, v in p.items()
        }
        for k, v in p.items():
            if k.endswith("date") and k != "birth date" and not isinstance(v, DT) and v != MISSING:
                raise self.err(f"Can’t make {self.show(v)} into type date.", -1700)
        n = self.name
        if n == "Mail" and cls == "outgoing message":
            o = Obj(cls, {"subject": "", "content": "", "visible": False} | p)
            return self.app.add(cls, o, first=True)
        if n == "Mail" and cls.endswith("recipient") and isinstance(where, Obj) and where.cls == "outgoing message":
            if not p.get("address"):
                raise self.err("Can’t make to recipient.", -10000)
            return where.add("to recipient" if cls == "recipient" else cls, Obj(cls, p))
        if n == "Calendar" and cls == "event":
            if where is None or where.cls != "calendar":
                raise self.err("Can’t make class event.", -2710)
            if "start date" not in p:
                raise self.err("Can’t make class event without a start date.", -10000)
            p.setdefault("end date", p["start date"] + dt.timedelta(hours=1))
            if p["end date"] < p["start date"]:
                raise self.err("The start date must be before the end date.", -10000)
            return where.add(
                cls,
                Obj(
                    cls,
                    {"summary": "New Event", "location": MISSING, "allday event": False, "description": MISSING} | p,
                ),
            )
        if n == "Calendar" and cls == "calendar":
            return self.app.add(cls, Obj(cls, {"writable": True} | p))
        if n == "Reminders" and cls == "reminder":
            lst = where if isinstance(where, Obj) and where.cls == "list" else self.rlist("Reminders")
            if p.get("remind me date") and not p.get("due date"):
                p["due date"] = p["remind me date"]
            if "name" not in p:
                raise self.err("Can’t make class reminder.", -2710)
            return lst.add(
                cls,
                Obj(
                    cls, {"due date": MISSING, "completed": False, "body": MISSING, "priority": 0, "flagged": False} | p
                ),
            )
        if n == "Reminders" and cls == "list":
            return self.app.add(cls, Obj(cls, p))
        if n == "Notes" and cls == "note":
            body = p.get("body", "")
            name = (
                p.get("name") or re.sub(r"<[^>]+>", "", re.split(r"<br|</div>|</h1>|\n", body)[0]).strip() or "New Note"
            )
            if p.get("name"):
                body = f"<div>{name}</div>" + body
            f = (
                where
                if isinstance(where, Obj) and where.cls == "folder"
                else self.apps["Notes"].kids["account"][0].kids["folder"][0]
            )
            return f.add(
                cls,
                Obj(cls, {"name": name, "body": body, "creation date": self.now, "modification date": self.now}),
                first=True,
            )
        if n == "Notes" and cls == "folder":
            return self.apps["Notes"].kids["account"][0].add(cls, Obj(cls, p))
        if n == "Finder" and cls in ("folder", "file"):
            to = where if isinstance(where, Obj) and where.cls == "folder" else self.desktop
            name = p.get("name", "untitled folder")
            if any(x["name"].lower() == name.lower() for k in ("folder", "file") for x in to.kids.get(k, [])):
                raise self.err("The operation can’t be completed because there is already an item with that name.", -48)
            return to.add(
                cls,
                Obj(
                    cls,
                    {
                        "name": name,
                        "kind": "Folder" if cls == "folder" else "Document",
                        "creation date": self.now,
                        "modification date": self.now,
                        "size": 0,
                    }
                    | p,
                ),
            )
        if n == "Music" and cls in ("playlist", "user playlist"):
            return self.app.add("playlist", Obj("playlist", p))
        if n == "Contacts" and cls == "person":
            return self.app.add(
                cls, Obj(cls, {"name": " ".join(x for x in (p.get("first name"), p.get("last name")) if x)} | p)
            )
        if n == "Contacts" and cls in ("email", "phone") and isinstance(where, Obj) and where.cls == "person":
            return where.add(cls, Obj(cls, p))
        if n == "TextEdit" and cls == "document":
            return self.app.add(cls, Obj(cls, {"name": "Untitled", "text": ""} | p))
        raise self.err(f"Can’t make class {cls}.", -2710)

    def do_send(self, what, to):
        v = self.ev(what, self.app)
        if self.name == "Messages":
            if to is None:
                raise self.err("Can’t send without a recipient.", -1708)
            t = self.ev(to, self.app)
            for x in self.many(t):
                if not isinstance(x, Obj):
                    raise self.err(f"Can’t get {self.show(x)}.", -1728)
                self.texts.append((x["name"] or x["handle"], self.text(v)))
            return None
        if self.name != "Mail":
            raise self.err("Can’t continue send.", -1708)
        for o in self.many(v):
            if not isinstance(o, Obj) or o.cls != "outgoing message":
                raise self.err("Can’t continue send.", -1708)
            rec = o.kids.get("to recipient", [])
            if not rec:
                raise self.err("Message has no recipients.", -10000)
            self.sent.append(
                {
                    "to": [r["address"] for r in rec],
                    "cc": [r["address"] for r in o.kids.get("cc recipient", [])],
                    "subject": o["subject"],
                    "content": o["content"],
                    "reply_to": o["re"],
                }
            )
            if o["re"]:
                o["re"].props["was replied to"] = True
            o.gone()
            kept = {"subject": o["subject"], "content": o["content"], "sender": "me@home.example", "read status": True}
            kept |= {"date sent": self.now, "date received": self.now}
            self.box("Sent Messages").add("message", Obj("message", kept, {"to recipient": rec}), first=True)
        return True

    def do_reply(self, what, opts):
        if self.name != "Mail":
            raise self.err("Can’t continue reply.", -1708)
        out = None
        for m in self.many(self.ev(what, self.app)):
            if not isinstance(m, Obj) or m.cls != "message":
                raise self.err("Can’t continue reply.", -1708)
            s = m["subject"]
            out = self.app.add(
                "outgoing message",
                Obj(
                    "outgoing message",
                    {
                        "subject": s if s.lower().startswith("re:") else "Re: " + s,
                        "content": "",
                        "visible": bool(opts.get("window")),
                        "re": m,
                    },
                ),
                first=True,
            )
            out.add(
                "to recipient",
                Obj("to recipient", {"address": re.search(r"<([^>]+)>|$", m["sender"])[1] or m["sender"]}),
            )
        return out

    def do_forward(self, what):
        m = self.many(self.ev(what, self.app))[0]
        return self.app.add(
            "outgoing message",
            Obj("outgoing message", {"subject": "Fwd: " + m["subject"], "content": m["content"], "visible": False}),
            first=True,
        )

    def do_delete(self, what):
        v = self.ev(what, self.app)
        for o in self.many(v):
            if not isinstance(o, Obj):
                raise self.err("Can’t get that.", -1728)
            o.gone()
            if o.cls == "message":
                self.box("Trash").add("message", o)
        return None

    def do_move(self, what, to):
        t = self.ev(to, self.app)
        if self.name == "Finder" and isinstance(t, tuple) and t[0] == "trash":
            return self.do_delete(what)
        if isinstance(t, tuple):
            t = t[1]
        if not isinstance(t, Obj):
            raise self.err("Can’t get that.", -1728)
        for o in self.many(self.ev(what, self.app)):
            if not isinstance(o, Obj):
                raise self.err("Can’t get that.", -1728)
            o.gone()
            t.add(o.cls, o)
        return None

    def do_duplicate(self, what, to):
        t = self.ev(to, self.app) if to else None
        for o in self.many(self.ev(what, self.app)):
            c = Obj(o.cls, {k: v for k, v in o.props.items() if k != "id"})
            if t is None and o.cls in ("file", "folder"):
                c.props["name"] = re.sub(r"(\.\w+)?$", r" copy\1", o["name"], count=1)
            (t if isinstance(t, Obj) else o.parent).add(o.cls, c)
        return None

    # -- values
    def text(self, v):
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, DT):
            return say_date(v)
        if isinstance(v, list):
            return "".join(map(self.text, v))
        if isinstance(v, (Obj, dict)):
            raise self.err(f"Can’t make {self.show(v)} into type text.", -1700)
        return str(v)

    def show(self, v):
        if isinstance(v, Const):
            return str(v)
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, str):
            return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
        if isinstance(v, DT):
            return f'date "{say_date(v)}"'
        if isinstance(v, list):
            return "{" + ", ".join(map(self.show, v)) + "}"
        if isinstance(v, dict):
            return "{" + ", ".join(f"{k}:{self.show(x)}" for k, x in v.items()) + "}"
        if isinstance(v, Obj):
            if v.cls == "application":
                return f'application "{v["name"]}"'
            if v.cls in ("message", "note", "event", "reminder", "outgoing message", "track", "person"):
                i = v["id"]
                me = f"{v.cls} id {self.show(i)}"
            else:
                me = f"{v.cls} {self.show(v['name'] or v['id'])}"
            return me + (f" of {self.show(v.parent)}" if v.parent is not None and v.parent.cls != "application" else "")
        if isinstance(v, tuple):
            return "{}"
        return str(v)

    def prop(self, name, o):
        if isinstance(o, list):
            return [self.prop(name, x) for x in o]
        if isinstance(o, DT):
            return self.dateprop(name, o)
        if isinstance(o, str) and name == "length":
            return len(o)
        if isinstance(o, dict):
            if name in o:
                return o[name]
        if not isinstance(o, Obj):
            raise self.err(f"Can’t get {name} of {self.show(o)}.", -1728)
        if name == "class":
            return Const(o.cls)
        if name == "properties":
            return {k: v for k, v in o.props.items() if k in P.get(o.cls, "")}
        if o.cls == "application":
            special = self.appprop(name)
            if special is not None:
                return special
            if name not in APP_PROPS[self.name].split(","):
                raise self.err(f"Can’t get {name}.", -1728)
        elif name not in P.get(o.cls, "name,id").split(","):
            raise self.err(f"Can’t get {name} of {self.show(o)}.", -1728)
        if o.cls == "mailbox" and name == "unread count":
            return sum(not m["read status"] for m in o.kids.get("message", []))
        if o.cls == "note" and name == "plaintext":
            text = re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>|</div>|</li>|</h1>|</p>", "\n", o["body"]))
            return html.unescape(text).strip()
        if name in ("container", "mailbox"):
            return o.parent
        if name == "uid":
            return str(o["id"])
        if o.cls == "event" and name == "title":
            raise self.err(f"Can’t get title of {self.show(o)}.", -1728)
        v = o.props.get(name)
        return MISSING if v is None else v

    def appprop(self, name):
        if self.name == "Mail":
            boxes = {
                "inbox": "INBOX",
                "sent mailbox": "Sent Messages",
                "drafts mailbox": "Drafts",
                "trash mailbox": "Trash",
                "junk mailbox": "Junk",
            }
            if name in boxes:
                return self.box(boxes[name])
            if name == "unread count":
                raise self.err("Can’t get unread count.", -1728)
        if self.name == "Finder":
            if name == "desktop":
                return self.desktop
            if name == "home":
                return self.home
            if name == "trash":
                return ("trash", None)
            if name == "selection":
                return []
        if self.name == "Notes" and name in ("default account", "default folder"):
            a = self.app.kids["account"][0]
            return a if name == "default account" else a.kids["folder"][0]
        if self.name == "Reminders" and name == "default list":
            return self.rlist("Reminders")
        if name == "active tab" or name == "current tab":
            w = self.app.kids.get("window", [None])[0]
            return w.kids["tab"][w.props.get("at", 0)] if w else None
        if name == "current track" and self.app.props.get(name) is None and self.name in ("Spotify", "Music", "TV"):
            raise self.err("Can’t get current track.", -1728)
        return None

    def dateprop(self, name, d):
        if name == "time":
            return d.hour * 3600 + d.minute * 60 + d.second
        got = {
            "day": d.day,
            "year": d.year,
            "month": Const(MONTHS[d.month - 1]),
            "weekday": Const(DAYS[d.weekday()]),
            "hours": d.hour,
            "minutes": d.minute,
            "seconds": d.second,
            "short date string": f"{d:%d/%m/%Y}",
            "date string": say_date(d).split(" at ")[0],
            "time string": f"{d:%H:%M:%S}",
        }
        if name not in got:
            raise self.err(f"Can’t get {name} of date.", -1728)
        return got[name]

    def pool(self, cls, o):
        """Every element of that class straight inside o (or anywhere, at the top)."""
        if isinstance(o, list):
            return o if cls == "item" else None
        if not isinstance(o, Obj):
            raise self.err(f"Can’t get every {cls} of {self.show(o)}.", -1728)
        if cls == "item" and o.cls in ("folder", "application"):
            base = o if o.cls == "folder" else self.desktop
            return base.kids.get("folder", []) + base.kids.get("file", [])
        if cls == "recipient":
            return [r for k in ("to recipient", "cc recipient", "bcc recipient") for r in o.kids.get(k, [])]
        if cls == "user playlist":
            cls = "playlist"
        if cls == "service":
            cls = "account"
        if cls == "buddy":
            cls = "participant"
        if cls == "participant" and o.cls == "account":
            o = self.app
        if o.cls == "window" and cls == "tab":
            return o.kids.get("tab", [])
        if o.cls == "application":
            deep = {"Reminders": {"reminder"}, "Notes": {"note", "folder"}, "Finder": set(), "Music": {"track"}}.get(
                self.name, set()
            )
            if self.name == "Mail" and cls == "message" or self.name == "Calendar" and cls == "event":
                raise self.err(f"Can’t get every {cls}.", -1728)
            if self.name == "Finder" and cls in ("folder", "file"):
                return self.desktop.kids.get(cls, [])
            if cls in deep:
                out, todo = [], [o]
                while todo:
                    x = todo.pop(0)
                    out += x.kids.get(cls, [])
                    todo += [k for ks in x.kids.values() for k in ks]
                return out
            if cls == "document" and self.name == "Safari":
                return [t for w in o.kids.get("window", []) for t in w.kids["tab"][w.props.get("at", 0) :][:1]]
            if cls == "track" and self.name == "Spotify":
                raise self.err("Can’t get every track.", -1728)
        if o.cls == "account" and cls == "note":
            return [n for f in o.kids.get("folder", []) for n in f.kids.get("note", [])]
        if o.cls == "account" and cls == "mailbox":
            return self.apps["Mail"].kids["mailbox"]
        if o.cls not in (
            "application",
            "folder",
            "mailbox",
            "calendar",
            "list",
            "account",
            "person",
            "playlist",
            "window",
            "outgoing message",
            "message",
            "chat",
            "service",
            "group",
            "event",
        ):
            raise self.err(f"Can’t get every {cls} of {self.show(o)}.", -1728)
        return o.kids.get(cls, [])

    def pick(self, cls, sel, items, it):
        if sel == "all":
            return list(items)
        what = f"{cls} "
        if sel in ("last", "some"):
            if not items:
                raise self.err(f"Can’t get {sel} {cls}. Invalid index.", -1719)
            return items[-1] if sel == "last" else random.choice(items)
        how, a = sel[0], self.ev(sel[1], it)
        if how == "idx":
            if isinstance(a, str) and not isinstance(a, Const):
                how = "name"
            elif not isinstance(a, int) or a == 0 or abs(a) > len(items):
                raise self.err(f"Can’t get {what}{self.show(a)}. Invalid index.", -1719)
            else:
                return items[a - 1 if a > 0 else a]
        if how == "range":
            b = self.ev(sel[2], it)
            n = len(items)
            a2, b2 = (a if a > 0 else n + 1 + a), (b if b > 0 else n + 1 + b)
            if a2 < 1 or b2 > n or a2 > n:
                raise self.err(f"Can’t get {cls}s {a} thru {b}. Invalid index.", -1719)
            return items[a2 - 1 : b2]
        if how == "id":
            hit = [x for x in items if str(x["id"]) == str(a)]
        else:
            same = lambda v: str(v or "").lower() == str(a).lower()  # noqa: E731
            hit = [
                x
                for x in items
                if isinstance(x, Obj)
                and (
                    same(x["name"] or x["summary"] or x["subject"])
                    or x.cls == "participant"
                    and re.sub(r"\s", "", str(x["handle"])) == re.sub(r"\s", "", str(a))
                )
            ]
            if not hit and cls == "participant" and re.fullmatch(r"\+?[\d\s()-]{6,}|\S+@\S+", str(a)):
                hit = [
                    Obj("participant", {"name": str(a), "handle": str(a)}, parent=self.app)
                ]  # any number can be written to
        if not hit:
            raise self.err(f"Can’t get {what}{'id ' if how == 'id' else ''}{self.show(a)}.", -1728)
        return hit[0]

    def ev(self, n, it):
        k = n[0]
        if k == "lit":
            return n[1]
        if k == "now":
            return self.now
        if k == "it":
            return it
        if k == "runs":
            return self.name not in ("Spotify", "Music") or self.app["current track"] is not None
        if k == "cls":
            return self.prop("address", it) if n[1] == "address" and isinstance(it, (Obj, list)) else Const(n[1])
        if k == "prop":
            if (
                isinstance(it, Obj)
                and it.cls != "application"
                and n[1] not in P.get(it.cls, "name,id").split(",")
                and n[1] not in ("class", "properties")
                and n[1] in APP_PROPS[self.name].split(",")
            ):
                it = self.app
            return self.prop(n[1], it)
        if k == "list":
            return [self.ev(x, it) for x in n[1]]
        if k == "rec":
            return {a: self.ev(x, it) for a, x in n[1].items()}
        if k == "date":
            v = self.ev(n[1], it)
            return v if isinstance(v, DT) else parse_date(v, self.now)
        if k == "of":
            base = self.ev(n[2], it)
            if n[1][0] == "list" and isinstance(base, list):
                return [self.over(x, base) for x in n[1][1]]
            return self.over(n[1], base)
        if k == "elem":
            if isinstance(it, list) and n[1] != "item":
                return self.over(n, it)
            if (
                isinstance(it, Obj)
                and it.cls in ("message", "reminder", "event", "note")
                and self.app is not it
                and n[1]
                not in ("to recipient", "attendee", "attachment", "mail attachment", "recipient", "cc recipient")
            ):
                it = self.app
            return self.pick(n[1], n[2], self.pool(n[1], it), it)
        if k == "whose":
            return self.whose(n[1], n[2], it)
        if k == "exists":
            try:
                v = self.ev(n[1], it)
                return not (isinstance(v, list) and not v)
            except Fail as e:
                if "syntax error" in str(e):
                    raise
                return False
        if k == "count":
            v = self.ev(n[1], it)
            if isinstance(v, Obj):
                kids = v.kids.get(
                    {"mailbox": "message", "list": "reminder", "calendar": "event", "playlist": "track"}.get(
                        v.cls, "item"
                    ),
                    [],
                )
                return len(kids)
            return [len(x) for x in v] if isinstance(v, list) and v and all(isinstance(x, list) for x in v) else len(v)
        if k == "not":
            return not self.ev(n[1], it)
        if k == "as":
            v = self.ev(n[1], it)
            if n[2] in ("text", "string"):
                return self.text(v)
            if n[2] in ("integer", "number", "real"):
                try:
                    return int(float(self.text(v)))
                except ValueError:
                    raise self.err(f"Can’t make {self.show(v)} into type number.", -1700) from None
            if n[2] == "list":
                return v if isinstance(v, list) else [v]
            return v
        if k == "bin":
            return self.bin(n[1], n[2], n[3], it)
        raise Fail(f"execution error: {k} (-1)")

    def over(self, node, base):
        if isinstance(base, list) and not (node[0] == "elem" and node[1] == "item") and node[0] != "count":
            if node[0] == "prop" and node[1] == "length":
                return len(base)
            return [self.over(node, x) for x in base]
        if node[0] == "elem" and node[2] == "all" and isinstance(base, Obj):
            got = self.ev(node, base)
            return got
        return self.ev(node, base)

    def whose(self, spec, cond, it):
        if spec[0] == "of" and spec[1][0] != "elem":
            # name of every X whose ...: the filter is on X
            found = self.whose(spec[2], cond, it)
            return [self.over(x, found) for x in spec[1][1]] if spec[1][0] == "list" else self.over(spec[1], found)
        inner = spec
        if inner[0] == "elem":
            elem, base = inner, it
        elif inner[0] == "of" and inner[1][0] == "elem":
            elem, base = inner[1], self.ev(inner[2], it)
        elif inner[0] == "prop":
            v = self.ev(inner, it)
            elem, base = ("elem", "item", "all"), v
        else:
            raise self.err("Can’t use whose there.", -1728)

        def keep(o):
            v = self.ev(cond, o)
            return v is True

        def one(b):
            if isinstance(b, list) and elem[1] != "item":
                return [one(x) for x in b]
            hits = [o for o in self.pool(elem[1], b) if keep(o)]
            if elem[2] == "all":
                return hits
            try:
                return self.pick(elem[1], elem[2], hits, b)
            except Fail:
                if isinstance(base, list):
                    return MISSING
                raise

        out = one(base)
        if isinstance(base, list) and elem[2] != "all":
            real = [x for x in out if x != MISSING]
            if not real:
                raise self.err(f"Can’t get {elem[1]} 1. Invalid index.", -1719)
            return real if len(real) > 1 else real[0]
        return out

    def bin(self, op, a, b, it):
        if op in ("and", "or"):
            x = self.ev(a, it)
            if op == "and":
                return x is True and self.ev(b, it) is True
            return x is True or self.ev(b, it) is True
        x, y = self.ev(a, it), self.ev(b, it)
        if op == "&":
            if isinstance(x, list) or isinstance(y, list):
                return (x if isinstance(x, list) else [x]) + (y if isinstance(y, list) else [y])
            return self.text(x) + self.text(y)
        if op in "+-*/" or op in ("div", "mod"):
            if isinstance(x, DT):
                if isinstance(y, DT) and op == "-":
                    return int((x - y).total_seconds())
                if isinstance(y, (int, float)) and op in "+-":
                    return x + dt.timedelta(seconds=y if op == "+" else -y)
            if isinstance(x, (int, float)) and isinstance(y, (int, float)):
                try:
                    return (
                        {"+": x + y, "-": x - y, "*": x * y}[op]
                        if op in "+-*"
                        else x / y
                        if op == "/"
                        else int(x // y)
                        if op == "div"
                        else x % y
                    )
                except ZeroDivisionError:
                    raise self.err("Can’t divide by zero.", -2701) from None
            raise self.err(
                f"Can’t make {self.show(y if isinstance(x, (int, float, DT)) else x)} into type number.", -1700
            )
        fold = lambda v: v.lower() if isinstance(v, str) else v  # noqa: E731
        if isinstance(x, DT) and isinstance(y, str) and y != MISSING:
            raise self.err(f"Can’t make {self.show(y)} into type date.", -1700)
        if op in ("=", "≠"):
            same = fold(x) == fold(y) and isinstance(x, bool) == isinstance(y, bool)
            return same if op == "=" else not same
        if op in ("<", ">", "≤", "≥"):
            if x == MISSING or y == MISSING:
                return False
            try:
                return {
                    "<": fold(x) < fold(y),
                    ">": fold(x) > fold(y),
                    "≤": fold(x) <= fold(y),
                    "≥": fold(x) >= fold(y),
                }[op]
            except TypeError:
                raise self.err(f"Can’t make {self.show(y)} into the expected type.", -1700) from None
        if op in ("in", "notin"):
            x, y = y, x
            op = "contains" if op == "in" else "notcontains"
        if isinstance(x, list):
            hit = fold(y) in [fold(v) for v in x]
        else:
            if x == MISSING:
                return op == "notcontains"
            s, t = self.text(x).lower(), self.text(y).lower()
            hit = {"starts": s.startswith(t), "ends": s.endswith(t)}.get(op, t in s)
        return not hit if op == "notcontains" else hit
