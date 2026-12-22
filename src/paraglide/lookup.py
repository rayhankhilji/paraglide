"""`find "..."`: a web search that comes back as text, with no browser in between.

OpenRouter's web plugin attaches the search results to an answer. The answer is
thrown away: the planner reads what the pages say themselves, so no small model
gets to round a price or fill in an opening time.
"""

from __future__ import annotations

import httpx

from .providers._http import client

URL = "https://openrouter.ai/api/v1"
MODEL = "google/gemini-3.1-flash-lite"  # carries the search; what it writes is not used
RESULTS = 6
TIMEOUT_S = 12.0
MAX_PAGE = 1500
MAX_TOTAL = 7000


def pages(reply: dict) -> list[tuple[str, str, str]]:
    """(address, title, text) of every result, once."""
    out: dict[str, tuple[str, str, str]] = {}
    for choice in reply.get("choices") or []:
        for note in (choice.get("message") or {}).get("annotations") or []:
            c = note.get("url_citation") if isinstance(note, dict) else None
            if isinstance(c, dict) and isinstance(c.get("url"), str) and c["url"].startswith("http"):
                text = " ".join(str(c.get("content") or "").split())
                out.setdefault(c["url"], (c["url"], " ".join(str(c.get("title") or "").split())[:120], text))
    return list(out.values())


def written(found: list[tuple[str, str, str]]) -> str:
    """Every page gets a fair share; what short pages leave over goes to long ones."""
    if not found:
        return ""
    room = MAX_TOTAL
    share: dict[str, int] = {}
    for i, (url, _, text) in enumerate(sorted(found, key=lambda p: len(p[2]))):
        share[url] = min(len(text), max(MAX_PAGE, room // (len(found) - i)) if i else MAX_PAGE)
        room -= share[url]
    return "\n".join(f"[{title}] {url}\n{text[: max(200, share[url])]}" for url, title, text in found)


async def find(question: str, key: str | None, transport: httpx.AsyncBaseTransport | None = None) -> str:
    """What the web says, or an exception that says why not."""
    if not key:
        raise ValueError("web lookups need an OpenRouter key")
    body = {
        "model": MODEL,
        "max_tokens": 16,
        "reasoning": {"enabled": False},
        "plugins": [{"id": "web", "max_results": RESULTS}],
        "messages": [{"role": "user", "content": question}],
    }
    http = httpx.AsyncClient(transport=transport) if transport else client(URL)
    r = await http.post(
        f"{URL}/chat/completions", json=body, headers={"authorization": f"Bearer {key}"}, timeout=TIMEOUT_S
    )
    if r.status_code != 200:
        raise ValueError(f"the search answered HTTP {r.status_code}")
    return written(pages(r.json())) or "Nothing was found."
