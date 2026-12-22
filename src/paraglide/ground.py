"""Named-element commands, matched against the accessibility table with no model call.

    click|press|tap|hit|push [the] <name> [button|link|tab|...]   -> press #N
    type|enter <text> in|into [the] <name> [field|box|bar]        -> type #N "<text>"
    <one of these>, then <another>                                -> both, in order

All or nothing: every clause must name exactly one enabled element by its whole
name, on a table that is complete. Anything else returns None and goes to the
model. The lines take the same path as a model's: safety gate, mode, client re-check.

<text> is typed as said only when it cannot be a description or an instruction:
one quoted string, or one word written like a name or a number ("Jev", "42").
"type me a poem", "type in hello" and "type username" are the model's.

An element number means something only on the table it was read from: the
caller parses and sends a line on the same table `line` matched.
"""

from __future__ import annotations

import re
import unicodedata

from .act.keys import parse_combo
from .commands import MAX_TYPE_CHARS, quote
from .elements import ElementTable
from .instant import _PLEASE_SUFFIX, _POLITE

MAX_CLAUSES = 3
FIELDS = frozenset({"AXTextField", "AXTextArea", "AXSearchField", "AXComboBox", "field", "combobox"})
CAPTIONS = frozenset({"AXStaticText", "text"})
PRESSABLE = {
    "button": frozenset({"AXButton", "AXMenuButton", "AXPopUpButton"}),
    "link": frozenset({"AXLink"}),
    "tab": frozenset({"AXTab", "AXRadioButton"}),
    "checkbox": frozenset({"AXCheckBox"}),
    "menu": frozenset({"AXMenuButton", "AXPopUpButton", "AXMenuItem"}),
}
ANY_PRESSABLE = frozenset().union(*PRESSABLE.values())

_PRESS = re.compile(r"^(click|press|tap|hit|push) (.+)$", re.I)
_TYPE = re.compile(r"^(?:type|enter) (.+) (?:into|in) (.+)$", re.I)
_KIND = re.compile(rf"^(.+) ({'|'.join(PRESSABLE)})$", re.I)
_FIELD = re.compile(r"^(.+) (field|box|bar|text(?= field$| box$|$))$", re.I)
_QUOTED = re.compile(r"""^(?:"([^"]+)"|“([^“”]+)”|'([^']+)')$""")
_QUOTE = re.compile("[\"“”']")
# A word speech-to-text or the user wrote as a name or a number.
_NAME = re.compile(r"^(?:[A-Z][\w-]+|(?=\S*\d)[\w.,:/@+-]+)$")
_NOT_TEXT = frozenset(
    "this that it these those them him her me mine nothing something anything everything here there"
    " now today tomorrow yesterday".split()
)
_THEN = re.compile(r"(?:,| and|, and)? then (?=(?:click|press|tap|hit|push|type|enter) )", re.I)


def _key(name: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split()).strip(" .!:…")


def _named(table: ElementTable, name: str) -> list[int]:
    """Every element with this whole name, whatever its role or state."""
    want = _key(name)
    keys = ("title", "label", "placeholder")
    return [n for n, el in table.elements.items() if want and want in {_key(el[k]) for k in keys if el.get(k)}]


def _readings(said: str, kinds: re.Pattern, on: bool = False) -> dict[str, str]:
    """Each name `said` may mean -> the kind word taken off it. "the link text
    field" is The Link Text Field, Link Text, Link, ..."""
    out = {}
    names = [said]
    for prefix in ("on ", "the ") if on else ("the ",):
        if names[-1].lower().startswith(prefix):
            names.append(names[-1][len(prefix) :])
    for name in names:
        out[name] = ""
        while m := kinds.match(name):
            name = m[1]
            out[name] = out[name] if name in out else m[2].lower()
    return out


def _pick(table: ElementTable, readings: dict[str, str]) -> tuple[str, str] | None:
    """The only reading that names something here. With two ("On Hold" and
    "Hold"), which one was meant is a guess."""
    found = [r for r in readings.items() if _named(table, r[0])]
    return found[0] if len({_key(name) for name, _ in found}) == 1 else None


