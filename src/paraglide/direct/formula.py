"""The small language of a panel's figures, as desktop/ui/formula.js reads it."""

from __future__ import annotations

import math
import re

_TOK = re.compile(r"\s*(?:(\d+(?:\.\d+)?|\.\d+)|([A-Za-z_]\w*)|(<=|>=|==|!=|&&|\|\||[-+*/^%(),?:<>!]))")


def _halfup(v, d=0):
    return math.floor(v * 10**d + 0.5) / 10**d


WORKS = dict(
    min=min,
    max=max,
    round=_halfup,
    floor=math.floor,
    ceil=math.ceil,
    abs=abs,
    sqrt=math.sqrt,
    log=math.log,
    log10=math.log10,
    exp=math.exp,
    pow=pow,
    sin=math.sin,
    cos=math.cos,
    tan=math.tan,
)
RANK = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, ">": 4, "<=": 4, ">=": 4, "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}
DO = {"||": lambda a, b: a or b, "&&": lambda a, b: a and b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b, "<": lambda a, b: a < b, ">": lambda a, b: a > b, "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b, "+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b, "/": lambda a, b: a / b, "%": math.fmod}  # fmt: skip


def formula(text, names):
    """The same small language as desktop/ui/formula.js."""
    toks, i = [], 0
    text = text[1:].rstrip()
    while i < len(text):
        m = _TOK.match(text, i)
        if not m:
            raise ValueError("not a formula")
        toks.append(("n", float(m[1])) if m[1] else ("w", m[2]) if m[2] else ("o", m[3]))
        i = m.end()
    pos = 0

    def at(op):
        return pos < len(toks) and toks[pos] == ("o", op)

    def take(op):
        nonlocal pos
        if not at(op):
            raise ValueError(f"expected {op}")
        pos += 1

    def choice():
        nonlocal pos
        t = binary(1)
        if not at("?"):
            return t
        pos += 1
        a = choice()
        take(":")
        b = choice()
        return a if t else b

    def binary(rank):
        nonlocal pos
        left = unary()
        while pos < len(toks) and toks[pos][0] == "o" and RANK.get(toks[pos][1], 0) >= rank:
            op = toks[pos][1]
            pos += 1
            left = DO[op](left, binary(RANK[op] + 1))
        return left

    def unary():
        nonlocal pos
        if at("-"):
            pos += 1
            return -unary()
        if at("+"):
            pos += 1
            return unary()
        if at("!"):
            pos += 1
            return not unary()
        b = atom()
        if not at("^"):
            return b
        pos += 1
        return b ** unary()

    def atom():
        nonlocal pos
        k, v = toks[pos]
        pos += 1
        if k == "n":
            return v
        if v == "(":
            x = choice()
            take(")")
            return x
        if k != "w":
            raise ValueError(f"unexpected {v}")
        if at("("):
            pos += 1
            args = []
            while not at(")"):
                args.append(choice())
                if at(","):
                    pos += 1
            pos += 1
            if v == "if":
                return args[1] if args[0] else args[2]
            return WORKS[v](*args[:1], int(args[1])) if v == "round" and len(args) > 1 else WORKS[v](*args)
        if v in ("pi", "e") and v not in names:
            return getattr(math, v)
        return float(names[v])

    out = choice()
    if pos != len(toks):
        raise ValueError("left over")
    return float(out)


def figures(sheet) -> dict[str, float]:
    """What the figures of a panel show right now, by part."""
    names = {}
    for name, part in sheet.controls().items():
        value = sheet.value(name)
        if part["kind"] == "slider":
            names[name] = value
        elif part["kind"] == "choice" and re.fullmatch(r"-?\d+(?:\.\d+)?", str(value)):
            names[name] = float(value)
    out = {}
    for key, part in sheet.parts.items():
        if part["kind"] == "number":
            v = part["number"]
            try:
                out[key] = float(formula(v, names)) if isinstance(v, str) and v.startswith("=") else float(v)
            except (ValueError, KeyError, ZeroDivisionError, OverflowError, TypeError, IndexError):
                continue
    return out
