"""`play "lofi"`: the video itself, not a page of results to click through.

YouTube's results page names its videos in the page source. The first one that
is no advertisement and no live stream page is opened by its address, and a
watch page starts by itself. Without an answer in time, the results page is
opened instead and the planner picks.
"""

from __future__ import annotations

import asyncio
import re
from urllib.parse import quote_plus

import httpx

RESULTS = "https://www.youtube.com/results?search_query="
WATCH = "https://www.youtube.com/watch?v="
TIMEOUT_S = 4.0
MAX_BYTES = 3_000_000
# Ads are other renderers; Shorts are reels.
_VIDEO = re.compile(r'"videoRenderer":\{"videoId":"([\w-]{11})"')
# Without it, a visitor in Europe gets the cookie question instead of results.
_COOKIES = {"SOCS": "CAI"}


def results_url(query: str) -> str:
    return RESULTS + quote_plus(query)


def first_video(page: str) -> str | None:
    m = _VIDEO.search(page)
    return WATCH + m[1] if m else None


async def find(query: str, transport: httpx.AsyncBaseTransport | None = None) -> str | None:
    """The address of the best match for `query`, or None."""
    try:
        async with asyncio.timeout(TIMEOUT_S):
            return await _search(query, transport)
    except (httpx.HTTPError, TimeoutError):
        return None


async def _search(query: str, transport: httpx.AsyncBaseTransport | None) -> str | None:
    page, seen = "", 0
    async with httpx.AsyncClient(timeout=TIMEOUT_S, transport=transport, cookies=_COOKIES) as http:
        async with http.stream("GET", results_url(query), headers={"accept-language": "en"}) as r:
            if r.status_code != 200:
                return None
            async for part in r.aiter_text():
                page = page[-200:] + part
                if video := first_video(page):
                    return video
                seen += len(part)
                if seen > MAX_BYTES:
                    return None
    return None