def _find(table: ElementTable, name: str, roles: frozenset[str], kind: str = "") -> int | None:
    """The one element with this name, or None. A second element with the name
    is a tie whatever its role or state, so a guess is never made. A kind word
    ("the Search button") settles it between roles; for a field, plain text
    with its name is its caption."""
    named = _named(table, name)
    hits = [n for n in named if table.elements[n]["role"] in roles]
    if len(hits) != 1 or table.elements[hits[0]].get("enabled") is False:
        return None
    ties = [n for n in named if not kind and not (roles is FIELDS and table.elements[n]["role"] in CAPTIONS)]
    return None if len(ties) > 1 else hits[0]


# What an app adds to a name: "Inbox (3)", "Save ⌘S".
_TAIL = re.compile(r"\s*(?:\(\d+\)|[⌃⌥⇧⌘]+\S{1,3})$")


def same_name(a: str, b: str) -> bool:
    return _key(a) == _key(b)


def find(table: ElementTable, name: str, field: bool = False) -> list[int]:
    """The elements a planner may mean by `name`: with exactly that name
    ("Save" is not "Don't Save", nor "Delete" "Delete All"). A field may also
    just have it in its name ("Search" for "Search mail"). One that is on top
    (an open menu, a dialog) beats what is behind it. More than one id is a
    tie: nothing is guessed."""
    want = _key(name)
    if not want:
        return []
    within = re.compile(rf"(?<!\w){re.escape(want)}(?!\w)")
    hits: list[int] = []
    close: list[int] = []
    for n, el in table.elements.items():
        if el["role"] not in FIELDS if field else el["role"] in CAPTIONS:
            continue
        names = {_key(el[k]) for k in ("title", "label", "placeholder", "help") if el.get(k)}
        if want in names or want in {_key(_TAIL.sub("", x)) for x in names}:
            hits.append(n)
        elif field and any(map(within.search, names)):
            close.append(n)
    hits = hits or close
    hits = [n for n in hits if table.elements[n].get("enabled") is not False]
    if len(hits) > 1 and (top := [n for n in hits if table.elements[n].get("layer")]):
        hits = top
    if len(hits) > 1:
        # A link and the picture or button in it are one target.
        boxes = [tuple(table.elements[n][k] for k in "xywh") for n in hits]
        x, y, w, h = max(boxes, key=lambda b: b[2] * b[3])
        if all(x <= a and y <= b and a + c <= x + w and b + d <= y + h for a, b, c, d in boxes):
            hits = hits[:1]
    return hits


def _literal(said: str) -> str:
    """The text to type when `said` spells it out, or ""."""
    if m := _QUOTED.match(said):
        return next(filter(None, m.groups()))
    word = said.rstrip(",.:")
    if not _NAME.match(word) or word.lower() in _NOT_TEXT or (word.isalpha() and parse_combo(word)):
        return ""
    return word


def line(text: str, table: ElementTable | None) -> str | None:
    """The command line one clause spells out on `table`, or None."""
    if table is None or table.truncated:
        return None
    if m := _TYPE.match(text):
        body, target = _literal(m[1].strip()), _pick(table, _readings(m[2], _FIELD))
        if not target or not body.isprintable() or not 0 < len(body) <= MAX_TYPE_CHARS:
            return None
        n = _find(table, target[0], FIELDS, target[1])
        return None if n is None else f"type #{n} {quote(body)}"
    if m := _PRESS.match(text):
        target = _pick(table, _readings(m[2], _KIND, on=True))
        if not target:
            return None
        name, kind = target
        if not kind and m[1].lower() != "click" and parse_combo(name):
            return None  # "hit delete" is the key, whatever button has its name
        n = _find(table, name, PRESSABLE.get(kind, ANY_PRESSABLE), kind)
        return None if n is None else f"press #{n}"
    return None


def clauses(text: str) -> list[str]:
    """`text` as one to MAX_CLAUSES clauses, or [] when it is not such a request."""
    if not isinstance(text, str) or "\n" in text.strip():
        return []
    if "  " in text.strip() and _QUOTE.search(text):
        return []  # the spaces may be part of the quoted text
    request = " ".join(_PLEASE_SUFFIX.sub("", _POLITE.sub("", text.strip())).split()).rstrip(" .!,")
    parts = [c.strip() for c in _THEN.split(request)]
    return parts if len(parts) <= MAX_CLAUSES else []


def lines(text: str, table: ElementTable | None) -> list[str] | None:
    """The command lines `text` spells out on `table`, or None (send it to the model)."""
    out = [line(c, table) for c in clauses(text)]
    return out if out and None not in out else None
