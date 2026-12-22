"""What `play "..." in "Spotify"` needs to know about Spotify.

Its quick search (cmd+k) takes a name and a key plays the best match. Which key
does depends on the version and on the match, so Spotify is asked by script
what plays before and after, and the second key is tried only when the first
did not start it.
"""

from __future__ import annotations

import re
import unicodedata

NOW = (
    'get (player state as string) & " | " & (id of current track) & " | " & (artist of current track) & " | " & '
    "(name of current track)"
)
TRIES = [("shift+return", 0.8), ("return", 1.3)]  # the key, and how long the matches get to come
STARTS_WITHIN_S = 2.0
LAUNCHES_S = 3.0  # its window takes keys a while after the app runs


def search_words(query: str) -> str:
    """ "my workout playlist" is called Workout."""
    return re.sub(r"^(?:my|the) (?=.* playlist$)| playlist$", "", query.strip(), flags=re.I) or query


def remember(key: str) -> None:
    """It started the music, so it goes first from now on."""
    TRIES.sort(key=lambda t: t[0] != key)


def _parts(state: str | None) -> list[str] | None:
    parts = [p.strip() for p in (state or "").split(" | ", 3)]
    return parts if len(parts) == 4 else None


def _words(text: str) -> set[str]:
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))
    return {w for w in re.findall(r"\w+", plain) if len(w) > 2} - {"the", "and", "feat", "playlist", "song"}


def started(state: str | None, before: str | None, query: str) -> bool:
    """Something new plays, or what was asked for played already."""
    now, then = _parts(state), _parts(before)
    if now is None or now[0] != "playing":
        return False
    if then is None or then[0] != "playing" or then[1] != now[1]:
        return True
    return len(_words(query) & _words(f"{now[2]} {now[3]}")) * 2 > len(_words(query))


def playing(state: str | None) -> dict | None:
    """For a player on a panel."""
    parts = _parts(state)
    return {"song": parts[3], "by": parts[2], "playing": parts[0] == "playing"} if parts else None


def describe(state: str | None) -> str:
    parts = _parts(state) or ["", "", "", ""]
    return f'"{parts[3]}" by {parts[2]}' if parts[2] else f'"{parts[3]}"'
