"""Named-element commands, matched against the accessibility table with no model call.

    click|press|tap|hit|push [the] <name> [button|link|tab|...]   -> press #N
    type|enter <text> in|into [the] <name> [field|box|bar]  -> type #N "<text>"
    <one of these>, then <another>                                -> both, in order

All or nothing: every clause must name exactly one enabled element by its whole
name, on a table that is complete. Anything else returns None and goes to the
model. The lines take the same path as a model's: safety gate, mode, client re-check.
"""

from __future__ import annotations

import re
import unicodedata

from .commands import MAX_TYPE_CHARS, quote
from .elements import ElementTable
from .instant import _ARTICLE, _PLEASE_SUFFIX, _POLITE, _quoted

MAX_CLAUSES = 3
FIELDS = frozenset({"AXTextField", "AXTextArea", "AXSearchField", "AXComboBox"})
PRESSABLE = {
    "button": frozenset({"AXButton", "AXMenuButton", "AXPopUpButton"}),
    "link": frozenset({"AXLink"}),
    "tab": frozenset({"AXTab", "AXRadioButton"}),
    "checkbox": frozenset({"AXCheckBox"}),
    "menu": frozenset({"AXMenuButton", "AXPopUpButton", "AXMenuItem"}),
}
ANY_PRESSABLE = frozenset().union(*PRESSABLE.values())

_PRESS = re.compile(r"^(?:click(?: on)?|press|tap(?: on)?|hit|push) (?:the )?(.+)$", re.I)
_TYPE = re.compile(r"^(?:type|enter) (.+) (?:into|in) (?:the )?(.+)$", re.I)
_KIND = re.compile(rf"^(.+) ({'|'.join(PRESSABLE)})$", re.I)
_FIELD = re.compile(r"^(.+?) (?:text )?(?:field|box|bar)$", re.I)
# Words that describe a text instead of spelling it ("today's date", "his email").
_DESCRIBED = re.compile(
    r"[\"“”]|['’]s\b|\b(?:some\w*|any\w*|today|tomorrow|yesterday|now|current|random|same|next|last|first"
    r"|his|her|their|your|our|its|it|that|this|these|those|name|email|password|address|number|date|time)\b",
    re.I,
)
_THEN = re.compile(r"(?:,| and|, and)? then (?=(?:click|press|tap|hit|push|type|enter) )", re.I)


def _key(name: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split()).strip(" .!:…")


def _find(table: ElementTable, name: str, roles: frozenset[str]) -> int | None:
    """The one element with this whole name, or None. A second element with the
    name counts whatever its role or state, so a guess is never made."""
    want = _key(name)
    if not want:
        return None
    named = [
        n
        for n, el in table.elements.items()
        if el["role"] in ANY_PRESSABLE | FIELDS
        and want in {_key(el[k]) for k in ("title", "label", "placeholder") if el.get(k)}
    ]
    hits = [n for n in named if table.elements[n]["role"] in roles]
    if len(hits) != 1 or table.elements[hits[0]].get("enabled") is False:
        return None
    # Without a kind word ("click Search"), a field of the same name is a tie.
    return hits[0] if roles is not ANY_PRESSABLE or len(named) == 1 else None


def _clause(text: str, table: ElementTable) -> str | None:
    if m := _TYPE.match(text):
        body, target = m[1].strip(), m[2]
        plain = _quoted(body)
        if plain is None and (_ARTICLE.match(body) or _DESCRIBED.search(body) or len(body.split()) > 6):
            return None  # "type a reply in the box" describes the text; quotes make it literal
        body = plain if plain is not None else body
        field = _FIELD.match(target)
        n = _find(table, field[1] if field else target, FIELDS)
        if n is None or not body.isprintable() or not 0 < len(body) <= MAX_TYPE_CHARS:
            return None
        return f"type #{n} {quote(body)}"
    if m := _PRESS.match(text):
        kind = _KIND.match(m[1])
        n = _find(table, kind[1], PRESSABLE[kind[2].lower()]) if kind else _find(table, m[1], ANY_PRESSABLE)
        return None if n is None else f"press #{n}"
    return None


def lines(text: str, table: ElementTable | None) -> list[str] | None:
    """The command lines `text` spells out on `table`, or None (send it to the model)."""
    if table is None or table.truncated or not isinstance(text, str) or "\n" in text.strip():
        return None
    request = " ".join(_PLEASE_SUFFIX.sub("", _POLITE.sub("", text.strip())).split()).rstrip(" .!,")
    clauses = _THEN.split(request)
    if not 1 <= len(clauses) <= MAX_CLAUSES:
        return None
    out = [_clause(c.strip(), table) for c in clauses]
    return None if None in out else out
