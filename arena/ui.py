"""What the user has in front of them: the panels, their numbers, and what was said."""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "paraglide", "direct"))

from formula import formula


class Ui:
    def __init__(self, world):
        self.w = world
        self.sheets = {}  # id -> {"title", "parts": {id: part}, "values": {}}
        self.said = []  # (when, text) this step
        self.new = []  # parts drawn this step
        self.note = None  # how the task ended, in the brain's words
        self.last = None

    asked = ""

    def begin(self):
        self.said, self.new, self.note = [], [], None

    def update(self, d):
        op, i = d["op"], d.get("id")
        if op == "show":
            self.sheets.pop(i, None)
            self.sheets[i] = dict(title=d.get("title", ""), parts={}, values={})
            self.last = i
        elif op == "part" and i in self.sheets:
            p = d["part"]
            s = self.sheets[i]
            if p["id"] in s["parts"] or not p.get("after"):
                s["parts"][p["id"]] = p
            else:
                out = {}
                for k, v in s["parts"].items():
                    out[k] = v
                    if k == p["after"]:
                        out[p["id"]] = p
                out.setdefault(p["id"], p)
                s["parts"] = out
            if p["kind"] in ("slider", "choice", "field"):
                s["values"].pop(p[p["kind"]], None)
            self.new.append(p)
            self.last = i
        elif op == "gone" and i in self.sheets:
            self.sheets[i]["parts"].pop(d["part"]["id"], None)
        elif op == "hide":
            self.sheets.pop(i, None)

    # -- what a check looks at
    def parts(self):
        return [p for s in self.sheets.values() for p in s["parts"].values()]

    def controls(self, s):
        out = {}
        for p in s["parts"].values():
            if p["kind"] in ("slider", "choice", "field"):
                v = s["values"].get(p[p["kind"]], p["value"])
                try:
                    out[p[p["kind"]]] = float(v)
                except (TypeError, ValueError):
                    # a choice like "4 people" counts with its number, as on the desktop
                    m = re.match(r"\s*[^\d-]{0,2}(-?\d+(?:\.\d+)?)", str(v))
                    out[p[p["kind"]]] = float(m[1]) if m else 0.0
        return out

    def _numbers_in(self, v, names):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return [float(v)]
        if isinstance(v, str):
            if v.startswith("="):
                try:
                    return [formula(v, names)]
                except Exception:
                    return []
            return [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*(?:\.\d+)?", v) if x.strip(",")]
        if isinstance(v, dict):
            v = list(v.values())
        return [n for x in v or () for n in self._numbers_in(x, names)] if isinstance(v, list) else []

    def numbers(self):
        """Every figure on show, the worked-out ones worked out."""
        out = []
        for s in self.sheets.values():
            names = self.controls(s)
            for p in s["parts"].values():
                if p["kind"] in ("number", "text", "row", "table", "chart"):
                    if p["kind"] == "chart" and p.get("x"):
                        try:
                            lo, hi = (formula(x, names) if isinstance(x, str) else x for x in p["x"][:2])
                            out += [formula(y, names | {"x": hi}) for y in p["y"] if isinstance(y, str)]
                        except Exception:
                            pass
                    out += self._numbers_in(
                        {k: v for k, v in p.items() if k not in ("id", "digits", "kind", "actions", "after")}, names
                    )
        return out

    def spoken_numbers(self):
        return self._numbers_in(" ".join(t for _, t in self.said), {})

    def fields(self):
        return {
            n: v
            for s in self.sheets.values()
            for p in s["parts"].values()
            if p["kind"] == "field"
            for n, v in [(p["field"], s["values"].get(p["field"], p["value"]))]
        }

    @staticmethod
    def words(p):
        return json.dumps(
            {k: v for k, v in p.items() if k not in ("id", "kind", "svg", "digits")}, ensure_ascii=False
        ) + (" " + re.sub(r"<[^>]+>", " ", p["svg"]) if p.get("svg") else "")

    def seen(self):
        return " ".join(s["title"] + " " + " ".join(map(self.words, s["parts"].values())) for s in self.sheets.values())

    def heard(self):
        """What answered this step: said aloud, or put on a panel now."""
        return " ".join([t for _, t in self.said] + [self.words(p) for p in self.new])

    def button(self, pattern):
        """The last button whose words match: the one the user would reach for."""
        hits = []
        for i, s in self.sheets.items():
            for p in s["parts"].values():
                for n, a in enumerate(p.get("actions") or []):
                    if re.search(pattern, a.get("label", ""), re.I):
                        hits.append((bool(a.get("main")), i, p["id"], n, a))
        return max(hits, key=lambda h: h[0])[1:] if hits else None
