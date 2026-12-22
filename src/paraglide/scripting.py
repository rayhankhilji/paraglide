"""`tell "Spotify" to next track`: one AppleScript statement to one app.

The app does it itself: no pointer, no screenshot, and it answers in words. The
line names the app and one statement; the client wraps it in `tell application`
and runs it. A statement is never a way out of that app: `problem` refuses shell
commands, other apps, scripts inside scripts, keystrokes and files. The Mac client
checks the same rules again (AppScript.swift); tests/fixtures/tell_lines.json
holds the lines both are tested against.
"""

from __future__ import annotations

import re

MEDIA = ("Spotify", "Music", "TV")
BROWSERS = ("Safari", "Google Chrome")
APPS = (
    *MEDIA,
    *BROWSERS,
    "Notes",
    "Reminders",
    "Calendar",
    "Contacts",
    "Mail",
    "Messages",
    "Finder",
    "TextEdit",
    "Keynote",
    "Pages",
    "Numbers",
)
_NAMES = {a.lower(): a for a in APPS} | {"chrome": "Google Chrome", "apple music": "Music"}
MAX_STATEMENT = 1500
MAX_ANSWER = 600

_LINE = re.compile(r'(?:application\s+)?"([^"\\]{1,60})"\s+to\s+(\S.*)$', re.S)
# Comments, line continuations, raw event codes and |names|: ways to write a
# word so that the list below does not see it.
_ODD = re.compile(r"--|\(\*|[^\x20-\x7e]|[|#\\`]")
_NEVER = re.compile(
    r"\b(?:do|run|script|scripts|scripting|execute|javascript|eval|use|tell|application|app|applications|apps|"
    r"system events|keystrokes?|key codes?|key down|key up|click|display|choose|clipboard|read(?! status)|write|open for|"
    r"close access|posix|alias|open location|mount|system attribute|system info|password|passwords|save|export|import|"
    r"record|recording|restart|shut down|log out|sleep|activate|parent|me|my|rule|rules|with timeout|considering)\b"
)
_FILES = re.compile(r"\b(?:file|files|folder|folders|disk|disks|path)\b")
_OPENS = re.compile(r"\bopen\b")
_LIBRARY = re.compile(r"library|launchagents|launchdaemons|(?:^|[:/])\.", re.I)
_ASKS = re.compile(
    r"\b(send|delete|empty|erase|trash|redirect|forward|bounce|deleted|junk|attendee|attendees|replacing|move|duplicate)\b"
)
_CLOSES = re.compile(r"\b(quit|close)\b")


def app_named(name: str) -> str | None:
    """The scriptable app this name means, or None."""
    return _NAMES.get(" ".join(name.lower().removesuffix(".app").split()))


def _split(statement: str) -> tuple[str, list[str]] | None:
    """The statement in lower case with every string emptied, and the strings.
    None when a string does not end."""
    code, strings, i = [], [], 0
    while i < len(statement):
        if statement[i] != '"':
            code.append(statement[i])
            i += 1
            continue
        i += 1
        text = []
        while i < len(statement) and statement[i] != '"':
            if statement[i] == "\\":
                i += 1
            text.append(statement[i : i + 1])
            i += 1
        if i >= len(statement):
            return None
        i += 1
        strings.append("".join(text))
        code.append(' "" ')
    return " ".join("".join(code).lower().split()), strings


def parse(rest: str) -> tuple[str, str] | str | None:
    """What follows the word `tell`: (app, statement), why not, or None for prose."""
    m = _LINE.match(rest.strip())
    if m is None:
        return None
    app = app_named(m[1])
    if app is None:
        return f"{m[1][:40]} takes no tell lines here (these do: {', '.join(APPS)})"
    statement = m[2].strip()
    return problem(app, statement) or (app, statement)


def problem(app: str, statement: str) -> str | None:
    """Why this statement never runs, or None."""
    if len(statement) > MAX_STATEMENT or any(ord(c) < 32 or ord(c) == 127 for c in statement):
        return f"tell takes one line of at most {MAX_STATEMENT} characters"
    parts = _split(statement)
    if parts is None:
        return "unterminated quoted string"
    code, strings = parts
    if m := _ODD.search(code):
        return f"tell takes one plain statement, without {m[0]!r}"
    if m := _NEVER.search(code):
        return f"tell never uses {m[0]!r}: one statement, to that app only"
    if _OPENS.search(code):
        return 'tell opens nothing: write open "name" or open "https://..."'
    if app == "Finder":
        if any(_LIBRARY.search(s) for s in strings) or "library" in code:
            return "tell stays out of Library and hidden folders"
    elif _FILES.search(code):
        return "tell handles files only in Finder"
    if app in BROWSERS:
        rest = re.sub(r"\bset (?:active tab index|current tab)\b", "", code)
        if m := re.search(r"\b(?:set|make)\b", rest):
            return f'tell never uses {m[0]!r} in a browser: write open "https://..."'
    return None


def asks(statement: str) -> str:
    """The word that makes this statement one the user is asked about, or ""."""
    m = _ASKS.search((_split(statement) or ("",))[0])
    return m[1] if m else ""


def closes(statement: str) -> str:
    m = _CLOSES.search((_split(statement) or ("",))[0])
    return m[1] if m else ""


def quoted(text: str) -> str:
    """An AppleScript string."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def answer(text: object) -> str:
    """What the app said, as one short printable line."""
    if not isinstance(text, str):
        return ""
    line = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return line[:MAX_ANSWER]
